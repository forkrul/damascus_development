# Feature Specification: Verification vs. Rework Churn Telemetry in `assay`

**Feature Branch**: `feat/assay-verification-churn-telemetry`
**Created**: 2026-12-11
**Status**: Tempered (A++ — Round 3)
**Input**: `.prd/003_assay-verification-churn-telemetry.md`

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Schema Migration & Factual SPDD Trail Extraction (Priority: P1)

As a Damascus maintainer running `assay`, I want `costing.db` to migrate safely from v1 to v2 and `md_parser.py` + `harvester_gh.py` to extract factual verification and rework churn counts from `specs/NNN-<slug>/` trails, so historical and local feature churn is persisted accurately without breaking existing caches.

**Why this priority**: All downstream churn reporting and cross-repo GitHub harvesting depend on v2 schema columns and accurate Markdown trail parsing.

**Independent Test**: Migrate an existing v1 `costing.db` via `db.init_db()`, verify `0600`/`0700` permissions and row preservation, and parse both `examples/cart-discounts/specs/001-cart-discount-codes/` and `specs/002-hone-proof-test-integrity-audit/` plus GitHub GraphQL blob mocks.

**Acceptance Scenarios**:

1. **Given** an existing v1 `costing.db` containing `pull_requests`, `spec_artifacts`, and `harness_sessions` rows, **When** `db.init_db()` runs, **Then** `schema_version` updates to `"2"`, all existing rows remain intact, new columns exist with safe defaults (`stage = 'unknown'`), and `0600`/`0700` permissions are enforced.
2. **Given** a `specs/NNN-<slug>/` directory containing `spec.md`, `review.md`, `code-review.md`, `quench-log.md`, and `smithy-log.md`, **When** `md_parser.extract_trail_churn()` runs, **Then** it extracts exact counts for `temper_rounds` (clean vs. rework), `hone_rounds` (clean vs. rework), `quench_task_count`, `quench_retry_count` (back-to-red), `quench_waiver_count`, `freeze_exception_count`, `stall_count`, `bypass_count`, and deduplicated `micro_temper_count` (`SCR-\d+`).

---

### User Story 2 - Evidence-Only Session Stage Attribution in Log Harvesting (Priority: P1)

As a Damascus user syncing local Claude, Antigravity (AGY), OpenCode, and DGX Spark logs, I want `harvester_logs.py` to attribute sessions to SPDD stages (`planning`, `temper`, `quench`, `hone`) **only** when explicit empirical evidence exists, recording `"unknown"` otherwise and never storing prompt text.

**Why this priority**: Stage-level token attribution is only trustworthy if unlabelled sessions remain `"unknown"` rather than guessed, and zero prompt text leaks into `costing.db`.

**Independent Test**: Sync synthetic test harness fixtures containing explicit `/forge`, `/anvil`, `/temper`, `/quench`, `/hone`, `/smithy`, and `skills/<stage>/SKILL.md` invocations alongside unlabelled sessions (`SECRET_PROMPT_DO_NOT_STORE`) and verify `stage` values and zero prompt leakage in `costing.db`.

**Acceptance Scenarios**:

1. **Given** local session logs with explicit `/temper`, `/quench`, `/hone`, `/forge`, `/anvil`, `/smithy`, or `skills/<stage>/SKILL.md` reads, **When** `harvester_logs.sync_local_logs()` runs, **Then** sessions are attributed to `planning`, `temper`, `quench`, or `hone`, while sessions lacking explicit SPDD markers are recorded as `"unknown"` and zero prompt text appears in `costing.db`.

---

### User Story 3 - Offline `assay churn` CLI Command & Honest Degradation (Priority: P1)

As a Damascus maintainer inspecting verification vs. rework churn, I want an offline `assay churn` command (`--repo-dir`, optional `<spec_dir>`, `--db`, `--pricing`, `--format text|markdown|json`, `--if-configured`) that reports stage token breakdowns and SPDD trail churn indicators while degrading honestly when stage-tagged sessions are absent.

