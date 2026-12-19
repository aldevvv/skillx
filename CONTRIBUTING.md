# Contributing to Skillx

Use English for contributions, including issue reports, documentation, commits,
and PR descriptions. Follow the [writing standards](docs/writing-standards.md)
and the [code of conduct](CODE_OF_CONDUCT.md).

## Development

Use Git and Python 3.12. Fetch the protected base from the canonical repository
before validating local changes.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --no-deps -r requirements.txt
git fetch https://github.com/aldevvv/skillx.git main
.venv/bin/python -m pip check
.venv/bin/python scripts/validate.py --base FETCH_HEAD
.venv/bin/python -m unittest discover -s tests -v
```

The repository validator checks the active policy, required files, YAML, skill
packages, and local Markdown links. Tests exercise installer and governance
behavior in disposable Git projects. See the [engineering
standards](docs/engineering-standards.md) for the gate and Definition of Done.

## Propose and submit changes

Start with the [roadmap](docs/roadmap.md) and [active policy](project-policy.json).
Discuss future capabilities in an issue. Production skill implementation is
governed by the [phase lifecycle](docs/development-phases.md).
Use a dedicated feature branch and a focused PR against protected `main`.
Write concise Conventional Commits using your configured Git identity. Include
the checks you ran and update relevant docs when commands, behavior, or
compatibility changes. Use GitHub's squash workflow after the required checks
pass. For [trust-boundary changes](GOVERNANCE.md#trust-boundary-changes),
describe the affected boundaries in the PR and leave it open for explicit
maintainer approval of the reviewed revision.

Explain any new permissions, network calls, filesystem writes, and handling of
sensitive data. Use sanitized test inputs and logs. Submit vulnerabilities
through [private reporting](SECURITY.md).
