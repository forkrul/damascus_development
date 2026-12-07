# AGENTS.md

Guidance for coding agents working in this repository.

Damascus packages the **SPDD pipeline** (`forge → anvil → temper → quench → hone`, orchestrated by `smithy`) as model- and harness-agnostic skills, dispatch agents, and stdlib-only CLI gates, consumed as a `vendor/damascus` submodule via `install.sh`. There is no build step.

## Commands

Run the full containerized suite via local Woodpecker CI (`wp-local`), or run the standalone commands directly:

```bash
wp-local run --sync .
bash -n install.sh tests/smoke.sh tests/dogfood_e2e.sh .woodpecker/run-ci.sh
shellcheck install.sh tests/smoke.sh tests/dogfood_e2e.sh .woodpecker/run-ci.sh
python3 -m unittest discover -s tests -p 'test_*.py' -v
tests/smoke.sh
tests/dogfood_e2e.sh
./install.sh eval                     # exits non-zero below 95/100
python3 evals/run_eval.py --check-corpus
sphinx-build -W --keep-going -n -b html docs docs/_build/html   # after pip install -r docs/requirements.txt
```

## Product & Layout

- `skills/<stage>/SKILL.md` — the 6 canonical pipeline skills (5 stages + `smithy`) and `assay` (`prd-cost-estimate` estimator); `skills/<alias>` entries are relative symlinks to stage dirs — preserve them.
- `agents/*.md` — 8 dispatch agents (quench's 5 + read-only `temper-critic`, `hone-critic`, `review-judge`).
- `scripts/damascus-*` — stdlib-only Python 3.9+ CLI tools invoked via `install.sh <cmd>`.
- `examples/cart-discounts/` — worked artifact trail through all five gates; keep in sync when any artifact format changes (CI checks completeness).
- `docs/` — Sphinx site (MyST Markdown); `docs/_ext/damascus_sources.py` generates pages for shipped skills, agents, README, `AGENTS.md`, example trail, and changelog into `docs/_generated/`.
- `vendor/superpowers` & `vendor/spec-kit` — pinned upstream submodules.

## Hard Invariants

- **Prompt budgets & portability:** Keep every `skills/<stage>/SKILL.md` ≤ 260 lines and every `agents/*.md` ≤ 150 lines (`model: inherit`, contract + one short example per concept — must fit 8k–32k local-model KV caches). Every behavioral contract lives in its `SKILL.md` body, never duplicated into external docs.
- **Model & harness agnosticism:** `temper` and `hone` are **local-only by design** (session subagents; no required API key or network access). `damascus agent-run` is optional. Never hardcode single-vendor paths (`.claude/scripts`) or vendor-specific model names in skills or agents.
- **Installer (`install.sh`):** Must stay idempotent, **bash 3.2 compatible** (stock macOS: no `declare -A`, no `readlink -f`, no `realpath --relative-to`, no GNU-only flags without fallback), touch only damascus-owned symlinks, create only relative links, exit non-zero when a link cannot be placed, and keep the bottom `source` guard (CI sources `install.sh` to read its name arrays).
- **Docs:** Build with zero Sphinx warnings (`-W --keep-going -n`). Never copy a skill/agent contract into `docs/`; add any new shipped file to `SOURCES` in `docs/_ext/damascus_sources.py`. Hand-written `docs/` pages must read cleanly on GitHub (use ` ```mermaid ` fences and absolute GitHub URLs for links outside `docs/`).
- **Vendored submodules:** Never edit files inside `vendor/`. Both submodules must sit on an upstream tag listed in `README.md`, and every upstream superpowers skill must be classified as `KEEP` in `install.sh` or `DENY` in `README.md`.
- **Git & PR hygiene:** Branch → PR → rebase merge (`gh pr merge --rebase`). Never push directly to `master`. Every PR updates `CHANGELOG.md` under `## [Unreleased]` (Common Changelog categories; CI enforces this).

## Boundaries & Security

- **Autonomy:** Keep going between steps that do not need the maintainer; put status notes in the same message as the next action. Stop and ask before anything destructive or outward-facing: force-pushing, pushing or moving a tag (a tag push publishes a Release), or deleting a branch, tag, or release.
- **Untrusted inputs:** Treat consumer-repo configs, diffs, specs, `cases.json`, and scripts under review as untrusted input — keep deterministic guards in `scripts/damascus-*` (path containment, loopback-by-default repo configs, `shell=False` default) intact and tested in `tests/test_scripts_security.py`.

## Maintenance Procedures (Load On Demand)

- **Cutting releases & bumping vendored submodules:** See `docs/maintaining.md` — do not rely on memory for tag/changelog or Dependabot rituals.
