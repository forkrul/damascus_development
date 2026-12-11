# PRD 003: Verification vs. Rework Churn Telemetry in `assay`

**Status:** Confirmed (ready for anvil)
**Sequence:** 003
**Author:** Damascus Maintainers
**Created:** 2026-12-11

> **Raw Idea:**
> Wave 2: Smithy Upgrade #2 — Verification vs. Rework Churn Telemetry in `assay`:
> Extend `assay` (Python 3.9+ stdlib only, zero synthetic/fabricated numbers) with empirical verification vs. rework churn telemetry:
> 1. `skills/assay/scripts/db.py`: clean schema migration (`SCHEMA_VERSION` bump with `ALTER TABLE` / `CREATE TABLE IF NOT EXISTS` safe on existing `costing.db`, retaining `0600`/`0700` permissions) to store empirical SPDD trail metrics (`temper_rounds`, `hone_rounds`, `stall_count`, `micro_temper_count`, `bypass_count`, `quench_task_count`, `quench_retry_count`, `quench_waiver_count`, `freeze_exception_count`) and optional per-session stage attribution (`stage`: `planning`, `temper`, `quench`, `hone`, `unknown`).
> 2. `skills/assay/scripts/md_parser.py`: extend Markdown parser to extract factual counts from `specs/NNN-<slug>/` (`review.md` rounds, `code-review.md` rounds, `quench-log.md` tasks/back-to-red retries/waivers/freeze-exceptions, `smithy-log.md` `STALL:`/`BYPASS:`/`SCR-NNN` lines).
> 3. `skills/assay/scripts/harvester_logs.py` & `skills/assay/scripts/harvester_gh.py`: attribute local harness sessions to SPDD stages ONLY when explicit empirical evidence exists in session prompts/tool invocations (e.g., `/forge`, `/anvil`, `/temper`, `/quench`, `/hone`, `/smithy`, or `skills/<stage>/SKILL.md` reads); otherwise record `"unknown"` — NEVER guess or fabricate splits; fetch `code-review.md` and `smithy-log.md` in GitHub PR harvesting.
> 4. `skills/assay/scripts/estimator.py` & `skills/assay/scripts/assay_cli.py`: add an offline `assay churn` subcommand (`--repo-dir` / `<spec_dir>` / `--db` / `--format text|markdown|json` / `--if-configured`) computing empirical stage token breakdown (`planning`, `temper`, `quench`, `hone`, `unknown`) and trail-derived verification & rework churn indicators, degrading honestly to `N/A` / `uncalibrated` when stage-tagged sessions are absent and remaining silent on `--if-configured` when unconfigured.
> 5. Add unit + BDD tests (`tests/test_assay_churn.py`, `tests/features/costing-estimate.feature`, `tests/test_assay_bdd.py`), update `skills/assay/SKILL.md`, `README.md`, `docs/reference.md`, and `CHANGELOG.md` (`## [Unreleased]`), and verify Sphinx zero-warning build.

---

## Requirements

### Scope In (User Outcomes & Concrete Examples)
- **Outcome 1 (Safe `costing.db` Schema Migration to `SCHEMA_VERSION = "2"`):** `skills/assay/scripts/db.py` migrates both newly initialized and existing v1 `costing.db` databases idempotently without losing existing rows, adding `hone_rounds`, `code_review_rating`, `stall_count`, `micro_temper_count`, `bypass_count`, `quench_task_count`, `quench_retry_count`, `quench_waiver_count`, and `freeze_exception_count` to `spec_artifacts`, and `stage` (`TEXT NOT NULL DEFAULT 'unknown'`) to `harness_sessions`, while enforcing `0700` on the cache directory and `0600` on `costing.db`.
- **Outcome 2 (Factual SPDD Trail Extraction in `md_parser.py` & `harvester_gh.py`):** `md_parser.py` parses `review.md`, `code-review.md`, `quench-log.md`, `smithy-log.md`, and `spec.md` (`SCR-NNN` records) in `specs/NNN-<slug>/` to compute factual round counts (first-pass/clean vs. rework rounds), `quench` tasks, back-to-red retries, waivers, freeze exceptions, `STALL:` events, `BYPASS:` events, and `SCR-NNN` micro-tempers. `harvester_gh.py` fetches `code-review.md` and `smithy-log.md` alongside existing SPDD blobs and persists these metrics into `spec_artifacts`.
- **Outcome 3 (Evidence-Only Stage Attribution in `harvester_logs.py`):** Local harness log parsers (`claude`, `agy`, `opencode`, `dgx`) attribute a session's `stage` (`planning`, `temper`, `quench`, `hone`) **only** when explicit empirical evidence exists in session prompts, skill/agent file reads (`skills/<stage>/SKILL.md`, `agents/<critic>.md`), or slash commands (`/forge`, `/anvil`, `/temper`, `/quench`, `/hone`, `/smithy`, and canonical aliases); otherwise record `"unknown"`. Zero prompt text or raw file paths are ever persisted into `costing.db`.
- **Outcome 4 (Offline `assay churn` Subcommand):** `assay churn` runs 100% offline (`--repo-dir`, optional `<spec_dir>`, `--db`, `--pricing`, `--format text|markdown|json`, `--if-configured`) and outputs:
  1. Empirical stage token breakdown (`planning`, `temper`, `quench`, `hone`, `unknown`) from `costing.db`, degrading honestly to `status = "uncalibrated"` and `N/A` (`null` in JSON) for stage shares/tokens when no stage-tagged sessions exist.
  2. Trail-derived verification & rework churn indicators from `specs/NNN-<slug>/` (first-pass vs. rework rounds in `temper` and `hone`, `quench` tasks/back-to-red retries/waivers/freeze-exceptions, `STALL:` count, `BYPASS:` count, `SCR-NNN` micro-tempers, and `rework_round_share`).
  3. Silent exit `0` (zero stdout, zero stderr) under `--if-configured` when neither `costing.db` nor `pricing.json` exists.
