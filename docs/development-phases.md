# Development phases

[Project policy](../project-policy.json) is the machine-readable source for the
active phase, its capabilities, release eligibility, and required checks.
Completed phases have an evidence record. Later phases are planned. Exit requires
evidence and explicit maintainer acceptance under the [Definition of
Done](engineering-standards.md#definition-of-done).

## 1. Repository Bootstrap

**Completed.** Establish the project, MIT license, canonical catalog layout,
installer, persistent routing, CI, and protected Git delivery. This phase has
no dependency. The bootstrap commit contains the working foundation and fixture
tests. The initial CI run and active ruleset satisfy the delivery criteria.
[Bootstrap commit](https://github.com/aldevvv/skillx/commit/47f1c14a028adeb9dfc73c6d211e0bce5c2ba6d3) ·
[Initial CI](https://github.com/aldevvv/skillx/actions/runs/50499861675) ·
[Protection](https://github.com/aldevvv/skillx/rules/29986920)

## 2. Foundation Hardening

Establish development governance, versioning, release procedures, and a mandatory
quality gate. Depends on Repository Bootstrap. Exit requires the documented
policies to be merged through protected `main`, passing mandatory checks, and
positive and negative evidence for the enforcement rules. The phase includes
[writing standards](writing-standards.md) and a repository-wide
[workflow security review and gate](workflow-security.md). Preserve the installer
and routing regressions and the empty published catalog. Contributors and coding
agents must not develop production skills during foundation work without explicit
maintainer authorization. Catalog changes still require Capability Development
to be active on protected `main`.

The [Foundation Hardening evidence](foundation-hardening-evidence.md) supports
maintainer review. Phase acceptance is a separate decision from merging a
governance PR. Authorization and activation of the next phase follow the
process below.

## 3. Quality and Reliability

Strengthen installer recovery and maintain repeatable compatibility probes.
Depends on Foundation Hardening. Exit requires tested recovery for relevant
failure and persistence boundaries, actionable diagnostics, and an updated
compatibility record that separates observed runtime behavior from fixtures and
unverified behavior.

## 4. Distribution and Compatibility

Validate the supported installation and upgrade workflow and document version
selection, agent prerequisites, and recovery. Depends on Quality and Reliability.
Exit requires a clean-checkout install, upgrade, and removal record for supported
surfaces, including evidence of routing and discovery or an explicit support
limitation. This phase permits preparation of authorized pre-1.0 releases.

## 5. Capability Development

Accept narrowly scoped, portable skills with clear activation, boundaries,
and completion criteria. Depends on Distribution and Compatibility and an
approved activation for this phase. Exit requires a reviewed catalog with
positive and negative activation evidence, documented requirements, and
verification of tested outcomes.

## 6. Stable Release Readiness

Assess the public compatibility contract, upgrade and recovery paths, and
maintainer support expectations. Depends on Capability Development. Exit requires
reviewed migration guidance, evidence against the supported compatibility matrix,
and an approved release checklist. Stable versions are eligible in this phase
subject to separate release authorization.

## Authorize and activate a phase

1. Propose only the next phase. Create `docs/decisions/<next-phase>.md` with
   `## Decision` and `## Exit evidence` sections. Record the scope, previous
   phase exit evidence, and any agreed deferrals.
2. In the authorization PR, keep the current phase and capabilities. Set
   `transition_authorization` in the policy to an object with `phase`,
   `decision` (a Skillx GitHub issue or PR URL), and `validation_run`
   (a Skillx GitHub Actions run URL). The maintainer confirms the evidence
   and merges this PR through protected `main`.
3. In a separate activation PR, advance the phase, set its capability fields,
   update the roadmap's active-phase link, and clear the consumed authorization.
   Keep the approved decision record intact. The activation PR is evaluated
   using the old phase's capability limits.
4. Submit newly permitted work after activation has merged. Releases continue to
   require the [release process](releases.md).

Policy schema 1 uses the phase slug as `active_phase`. Its capability fields are
`production_skills` (enabled from Capability Development) and
`release_eligibility` (`none`, `pre-1.0` from Distribution and Compatibility, or
`stable` from Stable Release Readiness). The `release_version` field is null
until release preparation selects an eligible version. `quality_gates` lists
repository validation and unit tests. The guard checks the evidence record and
URL forms. The maintainer verifies that the cited decisions and runs substantiate
the transition.
