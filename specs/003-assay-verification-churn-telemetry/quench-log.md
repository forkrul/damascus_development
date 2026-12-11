# Quench Execution Log — `003-assay-verification-churn-telemetry`

- **BDD (`tests/features/costing-estimate.feature`)**:
  - Added `Scenario: Verification vs. rework churn telemetry with evidence-only stage attribution` bound in `tests/test_assay_bdd.py` (`_scenario_6_verification_churn_telemetry`); `python3 scripts/damascus-bdd-check --repo .` → `OK: 1 .feature file(s) (6 total scenarios) verified bound.`
- **Phase 1 (`T001`)**:
  - `T001`: Updated `tests/test_assay_db.py` (`schema_version == "2"` + v1->v2 migration test) and authored `tests/test_assay_churn.py` (`7` test methods covering trail parsing on `examples/cart-discounts/` & `specs/002-hone-proof-test-integrity-audit/`, `STALL:`/`BYPASS:`/`SCR-\d+` deduplication, evidence-only stage attribution across Claude/AGY/OpenCode/DGX with zero prompt retention, GitHub `code-review.md`/`smithy-log.md` harvesting, `assay churn` formats & `--if-configured` silence, v1 read-only safety, and `< 2.0 s` `1 000`-PR/`5 000`-session benchmark).
  - `amber`: `python3 -m unittest tests.test_assay_churn tests.test_assay_db tests.test_assay_bdd -v` → `FAILED (failures=5, errors=5)` (zero skips).
- **Phase 2 (`T002`–`T003`)**:
  - `T002`: Bumped `SCHEMA_VERSION = "2"` in `skills/assay/scripts/db.py` with idempotent `ALTER TABLE` migration (`table_columns` allowlist + `_migrate_table_columns`), post-migration `idx_sess_stage`, and `0600`/`0700` permission enforcement. `tests.test_assay_db` → `5/5 OK`.
  - `T003`: Extended `skills/assay/scripts/md_parser.py` with shared `_parse_round_log_md`, `parse_code_review_md`, `parse_quench_log_md`, `parse_smithy_log_md`, `parse_spec_scr_ids`, `extract_trail_churn_from_texts`, and `extract_trail_churn`. `tests.test_assay_md_parser` + `AssayChurnParserTests` → `6/6 OK`.
- **Phase 3 (`T004`–`T005`)**:
  - `T004`: Implemented evidence-only `detect_spdd_stage` and zero-prompt-storage stage attribution across `claude`, `agy`, `opencode`, and `dgx` in `skills/assay/scripts/harvester_logs.py`. `tests.test_assay_harvester_logs` + `AssayStageAttributionTests` → `3/3 OK`.
  - `T005`: Extended `skills/assay/scripts/harvester_gh.py` to fetch `code-review.md` and `smithy-log.md` blobs and persist all v2 `spec_artifacts` churn columns. `tests.test_assay_harvester_gh` + `AssayGhChurnHarvestTests` → `5/5 OK`.
- **Phase 4 (`T006`–`T007`)**:
  - `T006`: Added `compute_churn_telemetry()` in `skills/assay/scripts/estimator.py` and the offline `churn` subcommand (`text|markdown|json`, `--repo-dir`, `[target]`, `--db`, `--pricing`, `--if-configured`) in `skills/assay/scripts/assay_cli.py`.
  - `green`: `python3 -m unittest discover -s tests -p 'test_*.py' -v` → `Ran 53 tests`, `OK` (`0` skipped); stable-green `3/3` on `tests.test_assay_churn`, `tests.test_assay_db`, `tests.test_assay_bdd`.
  - `T007`: Docs, eval, Sphinx `-W`, `check_control_plane_decay.py`, and `wp-local run --sync .` executed in finish step.
