# Installation and removal

Run from a reviewed Skillx checkout with Git and Python 3.12. Set up the Python
environment as shown in the [README](../README.md#install). Commands below use
the POSIX virtual environment path. On Windows, use `.venv\Scripts\python.exe`.
Checks run on Linux.

## Install, inspect, and update

```sh
.venv/bin/python scripts/skillx.py install --agent codex --project /path/to/project
.venv/bin/python scripts/skillx.py status --agent codex --project /path/to/project
```

Select `codex`, `claude`, or `hermes`. Omit `--project` when the current
directory is the target Git working-tree root. Installation targets one local
project. It writes the managed routing block even when the published catalog is
empty. For Hermes, review the project and follow the [project trust
instructions](compatibility.md#hermes-agent) before relying on discovery. Start
a new agent session to verify what loaded.

To update, use a reviewed newer Skillx checkout and rerun `install` with the
same agent and target. Each installation uses the entire selected catalog and
removes previously managed packages that are absent from it. By default it uses
the published catalog. When using a fixture or custom catalog, pass
`--skills-dir` explicitly on each install or update that should use it. Status
checks the existing installation and routing selection and reports if the routing
text is stale relative to your checkout. Agent profiles, trust decisions, model
activation, and changes available in the source catalog require separate checks.

Skillx detects conflicting files, ambiguous routing markers, and changed
installed packages. Review the affected paths and reconcile conflicts before
retrying. New root instruction files can affect other agents' instruction
precedence. Check [compatibility](compatibility.md) if the project shares
instruction files across agents or has custom discovery settings.

## Remove

```sh
.venv/bin/python scripts/skillx.py remove --agent codex --project /path/to/project
```

Removal uses `.skillx.json` in the target project. Keep this ownership record
outside version control. Removal deletes unchanged managed skill folders and the
owned route, preserving text outside the managed block byte for byte. A shared
routing block stays until its last installation is removed. An instruction file
created by Skillx is removed when no content remains. Native parent directories
may remain empty. Use the agent's own controls if you also want to change its
trust settings.

Skillx serializes operations in a project. It stages changes locally and rolls
back ordinary write failures. If a process is terminated mid-operation or reports
an interrupted rollback, preserve `.skillx.json`, `.skillx.lock/`, and any
`.skillx-stage-*/` directory for inspection. Verify no installer is running.
Compare target files and retained backups, then restore a consistent state before
clearing a stale lock or stage and retrying. Avoid concurrent edits to installer
targets and run the installer only in projects you trust.

## Try the fixture

From the Skillx checkout, create a disposable Git project and exercise native
discovery with the fixture. The fixture is intended for tests only.

```sh
project=$(mktemp -d)
git init "$project"
.venv/bin/python scripts/skillx.py install --agent codex --project "$project" --skills-dir tests/fixtures/skills
.venv/bin/python scripts/skillx.py status --agent codex --project "$project"
.venv/bin/python scripts/skillx.py remove --agent codex --project "$project"
```
