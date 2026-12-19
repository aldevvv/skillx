"""Install the Skillx catalog and routing in a local Git project."""

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from catalog import Invalid, catalog, tree, valid_name

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "routing/contract.md"
STATE = Path(".skillx.json")
LOCK = ".skillx.lock"
START = b"<!-- BEGIN SKILLX ROUTING -->"
END = b"<!-- END SKILLX ROUTING -->"
SKILL_ROOTS = {
    "codex": Path(".agents/skills"),
    "claude": Path(".claude/skills"),
    "hermes": Path(".hermes/skills"),
}
INSTRUCTIONS = {
    "codex": {"AGENTS.md"},
    "claude": {"CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md"},
    "hermes": {"AGENTS.md"},
}


def project_root(path):
    root = path.resolve(strict=True)
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=root, env=env,
        capture_output=True, text=True, check=False,
    )
    if result.returncode or Path(result.stdout.rstrip("\n")).resolve() != root:
        raise Invalid("--project must point to a Git working-tree root")
    return root


def checked_path(root, relative, directory=False):
    """Reject symlinks and special files in all target path components."""
    path = root
    for index, part in enumerate(relative.parts):
        path /= part
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            continue
        want_dir = directory or index < len(relative.parts) - 1
        if not (stat.S_ISDIR(mode) if want_dir else stat.S_ISREG(mode)):
            raise Invalid(f"unexpected file type at {path}")
    return path


def read_bytes(path):
    return path.read_bytes() if path.exists() else None


def read_state(root):
    raw = read_bytes(checked_path(root, STATE))
    if raw is None:
        return {"version": 1, "agents": {}, "routes": {}}
    data = json.loads(raw)
    if (
        not isinstance(data, dict) or set(data) != {"version", "agents", "routes"}
        or type(data["version"]) is not int or data["version"] != 1
        or not isinstance(data["agents"], dict) or not isinstance(data["routes"], dict)
    ):
        raise Invalid("unrecognized Skillx installation state")
    used_routes = set()
    for agent, entry in data["agents"].items():
        if (
            agent not in SKILL_ROOTS or not isinstance(entry, dict)
            or set(entry) != {"route", "skills"} or not isinstance(entry["route"], str)
            or entry["route"] not in INSTRUCTIONS[agent] or not isinstance(entry["skills"], dict)
        ):
            raise Invalid("invalid agent entry in Skillx installation state")
        used_routes.add(entry["route"])
        for name, digest in entry["skills"].items():
            if not valid_name(name) or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
                raise Invalid("invalid skill entry in Skillx installation state")
    if used_routes != data["routes"].keys():
        raise Invalid("inconsistent routes in Skillx installation state")
    for route in data["routes"].values():
        if (
            not isinstance(route, dict) or set(route) != {"created", "prefix", "digest"}
            or type(route["created"]) is not bool or route["prefix"] not in ("", "\n\n", "\r\n\r\n")
            or (route["created"] and route["prefix"])
            or not isinstance(route["digest"], str) or not re.fullmatch(r"[a-f0-9]{64}", route["digest"])
        ):
            raise Invalid("invalid route entry in Skillx installation state")
    return data


def instruction_path(root, agent, state):
    def exists(name):
        return checked_path(root, Path(name)).exists()

    if agent == "claude":
        for name in ("CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md"):
            if exists(name):
                return name
        return "CLAUDE.md"
    blockers = ["AGENTS.override.md"]
    if agent == "hermes":
        blockers += [".hermes.md", "HERMES.md"]
        if not (read_bytes(checked_path(root, Path("AGENTS.md"))) or b"").strip():
            blockers += ["agents.md", "CLAUDE.md", "claude.md", ".cursorrules"]
            cursor = root / ".cursor/rules"
            if cursor.is_symlink() or cursor.parent.is_symlink() or any(cursor.glob("*.mdc")):
                raise Invalid("an AGENTS.md route could shadow existing Cursor rules in Hermes")
    for name in blockers:
        path = checked_path(root, Path(name))
        contents = read_bytes(path)
        if contents is None:
            continue
        # An instruction file containing only our own route carries no user context.
        if name == "CLAUDE.md" and name in state["routes"]:
            span = route_span(contents, state["routes"][name])
            if not (contents[:span[0]] + contents[span[1]:]).strip():
                continue
        raise Invalid(f"{name} could override or be shadowed by the Skillx {agent} route")
    return "AGENTS.md"


