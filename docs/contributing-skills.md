# Authoring skills

Consult the [active policy](../project-policy.json) and [development
lifecycle](development-phases.md) before implementing a production skill.
This guide describes the criteria that apply when the catalog phase is authorized.

Start with one repeatable job. Identify suitable requests, similar requests that
should stay outside the skill, and a concrete outcome that can be verified.
Describe those cases in a skill proposal before investing in extensive scripts
or references.

Store one skill per directory under [the catalog](../skills/). Its directory
name must match the unique frontmatter name. Use lowercase ASCII letters,
digits and single separating hyphens, with a maximum of 64 characters.
Provide a description of at most 1,024 characters that states both the
capability and its activation conditions. Use the standard frontmatter fields
and metadata types. [Agent Skills specification](https://agentskills.io/specification)

Write concise instructions covering inputs, important decisions, boundaries, and
completion criteria. Explain how the agent should proceed when a dependency,
permission, or necessary input is missing. Prefer separate references under
`references/` when they will be read selectively. Link to materials inside the
skill bundle. Make tool requirements explicit and avoid binding portable
instructions to a particular model. When skills compose, identify the related
capability and what it needs.

Include scripts only when a repeatable operation benefits from automation.
Document their side effects, dependencies, and verification steps. Keep secrets
outside skills and examples. Give reviewers at least one positive activation
case, one nearby negative case, and a way to assess the result. Clearly label
static checks, local fixture checks, and tests run in a real agent session.
Follow the [contribution workflow](../CONTRIBUTING.md) before submitting.
