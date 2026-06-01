# Changelog

All notable changes to the `elisecms` engine are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## Versioning convention

`elisecms` is distributed as a git-pinned dependency. A repo-site pins an exact
engine release in `requirements.txt`:

```
elisecms @ git+https://github.com/arrokincom/irinanicucom@v1.0.0
```

Releases are tagged `vX.Y.Z`:

- **MAJOR** — a breaking change to the **theme contract** (the render-context
  variables and Jinja globals frozen in `elisecms/theme.py`). Every breaking
  contract change is marked `BREAKING` below and bumps the supported
  `schema_version`. The engine's MAJOR version tracks the `schema_version` it
  freezes: `elisecms 1.x` supports `schema_version = 1`.
- **MINOR** — backwards-compatible features (new optional globals, new
  endpoints, new config keys) that keep existing themes rendering unchanged.
- **PATCH** — backwards-compatible bug fixes with no contract change.

Content declares the contract it expects via `pages/_shared/schema.toml`
(`schema_version`). At startup the engine refuses to boot against a
`schema_version` outside the range it supports, so an engine upgrade can never
silently break a theme. See the README section "Upgrading the engine" and the
runbook [docs/runbooks/engine-upgrade.md](docs/runbooks/engine-upgrade.md).

## [Unreleased]

## [1.0.0] - 2026-06-01

First stable release. Freezes the theme contract at `schema_version = 1` and
establishes the git-pinned upgrade mechanism.

### Added

- Versioned theme contract: render-context keys and Jinja globals frozen in
  `elisecms/theme.py`, validated against content's `schema_version` at boot.
- Boot compatibility check: content declaring an out-of-range `schema_version`
  fails startup with explicit, directional guidance (which way to move the
  engine pin) and a non-zero exit, leaving the previous deployment in place.
- `cms.toml` configuration with environment-variable overrides.
- Engine packaged as the installable `elisecms` distribution.
- Upgrade and rollback runbook (`docs/runbooks/engine-upgrade.md`).

[Unreleased]: https://github.com/arrokincom/irinanicucom/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/arrokincom/irinanicucom/releases/tag/v1.0.0