def route_span(data, info):
    """Locate one complete, standalone managed section and its owned separator."""
    if data.count(START) != 1 or data.count(END) != 1:
        raise Invalid("expected exactly one Skillx routing block")
    start = data.index(START)
    end = data.index(END) + len(END)
    if (
        start >= end - len(END)
        or (start and data[start - 1:start] != b"\n")
        or not data[start + len(START):].startswith((b"\n", b"\r\n"))
        or data[end - len(END) - 1:end - len(END)] != b"\n"
    ):
        raise Invalid("malformed Skillx routing markers")
    newline = b"\r\n" if data[end:].startswith(b"\r\n") else b"\n"
    prefix = info["prefix"].encode()
    if not data[end:].startswith(newline) or not data[:start].endswith(prefix):
        raise Invalid("malformed Skillx routing boundaries")
    first, last = start - len(prefix), end + len(newline)
    if hashlib.sha256(data[first:last]).hexdigest() != info["digest"]:
        raise Invalid("managed Skillx routing content has changed")
    return first, last


def routing_change(root, route, agent, routes, *, remove=False, shared=False):
    info = routes.get(route)
    path = checked_path(root, Path(route))
    original = read_bytes(path)
    data = original if original is not None else b""
    data.decode("utf-8")
    if b"\0" in data:
        raise Invalid(f"expected a UTF-8 instruction file: {path}")
    if info is None:
        if START in data or END in data:
            raise Invalid(f"unowned Skillx routing marker in {path}")
        newline = b"\r\n" if data.partition(b"\n")[0].endswith(b"\r") else b"\n"
        info = {"created": original is None, "prefix": (newline * 2).decode() if data else ""}
        start = end = len(data)
    else:
        start, end = route_span(data, info)
        newline = b"\r\n" if data[:end].endswith(b"\r\n") else b"\n"
    if remove:
        if shared:
            return original, info
        remaining = data[:start] + data[end:]
        return None if info["created"] and not remaining else remaining, info

    body = CONTRACT.read_bytes().strip()
    # The first Claude instruction file would otherwise suppress Claude's native
    # AGENTS.md fallback. Preserve a pre-existing project AGENTS.md by importing it.
    if agent == "claude" and info["created"] and route == "CLAUDE.md":
        agents_file = checked_path(root, Path("AGENTS.md"))
        if agents_file.exists():
            agents_data = agents_file.read_bytes()
            if "AGENTS.md" in routes:
                first, last = route_span(agents_data, routes["AGENTS.md"])
                agents_data = agents_data[:first] + agents_data[last:]
            if agents_data.strip():
                body += b"\n\n@AGENTS.md"
    block = info["prefix"].encode() + newline.join((START, body.replace(b"\n", newline), END, b""))
    updated = {**info, "digest": hashlib.sha256(block).hexdigest()}
    return data[:start] + block + data[end:], updated


def fingerprint(path):
    """Hash the tree shape, file bytes and executable bits."""
    digest = hashlib.sha256()
    for item in tree(path):
        mode = item.lstat().st_mode
        label = item.relative_to(path).as_posix()
        details = [label, "directory"]
        if stat.S_ISREG(mode):
            with item.open("rb") as file:
                details = [label, mode & 0o111, hashlib.file_digest(file, "sha256").hexdigest()]
        digest.update(json.dumps(details, ensure_ascii=True).encode() + b"\n")
    return digest.hexdigest()


@contextmanager
def project_lock(root):
    lock = root / LOCK
    try:
        lock.mkdir()
    except FileExistsError as error:
        raise Invalid(f"busy or interrupted installation: {lock}") from error
    try:
        if next(root.glob(".skillx-stage-*"), None) is not None:
            raise Invalid("an interrupted transaction requires inspection before retrying")
        yield
    finally:
        lock.rmdir()


class Transaction:
    """Stage replacements locally and roll back completed operations on error."""

    def __init__(self, root, stage):
        self.root = root
        self.stage = stage
        self.changes = []
        self.created_parents = []

    def file(self, path, contents):
        if read_bytes(path) == contents:
            return
        replacement = None
        if contents is not None:
            replacement = self.stage / f"new-{len(self.changes)}"
            replacement.write_bytes(contents)
            if path.exists():
                shutil.copystat(path, replacement)
        self.changes.append((path, replacement))

    def skill(self, path, source):
        replacement = None
        digest = None
        if source is not None:
            replacement = self.stage / f"new-{len(self.changes)}"
            shutil.copytree(source, replacement, symlinks=True)
            digest = fingerprint(replacement)
        self.changes.append((path, replacement))
        return digest

    def commit(self):
        completed = []
        try:
            for path, replacement in self.changes:
                missing = []
                parent = path.parent
                while not parent.exists():
                    missing.append(parent)
                    parent = parent.parent
                for parent in reversed(missing):
                    parent.mkdir()
                    self.created_parents.append(parent)

                backup = None
                if path.exists():
                    backup = self.stage / f"old-{len(completed)}"
                    if path.is_dir() or replacement is None:
                        path.rename(backup)
                    else:
                        shutil.copy2(path, backup)
                completed.append((path, backup))
                if replacement is not None:
                    replacement.replace(path)
        except (Exception, KeyboardInterrupt):
            try:
                for index, (path, backup) in enumerate(reversed(completed)):
                    if path.exists():
                        if path.is_dir():
                            path.rename(self.stage / f"rollback-{index}")
                        else:
                            path.unlink()
                    if backup is not None:
                        backup.rename(path)
                for parent in reversed(self.created_parents):
                    parent.rmdir()
            except OSError as error:
                (self.stage / "RECOVERY_REQUIRED").touch()
                raise Invalid(f"rollback interrupted; preserve {self.stage} for recovery") from error
            raise


