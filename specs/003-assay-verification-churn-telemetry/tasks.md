# Tasks: Verification vs. Rework Churn Telemetry in `assay`

**Input**: `specs/003-assay-verification-churn-telemetry/{spec,plan}.md`

## Phase 1: BDD & Test-First Churn Suite

- [x] T001 [US1] [US2] [US3] Add BDD scenario for verification vs. rework churn telemetry to `tests/features/costing-estimate.feature` and `tests/test_assay_bdd.py`, update `tests/test_assay_db.py` for v2 schema & v1->v2 migration, and author `tests/test_assay_churn.py` covering `md_parser` trail churn, evidence-only stage attribution, GitHub blob harvest, `assay churn` (`text|markdown|json`), honest `uncalibrated` degradation, `--if-configured` silence, and `< 2.0 s` 1k/5k benchmark.
  - Files: `tests/features/costing-estimate.feature`, `tests/test_assay_bdd.py`, `tests/test_assay_db.py`, `tests/test_assay_churn.py`
  - Satisfies: FR-001, FR-002, FR-003, FR-004, FR-005, FR-006, INV-001, INV-002, INV-003, INV-004
  - Gate: `python3 -m unittest tests.test_assay_churn tests.test_assay_db tests.test_assay_bdd` fails on missing v2/churn assertions (Amber)

## Phase 2: Database Migration & Markdown Trail Parser

- [x] T002 [US1] Implement `SCHEMA_VERSION = "2"` and idempotent `ALTER TABLE` migration in `skills/assay/scripts/db.py` (new `spec_artifacts` churn columns + `harness_sessions.stage`, preserving v1 rows and `0600`/`0700` permissions).
  - Files: `skills/assay/scripts/db.py`
  - Satisfies: FR-001, FR-007, INV-003
  - Gate: `python3 -m unittest tests.test_assay_db -v` exits `0`
- [x] T003 [US1] Extend `skills/assay/scripts/md_parser.py` with `parse_review_md` clean/rework round counts, `parse_code_review_md`, `parse_quench_log_md`, `parse_smithy_log_md`, `parse_spec_scr_ids`, and `extract_trail_churn(spec_dir)`.
  - Files: `skills/assay/scripts/md_parser.py`
  - Satisfies: FR-002, FR-007
  - Gate: `python3 -m unittest tests.test_assay_md_parser tests.test_assay_churn -v` passes parser cases

## Phase 3: Local Log & GitHub Harvesters

- [x] T004 [US2] Implement evidence-only SPDD stage attribution (`planning`, `temper`, `quench`, `hone`, `unknown`) across `claude`, `agy`, `opencode`, and `dgx` in `skills/assay/scripts/harvester_logs.py` with zero prompt retention.
  - Files: `skills/assay/scripts/harvester_logs.py`
  - Satisfies: FR-003, FR-007, INV-001, INV-002
  - Gate: `python3 -m unittest tests.test_assay_harvester_logs tests.test_assay_churn -v` passes stage attribution & zero-prompt-leakage cases
- [x] T005 [US1] Extend `skills/assay/scripts/harvester_gh.py` to fetch `code-review.md` and `smithy-log.md` blobs and persist all v2 `spec_artifacts` churn columns.
  - Files: `skills/assay/scripts/harvester_gh.py`
  - Satisfies: FR-004, FR-007
  - Gate: `python3 -m unittest tests.test_assay_harvester_gh tests.test_assay_churn -v` passes GH churn harvest cases

## Phase 4: Offline `assay churn` Estimator, CLI, Docs & CI

- [x] T006 [US3] Implement `compute_churn_telemetry()` in `skills/assay/scripts/estimator.py` and the `churn` subcommand (`--repo-dir`, `[target]`, `--db`, `--pricing`, `--format text|markdown|json`, `--if-configured`) in `skills/assay/scripts/assay_cli.py`.
  - Files: `skills/assay/scripts/estimator.py`, `skills/assay/scripts/assay_cli.py`
  - Satisfies: FR-005, FR-007, INV-002, INV-004, SC-001, SC-002
  - Gate: `python3 -m unittest discover -s tests -p 'test_*.py' -v` passes with 0 failures and 0 skips
- [x] T007 [US4] Update `skills/assay/SKILL.md` (`<= 260` lines), `README.md`, `docs/reference.md`, and `CHANGELOG.md` (`## [Unreleased]`), and run full verification (`bash -n`, `shellcheck`, `unittest`, `tests/smoke.sh`, `tests/dogfood_e2e.sh`, `./install.sh eval`, `evals/run_eval.py --check-corpus`, `sphinx-build -W --keep-going -n`, `check_control_plane_decay.py`, and `wp-local run --sync .`).
  - Files: `skills/assay/SKILL.md`, `README.md`, `docs/reference.md`, `CHANGELOG.md`, `specs/003-assay-verification-churn-telemetry/quench-log.md`, `specs/003-assay-verification-churn-telemetry/code-review.md`, `specs/003-assay-verification-churn-telemetry/smithy-log.md`
  - Satisfies: FR-006, FR-007, SC-003, SC-004
  - Gate: `wp-local status .` reports `wp-local: gate ALLOW` on `HEAD`
