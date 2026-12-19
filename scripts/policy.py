"""Fail-closed Skillx policy checks. This entry point uses only the standard library."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import warnings
from pathlib import Path, PurePosixPath

POLICY = "project-policy.json"
BOOTSTRAP_COMMIT = "47f1c14a028adeb9dfc73c6d211e0bce5c2ba6d3"
PHASES = (
    "repository-bootstrap", "foundation-hardening", "quality-and-reliability",
    "distribution-and-compatibility", "capability-development", "stable-release-readiness",
)
GATES = ["repository-validation", "unit-tests"]
FIELDS = {
    "schema", "active_phase", "production_skills", "release_eligibility",
    "release_version", "quality_gates", "transition_authorization",
}
GOVERNANCE_FILES = (
    POLICY, "AGENTS.md", "CLAUDE.md", "README.md", "CONTRIBUTING.md", "GOVERNANCE.md", "SECURITY.md",
    "CHANGELOG.md", "CODE_OF_CONDUCT.md", "LICENSE", "requirements.txt", ".gitignore",
    "docs/architecture.md", "docs/compatibility.md", "docs/roadmap.md",
    "docs/development-phases.md", "docs/engineering-standards.md", "docs/writing-standards.md",
    "docs/workflow-security.md", "docs/versioning.md",
    "docs/releases.md", "docs/installation.md", "docs/contributing-skills.md",
    "skills/README.md", "routing/contract.md", ".github/workflows/validation.yml",
    ".github/CODEOWNERS", ".github/PULL_REQUEST_TEMPLATE.md", ".github/dependabot.yml",
    ".github/ISSUE_TEMPLATE/bug.yml", ".github/ISSUE_TEMPLATE/config.yml",
    ".github/ISSUE_TEMPLATE/proposal.yml", "scripts/policy.py", "scripts/validate.py",
    "scripts/skillx.py", "scripts/catalog.py", "scripts/workflow_security.py",
    "tests/test_skillx.py", "tests/test_policy.py", "tests/test_workflow_security.py",
)
MIT_DIGEST = "f82bfdfc4c407e7bf8b734b5da4b6a2451a80b837c644f37a21ae73b06ec07b9"
NUMBER = r"(?:0|[1-9][0-9]*)"
VERSION = re.compile(
    rf"({NUMBER})\.({NUMBER})\.({NUMBER})(?:-(alpha|beta|rc)\.([1-9][0-9]*))?"
)
SECRET = re.compile(
    rb"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----|"
    rb"\b(?:gh[pousr]_[A-Za-z0-9_]{30,}|github_pat_[A-Za-z0-9_]{40,}|"
    rb"(?:AKIA|ASIA)[A-Z0-9]{16}|sk-ant-[A-Za-z0-9_-]{20,})\b"
)


class PolicyError(ValueError):
    """An enforceable policy violation."""


def reject(rule, location, resolution):
    raise PolicyError(f"{rule} [{location}] {resolution}")


def git(root, *args):
    output = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, check=False,
    )
    if output.returncode:
        reject("Base or index unavailable", "Git", "Fetch the required commit and retry from the checkout.")
    return output.stdout


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            reject("Duplicate policy key", POLICY, f"Keep exactly one {key!r} field per object.")
        result[key] = value
    return result


def version_key(version, location):
    match = VERSION.fullmatch(version) if isinstance(version, str) else None
    if not match:
        reject("Invalid release version", location, "Use MAJOR.MINOR.PATCH or add -alpha.N, -beta.N, or -rc.N.")
    major, minor, patch, stage, sequence = match.groups()
    return int(major), int(minor), int(patch), ("alpha", "beta", "rc", None).index(stage), int(sequence or 0)


def capabilities(phase):
    index = PHASES.index(phase)
    return index >= 4, ("stable" if index == 5 else "pre-1.0" if index >= 3 else "none")


def evidence_path(phase):
    return f"docs/decisions/{phase}.md"


def parse_policy(content):
    try:
        data = json.loads(content, object_pairs_hook=unique_object)
    except (json.JSONDecodeError, UnicodeError) as error:
        reject("Malformed policy", POLICY, f"Correct the JSON syntax. {error}")
    if not isinstance(data, dict) or set(data) != FIELDS or type(data["schema"]) is not int or data["schema"] != 1:
        reject("Unsupported policy schema", POLICY, "Use schema 1 and its exact documented fields.")
    phase = data["active_phase"]
    if phase not in PHASES:
        reject("Unknown phase", POLICY, "Use a phase listed in docs/development-phases.md.")
    allow_skills, release_eligibility = capabilities(phase)
    if data["production_skills"] is not allow_skills or data["release_eligibility"] != release_eligibility:
        reject("Phase capability mismatch", POLICY, "Use the production and release permissions assigned to this phase.")
    if data["quality_gates"] != GATES:
        reject("Missing quality gates", POLICY, "Keep repository-validation and unit-tests mandatory.")

    version = data["release_version"]
    if version is not None:
        check_release_eligibility(version_key(version, POLICY), release_eligibility, POLICY)

    authorization = data["transition_authorization"]
    if authorization is not None:
        next_index = PHASES.index(phase) + 1
        if (not isinstance(authorization, dict)
                or set(authorization) != {"phase", "decision", "validation_run"}
                or next_index >= len(PHASES) or authorization["phase"] != PHASES[next_index]):
            reject("Invalid phase authorization", POLICY, "Authorize only the immediately following phase.")
        for key, suffix in (("decision", r"(?:issues|pull)/[1-9][0-9]*"),
                            ("validation_run", r"actions/runs/[1-9][0-9]*")):
            url = authorization[key]
            if not isinstance(url, str) or not re.fullmatch(r"https://github\.com/aldevvv/skillx/" + suffix, url):
                reject("Missing phase evidence", POLICY, f"Set {key} to the corresponding Skillx GitHub URL.")
    return data


def check_release_eligibility(key, eligibility, location):
    if eligibility == "none" or (eligibility == "pre-1.0" and key[0] != 0):
        reject("Release ineligible", location, "Keep this version out until authorized by the protected active phase.")


def read(root, relative):
    path = root / relative
    parents = path.relative_to(root).parents
    if path.is_symlink() or any((root / parent).is_symlink() for parent in parents) or not path.is_file():
        reject("Required regular file", relative, "Restore a regular file at this path.")
    return path.read_bytes()


def validate_evidence(root, authorization):
    if authorization is None:
        return
    path = evidence_path(authorization["phase"])
    content = read(root, path).decode("utf-8")
    for heading in ("Decision", "Exit evidence"):
        section = re.search(rf"(?m)^## {heading}\n(?:[ \t]*\n)*(?=\S)(?!#)", content)
        if section is None:
            reject("Incomplete phase evidence", path, f"Record the {heading.lower()} under a '## {heading}' heading.")


def validate_transition(root, base_sha, base, candidate):
    old_phase, new_phase = base["active_phase"], candidate["active_phase"]
    if old_phase != new_phase:
        authorized = base["transition_authorization"]
        if authorized is None or authorized["phase"] != new_phase:
            reject("Unauthorized phase transition", POLICY, "Merge a separate authorization for the next phase first.")
        if candidate["transition_authorization"] is not None:
            reject("Unconsumed authorization", POLICY, "Clear transition_authorization when activating the approved phase.")
        path = evidence_path(new_phase)
        if read(root, path) != git(root, "show", f"{base_sha}:{path}"):
            reject("Phase evidence changed during activation", path, "Keep the separately approved record unchanged.")
        if base["release_version"] != candidate["release_version"]:
            reject("Release bundled with phase activation", POLICY, "Prepare the release in a later pull request.")

    if candidate["release_version"] is not None:
        check_release_eligibility(
            version_key(candidate["release_version"], POLICY), base["release_eligibility"], POLICY,
        )
    if base["release_version"] is not None and (
        candidate["release_version"] is None
        or version_key(candidate["release_version"], POLICY) < version_key(base["release_version"], POLICY)
    ):
        reject("Release version moved backwards", POLICY, "Retain the current version or advance it.")


def validate_changelog(content, policy, base):
    headings = re.findall(r"(?m)^## (.+)$", content)
    if not headings or headings[0] != "Unreleased" or headings.count("Unreleased") != 1:
        reject("Invalid changelog", "CHANGELOG.md", "Start with exactly one '## Unreleased' section.")
    versions = headings[1:]
    eligibility = (base or policy)["release_eligibility"]
    keys = [version_key(version, "CHANGELOG.md") for version in versions]
    for key in keys:
        check_release_eligibility(key, eligibility, "CHANGELOG.md")
    if keys != sorted(set(keys), reverse=True):
        reject("Invalid release history", "CHANGELOG.md", "List unique versions in descending SemVer order.")
    if (versions[0] if versions else None) != policy["release_version"]:
        reject("Version and changelog disagree", "CHANGELOG.md", "Match the latest release heading to release_version.")


def checkout_paths(root):
    for entry in git(root, "ls-files", "--stage", "-z").split(b"\0"):
        mode, _, relative = entry.partition(b"\t")
        if mode.startswith((b"120000 ", b"160000 ")):
            reject("Unsupported Git object", os.fsdecode(relative), "Use a regular file instead of a symlink or submodule.")
    paths = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split(b"\0")
    return sorted(os.fsdecode(entry) for entry in set(paths) - {b""})


def validate_paths(root, allow_skills):
    for relative in checkout_paths(root):
        path = PurePosixPath(relative)
        if path.parts[0].lower() == "skills" and relative != "skills/README.md" and not allow_skills:
            reject("Production skills prohibited", relative, "Remove catalog additions until capability development is active on main.")
        if path.name.lower() == "skill.md" and not (
            len(path.parts) == 3 and path.parts[0] == "skills" and path.name == "SKILL.md"
            or len(path.parts) == 5 and path.parts[:3] == ("tests", "fixtures", "skills") and path.name == "SKILL.md"
        ):
            reject("Unexpected skill manifest", relative, "Keep skill manifests in the canonical catalog or isolated fixtures.")
        filename = path.name.lower()
        if (filename == ".env" or filename.startswith(".env.") and filename != ".env.example"
                or filename in {".netrc", "id_rsa", "id_ed25519", ".skillx.json"}
                or path.suffix.lower() in {".key", ".pem", ".pyc", ".pyo"}
                or any(part in {"__pycache__", ".venv", ".skillx.lock"} or part.startswith(".skillx-stage-")
                       for part in path.parts)):
            reject("Credential or generated file path", relative, "Remove this file from the change and use an ignored local path.")
        if not (root / path).exists() and not (root / path).is_symlink():
            continue  # An unstaged local deletion; checkout CI validates the committed tree.
        contents = read(root, relative)
        if SECRET.search(contents):
            reject("Potential credential", relative, "Remove the material and follow SECURITY.md for any exposure.")
        if path.suffix == ".py":
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", SyntaxWarning)
                    compile(contents, relative, "exec", dont_inherit=True)
            except SyntaxError as error:
                reject("Python syntax", f"{relative}:{error.lineno}", error.msg)


def validate(root, base_ref=None):
    for relative in GOVERNANCE_FILES:
        if not read(root, relative).strip():
            reject("Empty required file", relative, "Restore the project file and its policy or implementation.")
    candidate = parse_policy(read(root, POLICY))
    phase = candidate["active_phase"]
    base = None
    if base_ref is not None:
        sha = git(root, "rev-parse", "--verify", "--end-of-options", base_ref + "^{commit}").decode().strip()
        if sha == BOOTSTRAP_COMMIT:
            if phase != "foundation-hardening" or candidate["transition_authorization"] is not None:
                reject("Invalid bootstrap policy", POLICY, "Introduce Foundation Hardening without phase authorization.")
        else:
            base = parse_policy(git(root, "show", f"{sha}:{POLICY}"))
            validate_transition(root, sha, base, candidate)
    validate_evidence(root, candidate["transition_authorization"])

    if read(root, "CLAUDE.md").strip() != b"@AGENTS.md":
        reject("Conflicting agent instructions", "CLAUDE.md", "Keep the single native import of AGENTS.md.")
    roadmap_link = f"[Active development phase](development-phases.md#{PHASES.index(phase) + 1}-{phase})"
    if roadmap_link not in read(root, "docs/roadmap.md").decode("utf-8"):
        reject("Roadmap phase mismatch", "docs/roadmap.md", f"Update the canonical milestone link to {roadmap_link}.")
    validate_changelog(read(root, "CHANGELOG.md").decode("utf-8"), candidate, base)
    license_text = read(root, "LICENSE").replace(b"\r\n", b"\n")
    if hashlib.sha256(license_text).hexdigest() != MIT_DIGEST:
        reject("MIT license changed", "LICENSE", "Restore the canonical Skillx MIT license and copyright.")
    contract = read(root, "routing/contract.md")
    if not contract.startswith(b"## Skillx routing\n") or any(
        marker in contract for marker in (b"BEGIN SKILLX ROUTING", b"END SKILLX ROUTING", b"\0")
    ):
        reject("Invalid routing source", "routing/contract.md", "Keep one standalone routing contract without installer markers.")
    for file in ("README.md", "AGENTS.md", "docs/architecture.md"):
        text = read(root, file)
        contract_path = b"../routing/contract.md" if file.startswith("docs/") else b"routing/contract.md"
        if b"(" + contract_path + b")" not in text:
            reject("Missing routing reference", file, "Link directly to the canonical consumer routing contract.")
    compatibility = read(root, "docs/compatibility.md").decode("utf-8")
    for agent in ("OpenAI Codex", "Anthropic Claude Code", "Hermes Agent"):
        if f"| {agent} |" not in compatibility:
            reject("Missing compatibility record", "docs/compatibility.md", f"Record the verification status for {agent}.")
    for line in read(root, "requirements.txt").decode("utf-8").splitlines():
        entry = line.partition("#")[0].strip()
        if entry and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*==[0-9][A-Za-z0-9.!+_-]*", entry):
            reject("Unpinned dependency", "requirements.txt", "Use exact package pins and include transitive dependencies.")
    validate_paths(root, (base or candidate)["production_skills"])
    return phase


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="candidate Git checkout")
    parser.add_argument("--base", help="protected base commit or ref for change validation")
    args = parser.parse_args()
    try:
        phase = validate(args.root.resolve(), args.base)
    except (OSError, ValueError) as error:
        print(f"Skillx governance: {error}", file=sys.stderr)
        return 1
    print(f"Skillx governance passed (phase: {phase}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
