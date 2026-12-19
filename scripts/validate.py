"""Validate Skillx's repository layout, metadata and local documentation links."""

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml
from markdown_it import MarkdownIt

from catalog import Invalid, catalog, read_skill, read_yaml
from policy import checkout_paths, validate as validate_policy
from skillx import CONTRACT, END, ROOT, START

MARKDOWN = MarkdownIt("commonmark")
FIXTURES = ROOT / "tests/fixtures/skills"


def markdown_tokens(path):
    content = read_skill(path)[1] if path.name == "SKILL.md" else path.read_text(encoding="utf-8")
    if not content.strip() or "\0" in content:
        raise Invalid(f"invalid Markdown source: {path.relative_to(ROOT)}")
    return MARKDOWN.parse(content)


def walk_tokens(tokens):
    for token in tokens:
        yield token
        if token.children:
            yield from walk_tokens(token.children)


def headings(tokens):
    slugs = set()
    for first, inline in zip(tokens, tokens[1:]):
        if first.type != "heading_open" or inline.type != "inline":
            continue
        title = "".join(token.content for token in inline.children if token.type in ("text", "code_inline"))
        slug = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
        unique = slug
        suffix = 0
        while unique in slugs:
            suffix += 1
            unique = f"{slug}-{suffix}"
        slugs.add(unique)
    return slugs


def validate_links(files):
    documents = {path: markdown_tokens(path) for path in files if path.suffix == ".md"}
    anchors = {path: headings(tokens) for path, tokens in documents.items()}
    for path, tokens in documents.items():
        for token in walk_tokens(tokens):
            link = token.attrGet("href") if token.type == "link_open" else token.attrGet("src")
            if not link:
                continue
            location = urlsplit(link)
            if location.scheme or location.netloc:
                continue
            link_path = unquote(location.path)
            target = ((path.parent / link_path) if link_path else path).resolve()
            boundary = ROOT
            for catalog_root in (ROOT / "skills", FIXTURES):
                if path.is_relative_to(catalog_root) and path.parent != catalog_root:
                    boundary = catalog_root / path.relative_to(catalog_root).parts[0]
                    break
            if not target.is_relative_to(boundary) or not target.exists():
                raise Invalid(f"broken or out-of-bundle link in {path.relative_to(ROOT)}: {link}")
            if location.fragment and target in anchors and unquote(location.fragment) not in anchors[target]:
                raise Invalid(f"unknown Markdown heading in {path.relative_to(ROOT)}: {link}")


def validate_github(files, root=ROOT):
    workflows = {}
    for path in sorted(files):
        if path.suffix in (".yaml", ".yml"):
            source = path.read_text(encoding="utf-8")
            data = read_yaml(source)
            if not isinstance(data, dict):
                raise Invalid(f"{path.relative_to(root)}: expected a YAML mapping")
            if path.parent == root / ".github/workflows":
                events = data.get("on", data.get(True, ()))
                if "pull_request_target" in events:
                    raise Invalid(f"{path.relative_to(root)}: use unprivileged pull_request for PR validation")
                workflows[path.name] = data
    workflow = workflows["validation.yml"]
    for filename, data in workflows.items():
        for key, job in data.get("jobs", {}).items():
            if job.get("name", key) == "Repository validation" and (filename, key) != ("validation.yml", "validate"):
                raise Invalid(f".github/workflows/{filename}: reserve 'Repository validation' for the validate job")
    validate_workflow(workflow)
    if (root / ".github/CODEOWNERS").read_text(encoding="utf-8").split() != ["*", "@aldevvv"]:
        raise Invalid(".github/CODEOWNERS: retain the repository maintainer as code owner")


def validate_workflow(workflow):
    location = ".github/workflows/validation.yml"
    trigger = workflow.get("on")
    expected = {
        "push": {"branches": ["main"]},
        "pull_request": {
            "branches": ["main"],
            "types": ["opened", "synchronize", "reopened", "edited", "ready_for_review"],
        },
    }
    if trigger != expected or workflow.get("permissions") != {"contents": "read"}:
        raise Invalid(f"{location}: run on every main PR without path filters and keep contents read-only")
    gate = workflow["jobs"].get("validate", {})
    if gate.get("name") != "Repository validation" or any(
        key in gate for key in ("if", "needs", "continue-on-error", "permissions", "uses", "strategy")
    ):
        raise Invalid(f"{location}: 'Repository validation' must be unconditional and inherit read-only permissions")
    steps = gate["steps"]
    required_commands = (
        "python -m pip install --no-deps -r requirements.txt",
        "python -m pip check",
        "python scripts/validate.py",
        "python -m unittest discover -s tests -v",
    )
    commands = [step.get("run") for step in steps]
    guards = [i for i, step in enumerate(steps) if step.get("id") == "protected-policy"]
    if len(guards) != 1 or any(command not in commands for command in required_commands):
        raise Invalid(f"{location}: run the protected policy, dependency checks, validator, and tests in order")
    positions = [guards[0], *(commands.index(command) for command in required_commands)]
    if positions != sorted(positions):
        raise Invalid(f"{location}: run the protected policy, dependency checks, validator, and tests in order")
    guard = steps[guards[0]]
    if (guard.get("env", {}).get("BASE_SHA") != "${{ github.event.pull_request.base.sha || github.event.before }}"
            or 'git show "$BASE_SHA:scripts/policy.py"' not in guard.get("run", "")
            or 'python -I "$guard" --root "$GITHUB_WORKSPACE" --base "$BASE_SHA"' not in guard.get("run", "")):
        raise Invalid(f"{location}: execute the protected commit's policy in isolated Python mode")
    checkout = [step for step in steps if step.get("uses", "").startswith("actions/checkout@")]
    if len(checkout) != 1 or checkout[0].get("with") != {"fetch-depth": 0, "persist-credentials": False}:
        raise Invalid(f"{location}: fetch base history without persisting the checkout credential")
    for job in workflow["jobs"].values():
        if "permissions" in job:
            raise Invalid(f"{location}: all jobs must inherit the workflow's read-only permissions")
        for step in job["steps"]:
            if any(key in step for key in ("if", "continue-on-error")):
                raise Invalid(f"{location}: validation steps must run and fail normally")
            if "uses" in step and not re.fullmatch(r"[^@]+@[a-f0-9]{40}", step["uses"]):
                raise Invalid(f"{location}: pin workflow actions to full commit SHAs")
    if re.search(r"\$\{\{[^}]*\bsecrets\s*[.\[]", str(workflow)):
        raise Invalid(f"{location}: PR validation must run without repository secrets")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="compare local changes with a protected base ref, such as origin/main")
    args = parser.parse_args()
    try:
        validate_policy(ROOT, args.base)
        published = catalog(ROOT / "skills")
        fixtures = catalog(FIXTURES)
        if published.keys() & fixtures.keys():
            raise Invalid("fixture skills must have names separate from published skills")
        contract = CONTRACT.read_bytes()
        if (not contract.startswith(b"## Skillx routing\n") or len(contract) > 1500
                or START in contract or END in contract):
            raise Invalid("expected a concise standalone routing contract")
        files = {ROOT / name for name in checkout_paths(ROOT) if (ROOT / name).is_file()}
        validate_github(files)
        validate_links(files)
    except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError) as error:
        print(f"validation: {error}", file=sys.stderr)
        return 1
    print(f"Repository validation passed ({len(published)} published skills, {len(fixtures)} fixtures).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
