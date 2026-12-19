# Architecture

## Catalog and progressive disclosure

Each directory in [the catalog](../skills/) is a portable Agent Skills package.
Its `SKILL.md` frontmatter contains the name and activation description.
Agents discover metadata first and open the instructions when relevant.
References, scripts, and assets live with the skill that uses them. Skills can
compose through their documented inputs and outputs with no dependency on a
central skill. Use standard optional metadata only where it improves portability.
[Agent Skills specification](https://agentskills.io/specification)

## Persistent routing

The [routing contract](../routing/contract.md) is a short standing instruction to
evaluate native skill metadata, load applicable instructions before acting, and
apply their completion criteria. It delegates relevance and execution to the
agent. General project conventions belong in the project's regular instruction
files. Workflows belong in individual skills. Adapter details stay in
[the installer](../scripts/skillx.py).

[AGENTS.md](../AGENTS.md) governs engineering work on this repository. The
installer reads the consumer contract from `routing/contract.md` and writes it
to the selected native instruction file in the target project.

The installer copies packages to each native folder and inserts a delimited
routing block in the selected project instruction file. Codex and Hermes share
one routing block when they use the same project. The installer uses a local
ownership record and fingerprints to distinguish managed assets from user content.
See [installation](installation.md) for the behavior on updates and removal.

## Reference designs

Anti-slop demonstrates native adapter paths and managed routing markers. Matt
Pocock's skills repository demonstrates independent skills, explicit composition,
and validation of skill metadata. Skillx uses these ideas in its own installer
and authoring contract. [Anti-slop installer](https://github.com/miqdadbadjuber/anti-slop/blob/37bbd153a9b41714acf04772ed0b6cb20660a234/cli/lib/install.mjs) ·
[Matt Pocock's invocation guidance](https://github.com/mattpocock/skills/blob/6634aff3416b6cd9cc6ac825ab68349096ff35eb/.agents/invocation.md)
