"""Validate workflow trust boundaries using the protected base's review records."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

from catalog import Invalid, UniqueKeyLoader

DIRECTORY = ".github/workflows"
REQUIRED = f"{DIRECTORY}/validation.yml"
REVIEWS = "docs/decisions/workflow-security.json"
BASE_EXPRESSION = "${{ github.event.pull_request.base.sha || github.event.before }}"
UNTRUSTED = {"pull_request", "pull_request_review", "pull_request_review_comment", "merge_group", "workflow_call"}
PRIVILEGED = {"pull_request_target", "workflow_run", "issue_comment"}
SCOPES = {
    "actions", "artifact-metadata", "attestations", "checks", "code-quality", "contents",
    "copilot-requests", "deployments", "discussions", "id-token", "issues", "models",
    "packages", "pages", "pull-requests", "repository-projects", "security-events",
    "statuses", "vulnerability-alerts",
}
HOSTED = re.compile(
    r"ubuntu-(?:latest|\d{2}\.\d{2})(?:-arm)?|windows-(?:latest|\d{4})(?:-arm)?"
    r"|macos-(?:latest|\d+)(?:-intel|-large|-xlarge)?"
)
REMOTE_ACTION = re.compile(r"[\w.-]+/[\w.-]+(?:/[\w.-]+)*@[0-9a-f]{40}", re.ASCII)
REMOTE_WORKFLOW = re.compile(r"[\w.-]+/[\w.-]+/\.github/workflows/[\w.-]+\.ya?ml@[0-9a-f]{40}", re.ASCII)
IMAGE = re.compile(r"[^\s@]+@sha256:[0-9a-f]{64}")
SECRET_EXPRESSION = re.compile(r"\$\{\{[^}]*\b(?:secrets\b|github\s*\.\s*token\b|github\s*\[\s*['\"]token['\"])", re.I)


class WorkflowLoader(UniqueKeyLoader):
    """Treat only true and false as YAML booleans, preserving the event key on."""


BOOL_TAG = "tag:yaml.org,2002:bool"
WorkflowLoader.yaml_implicit_resolvers = {
    key: [(tag, regexp) for tag, regexp in values if tag != BOOL_TAG]
    for key, values in UniqueKeyLoader.yaml_implicit_resolvers.items()
}
WorkflowLoader.add_implicit_resolver(BOOL_TAG, re.compile(r"^(?:true|false)$", re.I), "tTfF")


def mapping(value, where):
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise Invalid(f"{where}: expected a mapping with string keys")
    return value


def load_workflow(contents, where):
    try:
        return mapping(yaml.load(contents, Loader=WorkflowLoader), where)
    except (yaml.YAMLError, Invalid, RecursionError) as error:
        mark = getattr(error, "problem_mark", None)
        location = f"{where}:{mark.line + 1}" if mark else where
        raise Invalid(f"{location}: invalid workflow YAML mapping or duplicate key") from error


def events_for(value, where):
    if isinstance(value, str):
        value = [value]
    if isinstance(value, dict):
        for event, config in value.items():
            if event == "schedule":
                if not isinstance(config, list) or not config or not all(
                    isinstance(item, dict) and isinstance(item.get("cron"), str) for item in config
                ):
                    raise Invalid(f"{where}: schedule must contain cron mappings")
            elif config is not None and not isinstance(config, dict):
                raise Invalid(f"{where}: expected an event configuration mapping for {event}")
        value = list(value)
    if not isinstance(value, list) or not value or not all(
        isinstance(event, str) and re.fullmatch(r"[a-z][a-z_]*", event) for event in value
    ):
        raise Invalid(f"{where}: declare valid workflow events in on")
    return set(value)


def writes(permissions, where):
    permissions = mapping(permissions, where)
    for scope, level in permissions.items():
        allowed = ("none", "write") if scope in {"id-token", "copilot-requests"} else (
            ("none", "read") if scope in {"models", "vulnerability-alerts"} else ("none", "read", "write")
        )
        if scope not in SCOPES or level not in allowed:
            raise Invalid(f"{where}: use explicit supported permission scopes and access levels")
    return any(level == "write" for level in permissions.values())


def strings(value):
    """Walk YAML scalars without revisiting aliased containers."""
    stack = [value]
    seen = set()
    while stack:
        value = stack.pop()
        if isinstance(value, str):
            yield value
        elif isinstance(value, (dict, list)) and id(value) not in seen:
            seen.add(id(value))
            stack.extend(value.values() if isinstance(value, dict) else value)


def action_reference(ref, location, workflow_paths, reusable=False):
    if isinstance(ref, str) and ref.startswith("./"):
        target = Path(ref)
        if ".." not in target.parts and "@" not in ref and (
            target.as_posix() in workflow_paths if reusable
            else target.as_posix() != "." and "\\" not in ref
        ):
            return
    elif isinstance(ref, str) and (
        (REMOTE_WORKFLOW if reusable else REMOTE_ACTION).fullmatch(ref)
        or (not reusable and ref.startswith("docker://") and IMAGE.fullmatch(ref[9:]))
    ):
        return
    raise Invalid(f"{location}: use an existing local workflow or pin external code to a full commit SHA or image digest")


def validate_containers(job, where):
    containers = list(mapping(job.get("services", {}), where + " services").values())
    if "container" in job:
        containers.append(job["container"])
    credentials = False
    for container in containers:
        if isinstance(container, dict):
            credentials |= "credentials" in container
            container = container.get("image")
        if not isinstance(container, str) or not IMAGE.fullmatch(container):
            raise Invalid(f"{where}: pin job and service container images to a SHA-256 digest")
    return credentials


def validate_step(step, where, events, workflows):
    step = mapping(step, where)
    if ("run" in step) == ("uses" in step):
        raise Invalid(f"{where}: a step must contain exactly one of run or uses")
    if "run" in step and (not isinstance(step["run"], str) or not step["run"].strip()):
        raise Invalid(f"{where}: run must contain shell source")
    inputs = mapping(step.get("with", {}), where + " with")
    scripts = [step.get("run", ""), step.get("shell", "")]
    scripts.extend(value for name, value in inputs.items() if name.lower() in {"script", "command", "inlinescript"})
    if any("${{" in item for script in scripts for item in strings(script)):
        raise Invalid(f"{where}: pass expression values via environment variables instead of interpolating executable source")
    if "uses" not in step:
        return
    ref = step["uses"]
    action_reference(ref, where, workflows)
    action = ref.split("@", 1)[0].lower()
    if action == "actions/checkout":
        if inputs.get("persist-credentials") is not False:
            raise Invalid(f"{where}: set checkout persist-credentials to false")
        if events & PRIVILEGED and ("ref" in inputs or "repository" in inputs):
            raise Invalid(f"{where}: privileged events must use the default checkout without a ref or repository override")
    if events & PRIVILEGED and action.split("/")[:2] in (
        ["actions", "download-artifact"], ["actions", "cache"],
    ):
        raise Invalid(f"{where}: keep artifact and cache consumption out of privileged-event workflows")


def validate_security(data, where, workflows):
    events = events_for(data.get("on"), where)
    jobs = mapping(data.get("jobs"), where + " jobs")
    if not jobs:
        raise Invalid(f"{where}: declare at least one job")
    write_access = writes(data.get("permissions"), where + " permissions")
    sensitive = any(SECRET_EXPRESSION.search(text) for text in strings(data))
    custom_runner = False

    for name, job in jobs.items():
        location = f"{where} job {name}"
        job = mapping(job, location)
        if "permissions" in job:
            write_access |= writes(job["permissions"], location + " permissions")
        sensitive |= "environment" in job or "secrets" in job
        if "uses" in job:
            if any(field in job for field in ("steps", "runs-on", "container", "services", "environment")):
                raise Invalid(f"{location}: use reusable-workflow job syntax without runner or step fields")
            action_reference(job["uses"], location, workflows, reusable=True)
            continue
        runner = job.get("runs-on")
        if not runner or not isinstance(runner, (str, list, dict)):
            raise Invalid(f"{location}: declare runs-on")
        custom_runner |= not (isinstance(runner, str) and HOSTED.fullmatch(runner))
        sensitive |= validate_containers(job, location)
        steps = job.get("steps")
        if not isinstance(steps, list) or not steps:
            raise Invalid(f"{location}: declare a non-empty list of steps")
        for number, step in enumerate(steps, 1):
            validate_step(step, f"{location} step {number}", events, workflows)
    if events & UNTRUSTED and (write_access or sensitive or custom_runner):
        raise Invalid(f"{where}: untrusted jobs require hosted runners and read-only permissions without secrets or environments")
    return bool(events & PRIVILEGED or write_access or sensitive or custom_runner)


def git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=False)
    if result.returncode:
        raise Invalid(f"{DIRECTORY}: protected workflow data unavailable. Fetch the base and retry.")
    return result.stdout


def review_records(contents):
    try:
        records = mapping(json.loads(contents), REVIEWS)
    except (json.JSONDecodeError, UnicodeError) as error:
        raise Invalid(f"{REVIEWS}: expected a valid UTF-8 JSON mapping") from error
    for path, record in records.items():
        if not (
            re.fullmatch(r"\.github/workflows/[\w.-]+\.ya?ml", path, re.ASCII)
            and isinstance(record, dict) and record.keys() == {"sha256", "reason", "review"}
            and isinstance(record["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", record["sha256"])
            and isinstance(record["reason"], str) and record["reason"].strip()
            and isinstance(record["review"], str)
            and re.fullmatch(r"https://github\.com/aldevvv/skillx/pull/[1-9][0-9]*", record["review"])
        ):
            raise Invalid(f"{REVIEWS}: provide the workflow path, full SHA-256, reason, and Skillx review PR URL")
    return records


def validate_all(root, base_ref=None):
    records = {}
    previous = {}
    proposed_reviews = root / REVIEWS
    if any(path.is_symlink() for path in (proposed_reviews, proposed_reviews.parent, root / "docs")):
        raise Invalid(f"{REVIEWS}: do not use symlinks for approval records")
    if proposed_reviews.exists():
        review_records(proposed_reviews.read_bytes())
    if base_ref:
        base = git(root, "rev-parse", "--verify", "--end-of-options", base_ref + "^{commit}").decode().strip()
        if git(root, "ls-tree", base, "--", REVIEWS):
            records = review_records(git(root, "show", f"{base}:{REVIEWS}"))
        prior = load_workflow(git(root, "show", f"{base}:{REQUIRED}"), REQUIRED)
        previous = {step.get("id"): step for step in prior["jobs"]["validate"]["steps"]}
    directory = root / DIRECTORY
    if directory.is_symlink() or directory.parent.is_symlink() or not directory.is_dir():
        raise Invalid(f"{DIRECTORY}: expected a regular workflow directory")
    paths = sorted(path for path in directory.iterdir() if path.suffix in {".yaml", ".yml"})
    workflows = {}
    for path in paths:
        where = path.relative_to(root).as_posix()
        if path.is_symlink() or not path.is_file():
            raise Invalid(f"{where}: workflows must be regular files")
        contents = path.read_bytes()
        workflows[where] = (contents, load_workflow(contents, where))
    if REQUIRED not in workflows:
        raise Invalid(f"{REQUIRED}: restore the required validation workflow")
    reusable = {where for where, (_, data) in workflows.items()
                if "workflow_call" in events_for(data.get("on"), where)}
    for where, (contents, data) in workflows.items():
        needs_review = validate_security(data, where, reusable)
        for key, job in data["jobs"].items():
            if job.get("name", key) == "Repository validation" and (where, key) != (REQUIRED, "validate"):
                raise Invalid(f"{where}: reserve 'Repository validation' for the validate job")
        if where == REQUIRED:
            validate_workflow(data)
            for step in data["jobs"]["validate"]["steps"]:
                identifier = step.get("id")
                if identifier in {"protected-policy", "protected-workflows"} and identifier in previous:
                    needs_review |= step != previous[identifier]
        if needs_review and records.get(where, {}).get("sha256") != hashlib.sha256(contents).hexdigest():
            raise Invalid(f"{where}: this configuration requires documented maintainer approval on the protected base")
def validate_workflow(workflow):
    location = REQUIRED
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
        key in gate for key in (
            "if", "needs", "continue-on-error", "permissions", "uses", "strategy",
            "env", "defaults", "container", "services", "environment",
        )
    ) or gate.get("runs-on") != "ubuntu-latest" or any(
        key in workflow for key in ("env", "defaults", "concurrency")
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
    if (guard.get("env") != {"BASE_SHA": BASE_EXPRESSION} or guard.get("shell") != "bash"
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
    if any(SECRET_EXPRESSION.search(text) for text in strings(workflow)):
        raise Invalid(f"{location}: PR validation must run without repository secrets")
    if (len(steps) != 8 or steps[0] != checkout[0]
            or not steps[1].get("uses", "").startswith("actions/setup-python@")
            or steps[1].get("with") != {"python-version": "3.12"}
            or positions != [2, 4, 5, 6, 7]
            or steps[3].get("id") != "protected-workflows"):
        raise Invalid(f"{location}: retain the protected workflow security step before candidate dependencies")
    security = steps[3]
    if (security.get("env") != {"BASE_SHA": BASE_EXPRESSION} or security.get("shell") != "bash"
            or 'git show "$BASE_SHA:scripts/workflow_security.py"' not in security.get("run", "")
            or 'git show "$BASE_SHA:requirements.txt"' not in security.get("run", "")
            or 'git show "$BASE_SHA:scripts/catalog.py"' not in security.get("run", "")
            or 'python -I -m venv "$trusted/venv"' not in security.get("run", "")
            or '"$trusted/venv/bin/python" -I -m pip install' not in security.get("run", "")
            or '"$trusted/venv/bin/python" -I ' not in security.get("run", "")):
        raise Invalid(f"{location}: run the protected base's workflow checks with isolated, protected dependencies")
    for index, (step, keys) in enumerate(zip(steps, (
        {"uses", "with"}, {"uses", "with"}, {"name", "id", "env", "shell", "run"},
        {"name", "id", "env", "shell", "run"}, {"run"}, {"run"}, {"run", "env"}, {"run"},
    ), strict=True), 1):
        if step.keys() - keys - {"name"}:
            raise Invalid(f"{location} step {index}: keep required steps free of execution overrides")
    if steps[6].get("env") != {"SKILLX_BASE_REF": BASE_EXPRESSION}:
        raise Invalid(f"{location}: pass the protected base to candidate repository validation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--base", required=True)
    args = parser.parse_args()
    try:
        validate_all(args.root.resolve(), args.base)
    except (OSError, KeyError, TypeError, ValueError) as error:
        print(f"Workflow security: {error}", file=sys.stderr)
        return 1
    print("Workflow security validation passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
