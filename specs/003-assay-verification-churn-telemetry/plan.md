# Plan 003: Verification vs. Rework Churn Telemetry in `assay`

**Branch:** `feat/assay-verification-churn-telemetry` | **Date:** 2026-12-11 | **Spec:** [spec.md](spec.md)

## REASONS Canvas

- **Requirements:** `FR-001`..`FR-007`, `INV-001`..`INV-004`, `SC-001`..`SC-004`.
- **Entities:** `StageAttribution`, `TrailChurnMetrics`, `StageTokenSummary`, `ChurnReport`.
- **Approach:** Upgrade `db.py` to `SCHEMA_VERSION = "2"` with idempotent `PRAGMA table_info` + `ALTER TABLE` migration; extend `md_parser.py` to extract round-level rework vs. clean counts and quench/smithy trail indicators; add evidence-only SPDD stage detection to `harvester_logs.py` (without storing prompts) and `code-review.md`/`smithy-log.md` fetching to `harvester_gh.py`; implement offline `compute_churn_telemetry()` in `estimator.py` and `assay churn` (`text|markdown|json`, `--if-configured`) in `assay_cli.py`; verify with unit + BDD tests and sync docs.
- **Structure:**
  - `skills/assay/scripts/db.py`
  - `skills/assay/scripts/md_parser.py`
  - `skills/assay/scripts/harvester_logs.py`
  - `skills/assay/scripts/harvester_gh.py`
  - `skills/assay/scripts/estimator.py`
  - `skills/assay/scripts/assay_cli.py`
  - `tests/test_assay_db.py`, `tests/test_assay_churn.py`, `tests/features/costing-estimate.feature`, `tests/test_assay_bdd.py`
  - `skills/assay/SKILL.md`, `README.md`, `docs/reference.md`, `CHANGELOG.md`
- **Operations:**
  - `db.init_db` -> v2 schema + idempotent v1->v2 migration (`0600`/`0700`, `journal_mode=DELETE`)
  - `md_parser.extract_trail_churn` -> factual counts from `specs/NNN-<slug>/`
  - `harvester_logs.sync_local_logs` -> explicit-marker stage attribution (`planning|temper|quench|hone|unknown`)
  - `harvester_gh.sync_github_history` -> fetch `code-review.md` & `smithy-log.md` + persist churn cols
  - `estimator.compute_churn_telemetry` + `assay_cli.py churn` -> offline `text|markdown|json` report
- **Norms:** Python 3.9+ stdlib only; SI units (`s`, `kB`, `h`); zero synthetic data; `Model: Gemini 4 Hydrogen (High)` commit trailer; Common Changelog under `## [Unreleased]`.
- **Safeguards:** `INV-001`..`INV-004` (zero prompt retention, no guessed stage splits, lossless v1->v2 migration, offline `< 2.0 s`, silent `--if-configured`).

## Baseline Measurements (from `origin/master @ a92042d`)

- `skills/assay/SKILL.md`: `34` lines (budget `<= 260`)
- `python3 -m unittest discover -s tests -p 'test_*.py' -v`: `44` tests OK (`1.886 s`)
- `python3 evals/run_eval.py --check-corpus`: `[PASS]`
- `tests/test_assay_db.py`: asserts `schema_version == "1"` on line 61 (to be updated for `"2"` + v1->v2 migration coverage)

## Phases

- **Phase 1 (BDD & Test-First Protocol — `T001`):** Add BDD scenario to `tests/features/costing-estimate.feature` + `tests/test_assay_bdd.py`, update `tests/test_assay_db.py` for v2 schema + v1->v2 migration, and write `tests/test_assay_churn.py`; confirm Red/Amber failure against `HEAD`.
- **Phase 2 (DB Schema & Trail Parser — `T002`, `T003`):** Implement `SCHEMA_VERSION = "2"` migration in `db.py` (`T002`) and factual SPDD trail parsers in `md_parser.py` (`T003`).
- **Phase 3 (Harvesters — `T004`, `T005`):** Implement evidence-only SPDD stage attribution in `harvester_logs.py` (`T004`) and `code-review.md`/`smithy-log.md` fetching & upsert in `harvester_gh.py` (`T005`).
- **Phase 4 (Estimator, CLI, Docs & Full Verification — `T006`, `T007`):** Implement `compute_churn_telemetry()` in `estimator.py` and `assay churn` in `assay_cli.py` (`T006`), update `skills/assay/SKILL.md`, `README.md`, `docs/reference.md`, and `CHANGELOG.md`, and pass all unit, BDD, eval, Sphinx, freshness, and `wp-local` gates (`T007`).