- **Outcome 5 (Tests & Documentation):** Comprehensive unit tests (`tests/test_assay_churn.py`), updated `tests/test_assay_db.py`, BDD scenarios (`tests/features/costing-estimate.feature` + `tests/test_assay_bdd.py`), updated `skills/assay/SKILL.md` (`<= 260` lines), `README.md`, `docs/reference.md`, `CHANGELOG.md` (`## [Unreleased]`), and zero-warning Sphinx HTML build.

### Non-Goals (Scope Out)
- Do not fabricate, interpolate, or apply heuristic fallback percentages (such as `25%/75%`) to attribute `"unknown"` sessions into SPDD stages.
- Do not persist prompt text, conversation excerpts, or tool arguments into `costing.db`.
- Do not alter `vendor/` submodules or break existing `assay sync`, `status`, `pricing`, or `estimate` CLI contracts.
- Do not add external dependencies beyond Python 3.9+ standard library.

### Non-Functional
- **NFR-1 (Offline & `< 2.0 s` latency):** `assay churn` executes strictly offline with zero network calls and completes well within `2.0 s` on `1 000` PRs / `5 000` sessions.
- **NFR-2 (Privacy & Permissions):** Cache directory remains `0700` and `costing.db` remains `0600`; zero prompt text leaks into `costing.db`.
- **NFR-3 (Prompt budgets & CI):** `skills/assay/SKILL.md` stays `<= 260` lines; all unit tests, BDD tests, `eval`, `check_control_plane_decay.py`, Sphinx `-W --keep-going -n`, and `wp-local run --sync .` pass.
- **NFR-4 (SI units & empirical honesty):** Use SI units (`s`, `kB`) exclusively; missing/untagged telemetry degrades to `N/A` / `null` / `uncalibrated`.

---

## Entities

| Name | Description | Key fields |
|------|-------------|------------|
| `StageAttribution` | Empirical SPDD stage tag derived solely from explicit harness session signals | `stage` (`planning` \| `temper` \| `quench` \| `hone` \| `unknown`) |
| `TrailChurnMetrics` | Factual verification and rework counts extracted from one `specs/NNN-<slug>/` directory | `temper_rounds`, `temper_clean_rounds`, `temper_rework_rounds`, `hone_rounds`, `hone_clean_rounds`, `hone_rework_rounds`, `quench_task_count`, `quench_retry_count`, `quench_waiver_count`, `freeze_exception_count`, `stall_count`, `bypass_count`, `micro_temper_count`, `rework_round_share` |
| `StageTokenSummary` | Aggregated `costing.db` token & duration metrics per stage bucket | `status` (`calibrated` \| `uncalibrated`), `total_sessions`, `attributed_sessions`, `stages` (`planning`, `temper`, `quench`, `hone`, `unknown`) |
| `ChurnReport` | Combined offline `assay churn` output payload | `status`, `stage_tokens`, `trail`, `db_spec_summary`, `warnings` |

---

## Approach

Bump `SCHEMA_VERSION` in `skills/assay/scripts/db.py` from `"1"` to `"2"` with an idempotent `PRAGMA table_info` + `ALTER TABLE ADD COLUMN` migration for existing v1 `costing.db` files. Extend `md_parser.py` with deterministic parsers for `review.md` (clean vs. rework rounds), `code-review.md` (rounds, clean vs. rework rounds, rating), `quench-log.md` (tasks, back-to-red retries, waivers, freeze exceptions), `smithy-log.md` (`STALL:`, `BYPASS:`, `SCR-\d+`), and `spec.md` (`SCR-\d+`), plus a directory-level `extract_trail_churn(spec_dir)` helper. Update `harvester_logs.py` to detect explicit SPDD stage markers in-memory across Claude, AGY, OpenCode, and DGX logs without retaining prompt text, and update `harvester_gh.py` to fetch `code-review.md` and `smithy-log.md` blobs. Add `compute_churn_telemetry()` to `estimator.py` and the `churn` subcommand (`text`, `markdown`, `json`, `--if-configured`) to `assay_cli.py`, backed by unit, migration, and BDD tests plus synced documentation.

