# elisecms Engine Upgrade & Rollback Runbook

This runbook covers moving the site to a new version of the `elisecms` engine,
and rolling back if the upgrade is unhealthy. Everything is driven through git
and Railway — there is no admin UI.

## Model

- Distribution: **git-pinned dependency**. The repo-site pins an exact engine
  release in `requirements.txt`:
  `elisecms @ git+https://github.com/arrokincom/irinanicucom@vX.Y.Z`
- User-facing upgrade = change the tag → commit → push → Railway rebuilds.
- The engine and content share a versioned **theme contract**, identified by
  `schema_version` in `pages/_shared/schema.toml`. The engine refuses to boot
  against a `schema_version` it does not support.

## Versioning convention

- Engine releases follow Semantic Versioning, tagged `vX.Y.Z`.
- **MAJOR**: breaking theme-contract change. Bumps the supported
  `schema_version`. Marked `BREAKING` in `CHANGELOG.md`.
- **MINOR**: backwards-compatible features. Existing themes keep rendering.
- **PATCH**: backwards-compatible bug fixes.
- The engine MAJOR version tracks the `schema_version` it freezes:
  `elisecms 1.x` ⇒ `schema_version = 1`.

## Pre-upgrade checklist

- [ ] Read `CHANGELOG.md` for every version between the current pin and the
      target. Note any `BREAKING` entries.
- [ ] Confirm whether the bump is MAJOR. If so, the theme contract changed.
- [ ] For a MAJOR bump: update templates and bump
      `pages/_shared/schema.toml` (`schema_version`) to match the new contract,
      in the same change set as the tag bump.
- [ ] Confirm the current production deployment is healthy (so you have a known
      rollback target).

## Upgrade procedure

1. Update the pinned tag in `requirements.txt`:
   - From: `elisecms @ git+https://github.com/arrokincom/irinanicucom@v1.0.0`
   - To:   `elisecms @ git+https://github.com/arrokincom/irinanicucom@v1.1.0`
2. For a MAJOR upgrade, include the template + `schema.toml` updates in the same
   commit.
3. Commit and push to `main`.
4. Railway rebuilds and redeploys against the new tag.
5. Watch the Railway build/deploy logs through startup.
6. Run the smoke checks (below) against the Railway deployment URL before any
   custom-domain cutover.

## Compatibility failure behavior (expected, safe)

If the new engine does not support the content's `schema_version`, startup fails
**cleanly**:

- The boot-time schema check raises before the app serves traffic.
- Railway logs an explicit error, for example:
  `pages/_shared/schema.toml: schema_version must be 1; got 2. this content
  targets a newer theme contract (schema_version 2); it requires elisecms >= the
  release that supports schema_version 2. Bump the elisecms tag pinned in
  requirements.txt. See README, 'Upgrading the engine'.`
- The process exits non-zero, so the new deployment never becomes healthy and
  Railway keeps the previous healthy deployment in rotation.
- Net effect: an incompatible upgrade does **not** take the site down.

Resolution: either pin an engine version that supports the content's
`schema_version`, or update the content/templates to the new contract and bump
`schema.toml`, then push again.

## Smoke checks (post-upgrade)

Run against the Railway deployment URL first:

```bash
BASE_URL="https://<railway-deploy-host>"
curl -i "$BASE_URL/healthz"
curl -i "$BASE_URL/"
curl -i "$BASE_URL/fr/"
curl -i "$BASE_URL/en/"
curl -i "$BASE_URL/fr/about/"
curl -i "$BASE_URL/en/about/"
curl -i "$BASE_URL/sitemap.xml"
curl -i "$BASE_URL/robots.txt"
```

- [ ] `/healthz` returns `200` with `{"status":"ok"}`.
- [ ] `/` returns `302`; language home pages return `200`.
- [ ] About pages return `200` in both languages.
- [ ] `/sitemap.xml` and `/robots.txt` return `200`.
- [ ] No `5xx` and no startup validation errors in logs.

## Rollback

Rollback requires no engine code change — only reverting the pin.

1. Identify the commit that changed the `elisecms` tag in `requirements.txt`.
2. Revert it:
   ```bash
   git revert <commit-that-bumped-the-tag>
   git push origin main
   ```
   For a MAJOR upgrade, the revert also restores the previous templates and
   `schema.toml` if they were changed in the same commit.
3. Railway rebuilds against the previous tag and redeploys the prior engine.
4. Re-run the smoke checks against the restored deployment.
5. Confirm the custom domain resolves to a healthy build.

Alternative: if a Railway release rollback is available, redeploying the last
healthy release restores service immediately while you prepare the git revert.

## Decision rules

- **Roll back if:** `/healthz` fails, any core route fails, `5xx` errors appear
  during smoke checks, or the new engine boots but renders broken pages.
- **No action needed if:** the incompatible engine failed to boot — the previous
  deployment is still serving. Fix the pin or content, then push again.
- **Keep live if:** all critical routes work, health is green, and no blocking
  regressions are visible.
