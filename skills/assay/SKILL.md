---
name: assay
description: Use standalone on a PRD or tempered spec triplet, or automatically at temper's A++ gate, to estimate delivery timeline and 3-lens execution cost (Gemini/Claude API, date-ranged subscriptions, and local DGX Spark) from local historical GitHub and harness telemetry.
---

# Assay — Historical PRD Costing & Timeline Estimation

## Overview

`assay` (alias `prd-cost-estimate`) is an **optional, per-user opt-in** estimator that benchmarks `.prd/NNN_*.md` PRDs and `specs/NNN-<slug>/` triplets against locally cached GitHub PR timelines and local harness token logs (`~/.cache/damascus/costing.db`, `0600`), emitting `P25 / P50 / P80` bands, top-K historical analogs, and a 5-row comparison matrix across **Full Gemini**, **Full Claude**, **Mixed Gemini + Local Hardware**, **Mixed Claude + Local Hardware**, and **Full Local Hardware**.

Unless the user initializes `~/.config/damascus/pricing.json` (`0600`) or `~/.cache/damascus/costing.db` (`0600`), automated pipeline hooks (`--if-configured`) remain completely silent and write nothing. Private repository metadata and personal billing rates stay strictly outside git under `$XDG_CACHE_HOME/damascus/costing.db` and `$XDG_CONFIG_HOME/damascus/pricing.json`.

## CLI Commands

Resolve `assay_cli.py` portably (`.claude/skills/assay/scripts/assay_cli.py`, `.agents/skills/assay/scripts/assay_cli.py`, or `.gemini/skills/assay/scripts/assay_cli.py` in consumer repos, or `skills/assay/scripts/assay_cli.py` inside Damascus):

- **Sync GitHub + local harness telemetry (explicit online step):**
  - `python3 <assay_cli.py> sync --org <your-org> --months 18 --logs` (or set `"default_org"` in `pricing.json`)
  - `python3 <assay_cli.py> sync --logs-only` (offline local logs only)
- **Check cache & config status (100% offline):**
  - `python3 <assay_cli.py> status [--format text|json] [--as-of ISO8601]`
- **Initialize or inspect local 3-lens rate card:**
  - `python3 <assay_cli.py> pricing init [--force]`
  - `python3 <assay_cli.py> pricing show [--format text|json]`
- **Estimate a PRD or spec triplet (100% offline, `< 2.0 s`):**
  - `python3 <assay_cli.py> estimate <target> [--k 5] [--format markdown|json] [--as-of ISO8601] [--if-configured] [--write-report] [--append-review]`
- **Inspect verification vs. rework churn telemetry (100% offline, `< 2.0 s`):**
  - `python3 <assay_cli.py> churn [<spec_dir>] [--repo-dir <path>] [--db <path>] [--format text|markdown|json] [--if-configured]`

## Empirical Integrity

- `n_timeline` (all harvested PRs) and `n_tokens` (PRs with `exact_branch` or `repo_window` token telemetry) are always reported separately.
- When `costing.db` is missing (`n_timeline == 0`), status is `uncalibrated` (`matrix = []`).
- When `n_tokens < 3`, status is `timeline-only` and token/cost projections render as `N/A` (`null` in JSON) — never fabricated.
- In `assay churn`, harness sessions are attributed to `planning`, `temper`, `quench`, or `hone` **only** when explicit SPDD command/skill evidence (`/forge`, `/anvil`, `/temper`, `/quench`, `/hone`, `/smithy`, or `skills/<stage>/SKILL.md` reads) exists in local logs; unlabelled sessions stay `unknown`, and missing stage telemetry degrades honestly to `uncalibrated` / `N/A` (`null` in JSON). Zero prompt text is stored in `costing.db`.
- When `~/.config/damascus/pricing.json` is absent, `status`, `estimate`, `sync --logs`, `churn`, and `pricing show` fall back read-only to bundled `default_pricing.json`.
