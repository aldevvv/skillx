# Skillx

**Universal Agentic Modern Era**

Skillx is an open-source foundation for reusable capabilities that AI agents can
discover and apply across tasks. Its scope includes communication, research,
reasoning, planning, execution, and verification across professional and everyday
work.

An agent can miss a relevant skill even when the skill is installed. Skillx
combines a short persistent routing instruction with each agent's native skill
discovery. The agent uses names and descriptions to decide what applies, then
loads the relevant skill instructions and any supporting material it needs.

## Install

Skillx currently ships the installer and validation tools. The
[published skill catalog](skills/README.md) is empty, so a standard installation
installs routing and reports zero skills.

You need Git and Python 3.12. Run these commands from the Skillx checkout and
replace `/path/to/project` with the root of an existing Git working tree.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --no-deps -r requirements.txt
.venv/bin/python scripts/skillx.py install --agent codex --project /path/to/project
.venv/bin/python scripts/skillx.py status --agent codex --project /path/to/project
```

Use `--agent claude` for Claude Code or `--agent hermes` for Hermes Agent.
Read the [installation guide](docs/installation.md) for updates, removal,
project trust, and a disposable example with a fixture skill.

## Compatibility

| Agent | Evidence |
| --- | --- |
| OpenAI Codex | Native skill discovery and routing ingestion verified in CLI 0.179.0. |
| Anthropic Claude Code | Native skill discovery and routing file loading verified in CLI 2.1.273. |
| Hermes Agent | Native project trust, skill discovery, and routing ingestion verified on 0.23.5. |

The runtime checks used isolated projects and made no model requests. See the
[compatibility guide](docs/compatibility.md) for verified behavior and limitations.

## Contribute

Skillx is in Foundation Hardening. The [roadmap](docs/roadmap.md) tracks
milestones, and the [project policy](project-policy.json) defines the current
gates. The [architecture](docs/architecture.md) describes the installer, the
[catalog](skills/README.md), and the [routing contract](routing/contract.md)
installed into consumer projects. [AGENTS.md](AGENTS.md) guides work on this
repository.

See [Contributing](CONTRIBUTING.md) and the [engineering standards](docs/engineering-standards.md)
for validation and PR expectations, the [writing standards](docs/writing-standards.md)
for documentation, and [versioning](docs/versioning.md) and
[release management](docs/releases.md) for delivery. Review skills and bundled
scripts before trusting them in an agent. Report sensitive findings through the
private channel in the [security policy](SECURITY.md).

Skillx is available under the [MIT License](LICENSE).
