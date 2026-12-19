# Versioning

Skillx adopts [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html)
for project releases. A checkout is identified by its commit until a release
is published. `release_version` in [project policy](../project-policy.json)
is the latest version prepared in the changelog. A GitHub Release and its
associated tag identify the published version.

## Public compatibility contract

The installer contract includes documented commands, flags, exit behavior,
default scope and native locations, and what install, update, status, and remove
promise to preserve. It covers the ability to read, safely migrate, or recover
supported installer state and existing managed routing blocks. Persistent routing
changes must preserve its role normalizing discovery and selective activation,
including the documented ownership and removal behavior. Changelog entries
should describe observable changes to these interfaces.

Internal Python functions, private state fields, and storage layout can evolve
as long as the documented behavior and supported upgrade paths are preserved.
The installer state-schema integer, currently `1`, identifies on-disk data
independently of release versions. Change it when readers need to distinguish incompatible state
formats, and document which versions can migrate or recover the state. Agent
versions and tested surfaces belong in the [compatibility
record](compatibility.md). Individual skills have no independent version scheme
yet. A future scheme must define its own compatibility contract.

## Selecting a version

| Series | Change | Increment |
| --- | --- | --- |
| `0.MINOR.PATCH` | Backward-compatible fix, maintenance, or documentation-only release | Patch |
| `0.MINOR.PATCH` | New public capability or any intentional breaking change | Minor, reset patch to zero |
| `1.0.0` and later | Backward-compatible bug fix | Patch |
| `1.0.0` and later | Backward-compatible functionality or public deprecation | Minor, reset patch to zero |
| `1.0.0` and later | Incompatible change to a public interface or supported upgrade path | Major, reset minor and patch to zero |

Prefer compatibility also before 1.0. Document breaking changes and affected
users, with migration steps, recovery options, and relevant state-schema changes.
Announce public deprecations in the changelog and affected docs, naming the
replacement and removal criteria where known. Handle urgent security changes
through the [security policy](../SECURITY.md).

Use `-alpha.N` for early integration, `-beta.N` for broader validation, and
`-rc.N` for candidate builds with release scope settled. Start `N` at one.
Each prerelease precedes its corresponding final release. Skillx release tags
use `vMAJOR.MINOR.PATCH` with the optional prerelease suffix. Release identifiers
omit build metadata.

## Changelog

Keep one `Unreleased` section first. Record material behavior, compatibility,
governance, security, and breaking changes there as they land. In a separately
authorized release-preparation PR, move release entries under a heading matching
`release_version` exactly, without the tag's `v` prefix. Retain a fresh
`Unreleased` section. List unique release headings in descending SemVer order.
