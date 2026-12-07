# Damascus — Feature & Reality Atlas

Verified against `origin/master` @ `53708da` (2026-12-07).

**20 features across 4 clusters** (derived from `build.py`): **20 Shipped** · **0 Backend only** · **0 Partial** · **0 Spec only**.

Every entry below was cross-checked directly against shipped files on `origin/master`, unit tests (`tests/test_scripts_security.py`), end-to-end tests (`tests/smoke.sh`, `tests/dogfood_e2e.sh`), the evaluation harness (`evals/run_eval.py`), and local Woodpecker CI (`.woodpecker/`).

## Clusters

- [Cluster 01 — Pipeline Stages & Orchestrator](clusters/cluster-01-pipeline-stages.md) (`01`–`06`: `smithy`, `forge`, `anvil`, `temper`, `quench`, `hone`)
- [Cluster 02 — Agents, Installer & Vendored Harnesses](clusters/cluster-02-agents-and-harnesses.md) (`07`–`10`: `install.sh`, quench agents, review agents, `superpowers` `v7.0.2` & `spec-kit` `v1.4.8`)
- [Cluster 03 — Mechanized CLI Gates & Evaluation Harness](clusters/cluster-03-cli-gates-and-evals.md) (`11`–`17`: all 7 `scripts/damascus-*` commands & `evals/run_eval.py`)
- [Cluster 04 — Local Woodpecker CI, Sphinx Docs & Worked Example](clusters/cluster-04-ci-docs-and-examples.md) (`18`–`20`: `.woodpecker/`, `docs/`, `examples/cart-discounts/`)

## Files

- [`atlas.html`](atlas.html) — self-contained filterable HTML atlas (open directly via `file://`; regenerate via `python3 build.py`)
- [`atlas.md`](atlas.md) — all 4 clusters concatenated for single-file reading
- [`live-api-surface.md`](live-api-surface.md) — machine-derived inventory of shipped skills, agents, CLI commands, CI lanes, submodule tags, and docs at `53708da`
- [`atlas.json`](atlas.json) — masthead metadata and provenance copy

## Status Vocabulary

- **Shipped** — implemented, wired, and verified against live source files and tests on `origin/master`
- **Backend only** — backend/CLI contract exists without its companion user-facing surface
- **Partial** — partially wired or missing a documented gate
- **Spec only** — documented in specs/PRDs with no shipped implementation