**Why this priority**: Surfacing rework round share, retries, stalls, and stage token shares offline turns raw trail logs into actionable engineering telemetry.

**Independent Test**: Run `assay_cli.py churn` offline (with `socket.socket` denied) against missing DB, untagged-only DB, stage-attributed DB, and `specs/NNN-<slug>/` trails in `text`, `markdown`, and `json` formats plus `--if-configured`.

**Acceptance Scenarios**:

1. **Given** a `costing.db` with zero stage-attributed sessions (missing DB or all `"unknown"`), **When** `assay churn` runs offline, **Then** `status` is `"uncalibrated"` and stage breakdown cells degrade honestly to `N/A` (`null` in JSON) while still computing factual trail churn counts from `specs/NNN-<slug>/`.
2. **Given** an unconfigured user (`costing.db` and `pricing.json` both absent), **When** `assay churn --if-configured` runs, **Then** it exits `0` with zero stdout and zero stderr.

---

### User Story 4 - Documentation & Full CI Verification (Priority: P2)

As a Damascus user, I want `skills/assay/SKILL.md`, `README.md`, `docs/reference.md`, and `CHANGELOG.md` to document `assay churn` and stage attribution accurately, with zero Sphinx warnings and green `wp-local` CI.

**Why this priority**: Keeps contracts, user docs, Sphinx site, and control-plane freshness synchronized across the repository.

**Independent Test**: Build Sphinx with `-W --keep-going -n`, run `check_control_plane_decay.py`, `./install.sh eval`, and `wp-local run --sync .`.

**Acceptance Scenarios**:

1. **Given** updated docs and `skills/assay/SKILL.md` (`<= 260` lines), **When** `sphinx-build -W --keep-going -n -b html docs ...` and `wp-local run --sync .` run, **Then** Sphinx emits 0 warnings and `wp-local status .` reports `wp-local: gate ALLOW`.

---

## Functional Requirements

- **FR-001 [DELTA]:** Bump `SCHEMA_VERSION` in `skills/assay/scripts/db.py` to `"2"` with an idempotent `CREATE TABLE IF NOT EXISTS` + `PRAGMA table_info` + `ALTER TABLE ADD COLUMN` migration preserving existing v1 `costing.db` rows, adding `hone_rounds`, `code_review_rating`, `stall_count`, `micro_temper_count`, `bypass_count`, `quench_task_count`, `quench_retry_count`, `quench_waiver_count`, and `freeze_exception_count` to `spec_artifacts`, and `stage TEXT NOT NULL DEFAULT 'unknown'` to `harness_sessions`, retaining `0600`/`0700` permissions.
- **FR-002 [DELTA]:** Extend `skills/assay/scripts/md_parser.py` to parse `review.md` (clean vs. rework rounds), `code-review.md` (`hone_rounds`, clean vs. rework rounds, `code_review_rating`), `quench-log.md` (`quench_task_count`, `quench_retry_count` for back-to-red retries, `quench_waiver_count`, `freeze_exception_count`), `smithy-log.md` (`stall_count` for `STALL:`, `bypass_count` for `BYPASS:`, `SCR-\d+` IDs), and `spec.md` (`SCR-\d+` IDs deduplicated with `smithy-log.md` into `micro_temper_count`), exposed via `extract_trail_churn(spec_dir)`.
- **FR-003 [DELTA]:** Extend `skills/assay/scripts/harvester_logs.py` to classify each local session (`claude`, `agy`, `opencode`, `dgx`) into `stage` (`planning`, `temper`, `quench`, `hone`, or `unknown`) **only** when explicit empirical evidence exists in session prompts, structured `stage` fields, slash commands (`/forge`, `/anvil`, `/temper`, `/quench`, `/hone`, `/smithy`, and canonical aliases), or `skills/<stage>/SKILL.md` / `agents/<critic>.md` reads; otherwise record `"unknown"` without guessing or persisting prompt text.
- **FR-004 [DELTA]:** Extend `skills/assay/scripts/harvester_gh.py` (`_extract_spdd_for_pr` and `spec_artifacts` upsert) to fetch `code-review.md` and `smithy-log.md` alongside `spec.md`/`plan.md`/`tasks.md`/`review.md`/`quench-log.md` and persist all `FR-002` churn metrics.
- **FR-005 [DELTA]:** Add `compute_churn_telemetry()` in `skills/assay/scripts/estimator.py` and an offline `churn` subcommand in `skills/assay/scripts/assay_cli.py` supporting `[target]` (`<spec_dir>` or repo dir), `--repo-dir`, `--db`, `--pricing`, `--format text|markdown|json`, and `--if-configured`. Report empirical stage token breakdown (`planning`, `temper`, `quench`, `hone`, `unknown` — degrading to `status = "uncalibrated"` and `N/A`/`null` when stage-tagged sessions are absent or when reading an un-migrated v1 `costing.db` read-only) and trail-derived verification/rework indicators (first-pass vs. rework rounds in `temper` and `hone`, `quench` back-to-red retries, `STALL:` count, `BYPASS:` count, `SCR-NNN` micro-tempers, `rework_round_share`).
- **FR-006 [DELTA]:** Add unit tests (`tests/test_assay_churn.py`), update `tests/test_assay_db.py` (v2 schema + v1->v2 migration), add BDD scenario in `tests/features/costing-estimate.feature` + `tests/test_assay_bdd.py`, and update `skills/assay/SKILL.md`, `README.md`, `docs/reference.md`, and `CHANGELOG.md` (`## [Unreleased]`).
- **FR-007 [INVARIANT]:** Preserve all existing `assay` CLI contracts (`sync`, `status`, `pricing`, `estimate`), Python 3.9+ stdlib-only constraint, SI units (`s`, `kB`, `h`), `--if-configured` silence when unconfigured, zero network access in offline commands, and `vendor/` immutability.