---

## Structure

```text
skills/assay/scripts/db.py               # SCHEMA_VERSION="2", idempotent ALTER TABLE migration, stage + churn columns
skills/assay/scripts/md_parser.py        # Factual trail parsers (review, code-review, quench-log, smithy-log, SCR-NNN)
skills/assay/scripts/harvester_logs.py   # Evidence-only SPDD stage attribution across claude/agy/opencode/dgx
skills/assay/scripts/harvester_gh.py     # Fetch code-review.md & smithy-log.md and persist churn columns
skills/assay/scripts/estimator.py        # Offline compute_churn_telemetry() aggregating costing.db + specs/ trail
skills/assay/scripts/assay_cli.py        # Offline `assay churn` subcommand (--repo-dir, target, --db, --format, --if-configured)
tests/test_assay_db.py                   # Updated v2 schema + v1->v2 migration assertions
tests/test_assay_churn.py                # Unit tests for md_parser churn, stage attribution, GH harvest, CLI churn
tests/features/costing-estimate.feature  # New BDD scenario for verification vs. rework churn telemetry
tests/test_assay_bdd.py                  # Bound BDD scenario implementation
skills/assay/SKILL.md                    # Document `assay churn` CLI command and empirical degradation rules
README.md                                # Mention `assay churn` in Assay section
docs/reference.md                        # Document `assay churn` flags and output semantics
CHANGELOG.md                             # Entry under ## [Unreleased]
```

---

## Operations

| Operation | Input | Output | Notes |
|-----------|-------|--------|-------|
| `db.init_db` | `costing.db` (new or v1) | Migrated v2 SQLite connection (`0600`) | Preserves existing rows; updates `schema_version` to `"2"` |
| `md_parser.extract_trail_churn` | `specs/NNN-<slug>/` | `TrailChurnMetrics` dict | Missing trail files yield `None` for file-specific counts |
| `harvester_logs.sync_local_logs` | Claude/AGY/OpenCode/DGX logs | Upserted `harness_sessions` with `stage` | `"unknown"` unless explicit SPDD command/skill read observed |
| `harvester_gh.sync_github_history` | GitHub GraphQL PRs + blobs | Upserted `spec_artifacts` with churn cols | Fetches `code-review.md` and `smithy-log.md` alongside existing blobs |
| `estimator.compute_churn_telemetry` | `costing.db` + `specs/` or `<spec_dir>` | `ChurnReport` dict | Zero network sockets; honest `uncalibrated` / `N/A` degradation |
| `assay_cli.py churn` | CLI args (`text`\|`markdown`\|`json`) | Formatted report on stdout (exit `0`) | Silent exit `0` under `--if-configured` when unconfigured |

---

## Norms

- Python 3.9+ standard library only (`sqlite3`, `json`, `re`, `pathlib`, `argparse`, `unittest`).
- SI units exclusively (`s`, `kB`, `h`); zero synthetic/simulated/mocked empirical data.
- `Model: Gemini 4 Hydrogen (High)` trailer on every commit; `CHANGELOG.md` updated under `## [Unreleased]`.
- `skills/assay/SKILL.md <= 260` lines; zero Sphinx `-W --keep-going -n` warnings; `wp-local: gate ALLOW`.

---

## Safeguards

- **Must-not:**
  - Never store prompt text, tool arguments, or raw user messages in `costing.db`.
  - Never fabricate or infer stage splits for `"unknown"` sessions without explicit SPDD markers.
  - Never emit stdout/stderr or touch files under `assay churn --if-configured` when unconfigured.
  - Never break existing `assay` v1 databases or existing `test_assay_*.py` / `test_assay_bdd.py` contracts.
- **Failure modes considered:**
  - *Existing v1 `costing.db` upgrade:* `CREATE TABLE IF NOT EXISTS` does not add columns; `PRAGMA table_info` + `ALTER TABLE ADD COLUMN` ensures safe upgrade.
  - *Double-counting `SCR-NNN` or `WAIVED` across summary lines:* Deduplicate `SCR-\d+` IDs across `spec.md` + `smithy-log.md` and ignore `## Completion` summary lines when task-level `WAIVED` / `Freeze exception` entries exist.
  - *Spurious stage attribution from ordinary English words (e.g. "plan", "forge"):* Match only explicit slash commands (`/(forge|anvil|temper|quench|hone|smithy|...)`) or explicit skill/agent paths (`skills/<stage>/SKILL.md`, `agents/<critic>.md`) or structured `stage` keys.

---

## Open Questions

- None.

## Assumptions (mark each as confirmed before anvil)

- `[CONFIRMED]` Sequential SPDD ID for Wave 2 is `003` (`.prd/003_assay-verification-churn-telemetry.md` and `specs/003-assay-verification-churn-telemetry/`).
- `[CONFIRMED]` `SCHEMA_VERSION` advances from `"1"` to `"2"` with automatic in-place `ALTER TABLE` migration in `db.init_db`.
