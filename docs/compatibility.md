# Agent compatibility

Skillx targets local project sessions in OpenAI Codex, Anthropic Claude Code, and Hermes Agent. Each adapter uses the agent's native files. Start a fresh session from the target Git root to check what loaded. These paths describe documented agent behavior. They do not imply support for every agent version, client, profile, or workspace configuration.

| Agent | Project skills directory | Project routing file | Verification |
| --- | --- | --- | --- |
| OpenAI Codex | `.agents/skills/` | `AGENTS.md` | Local CLI discovery and routing verified on 0.179.0. |
| Anthropic Claude Code | `.claude/skills/` | `CLAUDE.md`, an existing `.claude/CLAUDE.md`, or an existing `CLAUDE.local.md` | Local CLI discovery and routing file loading verified on 2.1.273. |
| Hermes Agent | `.hermes/skills/` | `AGENTS.md` | Native trust, skill discovery, and project routing verified on 0.23.5. |

Installer fixtures exercise filesystem behavior. Runtime checks used Skillx to install and remove the `preserve-focus` test fixture in disposable Git projects with isolated agent configuration. Codex `debug prompt-input` showed routing and skill metadata only while installed and left the skill body unloaded. Claude Code `/context` listed the project routing file and skill only while installed and reported zero API time. Hermes on Linux arm64 used its native trust handler, skill catalog, and project context builder. The fixture stayed out of its catalog until the project was trusted, and the fixture and managed routing disappeared after removal. The Hermes source revision was `a428f5344f777ccafe389c79d5b09384abef1437`. These checks ran without model requests. Model-driven selection, invocation, and completion remain unverified across all three targets.

Gemini CLI, Cursor, OpenCode, and other Agent Skills clients are future compatibility targets.

Use this record for agent versions and observed behavior. Skillx release versions
and the installer state schema have separate meanings under the
[versioning policy](versioning.md). When changing compatible surfaces, record
the tested agent version, platform, installation scope, and observed behavior.
Label fixture tests and static checks separately from native runtime evidence.
Claude Code 2.1.273 also listed both the repository's `CLAUDE.md` pointer and
its imported `AGENTS.md` in an isolated `/context` check with zero API time.

## OpenAI Codex

Codex discovers project skills in `.agents/skills/` from the working directory up to the Git root and user skills in `~/.agents/skills/`. It expects `name` and `description` in the skill's `SKILL.md` frontmatter. Codex can select a skill automatically or accept an explicit mention through `$` or the CLI's `/skills` selector. [Codex skill discovery and invocation](https://learn.chatgpt.com/docs/build-skills)

Codex reads project instructions from the root toward the working directory. Within each directory, a nonempty `AGENTS.override.md` takes priority over `AGENTS.md`, then configured fallback names apply. The combined project instructions are subject to `project_doc_max_bytes`, which defaults to 32 KiB. Codex also reads user instructions from its home directory, which defaults to `~/.codex`. Review overrides and the instruction budget if routing fails to appear. [Codex project instructions](https://learn.chatgpt.com/docs/agent-configuration/agents-md)

## Anthropic Claude Code

Claude Code discovers skills in `.claude/skills/` at project scope and `~/.claude/skills/` at user scope. It can select skills automatically based on their descriptions or accept an explicit `/skill-name` invocation. Claude Code reserves the names `synced` and `anthropic-skills` for its own skill handling. Plugins can carry the same folder format under `skills/` and expose namespaced commands such as `/plugin-name:skill-name`. Skillx uses project files for distribution in this foundation. [Claude Code skill discovery and plugins](https://code.claude.com/docs/en/skills)

Claude Code reads project instructions from `CLAUDE.md` or `.claude/CLAUDE.md` alongside private project notes in `CLAUDE.local.md`. User instructions normally live in `~/.claude/CLAUDE.md`. Project instructions closer to the launch directory appear later in context. In versions with native `AGENTS.md` support, adding a first `CLAUDE.md` can change which other instruction files load under the default project instruction setting. Skillx includes an import when it creates `CLAUDE.md` and finds existing project-root `AGENTS.md` instructions from the project. Check your agent's instruction settings if you also rely on `AGENTS.md` files in ancestor directories. Use `/context` in a fresh session to inspect loaded instruction sources. [Claude Code instruction discovery](https://code.claude.com/docs/en/memory)

## Hermes Agent

Hermes follows the Agent Skills format. It looks for project skills in `.hermes/skills/` and `.agents/skills/` at the nearest Git root, and it also has a profile skill directory, usually `~/.hermes/skills/`. A profile can add directories under `skills.external_dirs` in `config.yaml`. Skillx uses the Hermes-native project path. [Hermes skill locations and precedence](https://hermesagent.com/docs/user-guide/features/skills#project-local-skills) · [Upstream discovery implementation](https://github.com/NousResearch/hermes-agent/blob/4ad4c3cc7ed920f45885fa26476041937b27cadd/agent/skill_utils.py)

For project skill discovery, review the repository and then run `hermes skills trust` from its Git root using the Hermes profile you intend to use. This records the trust decision in that profile's configuration. Skillx leaves this decision to you. `hermes skills untrust` revokes trust for the whole project, including any other project skills. Leave trust in place if you still rely on those skills. A profile can disable project discovery with `skills.project_discovery: false`. [Hermes project trust](https://hermesagent.com/docs/user-guide/features/skills#trusting-a-project)

Hermes loads one family of persistent project instructions. `.hermes.md` and `HERMES.md` take priority, then the `AGENTS.md` chain, then Claude and Cursor files. At each directory in the `AGENTS.md` chain, Hermes checks `AGENTS.override.md`, `AGENTS.md`, then lowercase `agents.md`. The profile's `SOUL.md` is separate. [Hermes context loading](https://hermesagent.com/docs/user-guide/features/context-files) · [Upstream context implementation](https://github.com/NousResearch/hermes-agent/blob/4ad4c3cc7ed920f45885fa26476041937b27cadd/agent/prompt_builder.py)

Hermes advertises skill metadata and uses `skill_view` for full instructions or a specific reference. It also registers `/skill-name` for explicit invocation. The project discovery scanner can quarantine a skill after trust is granted. External directories can be modified by Hermes skill management when the process has write access, so treat them as shared mutable configuration. [Hermes skill discovery and usage](https://hermesagent.com/docs/user-guide/features/skills#progressive-disclosure) · [Hermes external directories](https://hermesagent.com/docs/user-guide/features/skills#external-skill-directories)
