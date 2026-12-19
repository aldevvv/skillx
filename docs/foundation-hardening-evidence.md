# Foundation Hardening evidence

Prepared for maintainer review against protected `main` at
[`330c6ef`](https://github.com/aldevvv/skillx/commit/330c6ef331e81a697b1ae82472c1c3038ae2755a).
Acceptance was pending when this record was prepared. The
[development lifecycle](development-phases.md#2-foundation-hardening) defines
the exit criteria.

## Implementation and verification

| Area | Evidence |
| --- | --- |
| Repository bootstrap and MIT license | The [bootstrap commit](https://github.com/aldevvv/skillx/commit/47f1c14a028adeb9dfc73c6d211e0bce5c2ba6d3) and [initial CI](https://github.com/aldevvv/skillx/actions/runs/50499861675) document delivery. GitHub identifies the license as MIT, and the reviewed [license](../LICENSE) matches the bootstrap file byte for byte. |
| Development scope and approvals | [Roadmap](roadmap.md), [development phases](development-phases.md), and [project policy](../project-policy.json) agree on Foundation Hardening. Production skills and releases are disabled, both quality gates are required, and `transition_authorization` is null. The policy and lifecycle were delivered in [PR #1](https://github.com/aldevvv/skillx/pull/1). |
| Engineering, writing, and agent guidance | The [engineering standards](engineering-standards.md) define implementation and verification expectations. [PR #2](https://github.com/aldevvv/skillx/pull/2) added the [writing standards](writing-standards.md) and concise engineering judgment in [AGENTS.md](../AGENTS.md). The proposed phase guidance now points agents to project policy. The native [Claude pointer](../CLAUDE.md) still imports that same file. |
| Versioning and releases | [Versioning](versioning.md) defines a SemVer contract and distinguishes public versions from installer state. [Release management](releases.md) defines authorization, verification, and recovery. GitHub listed no releases or tags during this review. |
| Protected-base and workflow validation | The [required workflow](../.github/workflows/validation.yml) uses protected-base policy and checks candidate workflows using the protected checker and pinned dependencies after their initial adoption. The [workflow security policy](workflow-security.md) describes the boundaries, including review of changes the validator cannot assess. |
| Regression evidence | The 50 baseline tests passed locally. [Policy tests](../tests/test_policy.py) and [workflow tests](../tests/test_workflow_security.py) cover valid changes and rejected phase, release, credential, and workflow changes. [Installer tests](../tests/test_skillx.py) cover native destination layouts, routing blocks, updates, removal, and rollback using disposable projects. |
| Protected delivery | The required check passed on [PR #1](https://github.com/aldevvv/skillx/actions/runs/50501993136), [PR #2](https://github.com/aldevvv/skillx/actions/runs/50504389958), and their resulting `main` commits ([first](https://github.com/aldevvv/skillx/actions/runs/50502070395), [second](https://github.com/aldevvv/skillx/actions/runs/50504460089)). The [active ruleset](https://github.com/aldevvv/skillx/rules/29986920) requires `Repository validation` and has zero mandatory approving reviews. |
| Preserved product scope | The installer and [consumer routing contract](../routing/contract.md) match the bootstrap versions byte for byte. Repository validation found zero published skills and one test fixture. |

## Runtime evidence and review limits

An isolated Claude Code 2.1.273 `/context` check during this review listed
`CLAUDE.md` and the imported `AGENTS.md` with zero API time. The
[compatibility record](compatibility.md) contains the prior native discovery
and routing results for Codex, Claude Code, and Hermes Agent. Those installer
runtime probes were reviewed as recorded evidence. Model-driven activation
remains unverified.

The maintainer still evaluates the trust boundary, security impact, and
sufficiency of the exit evidence. Passing CI verifies the checks exercised
by the workflow. It does not independently guarantee maintainer review or
prove arbitrary workflow code safe. Independent verification of trust-sensitive
changes remains a potential future improvement.

The [trust-boundary governance PR procedure](../GOVERNANCE.md#trust-boundary-changes)
applies to the proposed finalization. The maintainer must explicitly approve
its merge and separately decide whether the phase exit criteria are met.
Authorization and activation of Quality and Reliability are future operations
under the [phase transition procedure](development-phases.md#authorize-and-activate-a-phase).