def manage_locked(root, agent, action, source):
    state = read_state(root)
    entry = state["agents"].get(agent)
    if entry is None and action != "install":
        route = instruction_path(root, agent, state)
        contents = read_bytes(checked_path(root, Path(route))) or b""
        if route not in state["routes"] and (START in contents or END in contents):
            raise Invalid(f"unowned Skillx routing marker in {route}")
        checked_path(root, SKILL_ROOTS[agent], directory=True)
        return "not installed", route, 0
    route = entry["route"] if entry else instruction_path(root, agent, state)
    if action != "remove" and route != instruction_path(root, agent, state):
        raise Invalid(f"native instruction selection changed since installation: {route}")
    shared = any(other != agent and item["route"] == route for other, item in state["agents"].items())
    route_data, route_info = routing_change(
        root, route, agent, state["routes"], remove=action == "remove", shared=shared
    )
    route_path = checked_path(root, Path(route))
    old = entry["skills"] if entry else {}
    checked_path(root, SKILL_ROOTS[agent], directory=True)
    for name, digest in old.items():
        path = checked_path(root, SKILL_ROOTS[agent] / name, directory=True)
        if not path.exists() or fingerprint(path) != digest:
            raise Invalid(f"installed skill is missing or changed: {path}")
    if action == "status":
        current = read_bytes(route_path)
        status = "installed" if current == route_data else "installed; routing update available"
        return status, route, len(old)

    desired = catalog(source) if action == "install" else {}
    to_change = []
    for name in sorted(old.keys() | desired.keys()):
        path = checked_path(root, SKILL_ROOTS[agent] / name, directory=True)
        if name not in old and path.exists():
            raise Invalid(f"skill destination already exists: {path}")
        incoming = desired.get(name)
        if incoming is None or name not in old or fingerprint(incoming) != old[name]:
            to_change.append((name, path, incoming))

    stage = Path(tempfile.mkdtemp(dir=root, prefix=".skillx-stage-"))
    try:
        transaction = Transaction(root, stage)
        new = dict(old)
        for name, path, incoming in to_change:
            digest = transaction.skill(path, incoming)
            if digest is None:
                new.pop(name)
            else:
                new[name] = digest
        transaction.file(route_path, route_data)
        if action == "install":
            state["agents"][agent] = {"route": route, "skills": new}
            state["routes"][route] = route_info
        else:
            del state["agents"][agent]
            if not shared:
                del state["routes"][route]
        state_bytes = (json.dumps(state, indent=2, sort_keys=True) + "\n").encode()
        transaction.file(checked_path(root, STATE), state_bytes if state["agents"] else None)
        transaction.commit()
    finally:
        if not (stage / "RECOVERY_REQUIRED").exists():
            shutil.rmtree(stage)
    return ("installed" if action == "install" else "removed"), route, len(new)


def manage(root, agent, action, source=ROOT / "skills"):
    root = project_root(root)
    with project_lock(root):
        return manage_locked(root, agent, action, source)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "status", "remove"))
    parser.add_argument("--agent", required=True, choices=SKILL_ROOTS)
    parser.add_argument("--project", type=Path, default=Path.cwd(), help="target Git project root")
    parser.add_argument("--skills-dir", type=Path, help="use a trusted local catalog instead of Skillx's")
    args = parser.parse_args()
    if args.skills_dir is not None and args.action != "install":
        parser.error("--skills-dir applies only to install")
    try:
        status, route, count = manage(args.project, args.agent, args.action, args.skills_dir or ROOT / "skills")
    except (OSError, ValueError) as error:
        print(f"skillx: {error}", file=sys.stderr)
        return 1
    print(f"{args.agent}: {status} ({count} skills)")
    print(f"Routing: {route}; native skills: {SKILL_ROOTS[args.agent]}")
    executable = "claude" if args.agent == "claude" else args.agent
    if not shutil.which(executable):
        print(f"Agent CLI not found on PATH: {executable}. Runtime discovery was not checked.")
    if args.agent == "hermes" and args.action != "remove":
        print("Hermes project skills require trust in the active profile. See docs/compatibility.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
