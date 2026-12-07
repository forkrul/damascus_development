# Maintaining Damascus

On-demand procedures for cutting releases and bumping vendored submodules. Keep these out
of always-loaded agent context (`AGENTS.md`); consult this page when performing either task.

## Cutting a release

Damascus follows SemVer. Breaking changes to a skill contract or to `install.sh` behavior
bump the major version (the minor version while pre-1.0). Consumers pin tags (see the
[README](https://github.com/forkrul/damascus_development/blob/master/README.md#quick-start)) — never
point them at `master`.

1. On a branch from `master`, move the `[Unreleased]` entries in
   [`CHANGELOG.md`](https://github.com/forkrul/damascus_development/blob/master/CHANGELOG.md) under
   a `## [X.Y.Z] - YYYY-MM-DD` heading, rewrite or drop its notice (for 0.1.0:
   `_Initial release._`), and add an `[X.Y.Z]: …/releases/tag/vX.Y.Z` link definition at
   the bottom. Leave an empty `## [Unreleased]` heading above it. Entries follow
   [Common Changelog](https://common-changelog.org/): one line, imperative, each with a PR
   or commit link, no CI/dotfile noise (keeping `[Unreleased]` is this repo's one
   deliberate deviation).
2. Open a PR, wait for green `wp-local run --sync .` CI, and rebase-merge into `master`.
3. From updated `master`, tag and push:

   ```bash
   git tag vX.Y.Z && git push origin vX.Y.Z
   ```

4. The [`Release`](https://github.com/forkrul/damascus_development/blob/master/.github/workflows/release.yml)
   workflow publishes the GitHub Release using that changelog section as its body. It fails
   if the tag has no matching changelog heading — fix the changelog and re-tag rather than
   editing the release by hand.

## Bumping vendored submodules

`vendor/superpowers` and `vendor/spec-kit` are **pinned submodules**. Never edit files
inside `vendor/`.

- **Dependabot PRs:** Dependabot opens monthly submodule bump PRs targeting upstream head
  commits. CI intentionally fails unless each pointer sits exactly on an upstream tag named
  in `README.md`. Treat Dependabot PRs as a signal that a new upstream release may exist:
  close them and bump to the upstream tag by hand.
- **Manual tag bump:**
  1. Fetch tags inside the submodule and check out the target release tag:

     ```bash
     git -C vendor/superpowers fetch --tags
     git -C vendor/superpowers checkout vX.Y.Z
     ```

  2. Update the **Vendored submodules** table in `README.md` with the new tag.
  3. When `vendor/superpowers` adds or renames skills, review the **DENY / KEEP /
     CONDITIONAL** table in `README.md` and the `SUPERPOWERS_KEEP` array in `install.sh`
     (a new upstream skill overlapping a stage or routing into a DENY skill becomes DENY;
     a renamed KEEP skill updates `SUPERPOWERS_KEEP`). CI fails until every upstream skill
     is classified.
  4. Record the bump in `CHANGELOG.md` under `## [Unreleased]`, run `tests/smoke.sh`,
     `./install.sh eval`, and `wp-local run --sync .`, and open a PR.