## Safeguard Invariants

- **INV-001:** Zero prompt text, user messages, or raw file paths from harness logs may ever be stored in `costing.db` (`harness_sessions` stores `stage` enum only).
- **INV-002:** Sessions without explicit SPDD stage evidence MUST be recorded as `"unknown"`, and uncalibrated stage breakdowns MUST emit `status = "uncalibrated"` with `N/A` / `null` shares — never fabricated or interpolated splits.
- **INV-003:** `db.init_db()` on a pre-existing v1 `costing.db` MUST preserve all existing rows, retain `0600` file / `0700` dir permissions, and leave `journal_mode=DELETE`.
- **INV-004:** `assay churn` MUST execute strictly offline (zero socket calls) in `< 2.0 s` on `1 000` PRs / `5 000` sessions, and exit `0` with empty stdout/stderr under `--if-configured` when unconfigured.

## Success Criteria

- **SC-001:** `python3 -m unittest discover -s tests -p 'test_*.py' -v` passes with 0 failures and 0 skips, including `tests/test_assay_churn.py`, `tests/test_assay_db.py`, and `tests/test_assay_bdd.py` (Falsifier: removing `ALTER TABLE` migration or changing `"unknown"` fallback to a guessed stage fails unit & BDD assertions).
- **SC-002:** `assay churn` completes offline in `< 2.0 s` on a `1 000`-PR / `5 000`-session DB with `socket.socket` blocked (Falsifier: introducing a network call or N+1 SQL loop fails `test_assay_churn.py`).
- **SC-003:** `skills/assay/SKILL.md` stays `<= 260` lines and `sphinx-build -W --keep-going -n -b html docs docs/_build/html` exits `0` with zero warnings (Falsifier: adding a broken link or exceeding 260 lines fails Sphinx or protocol checks).
- **SC-004:** `wp-local run --sync .` and `wp-local status .` report `wp-local: gate ALLOW` on `HEAD` with `check_control_plane_decay.py` reporting 0 broken refs (Falsifier: lint, security, eval, or test regression blocks `wp-local`).

## Assumptions

- None (all requirements confirmed from `.prd/003_assay-verification-churn-telemetry.md`).
