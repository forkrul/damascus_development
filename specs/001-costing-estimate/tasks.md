# Tasks: Historical PRD Costing & Timeline Estimation (`assay`)

**Input**: Design documents from `/specs/001-costing-estimate/`

**Prerequisites**: [plan.md](plan.md) (required), [spec.md](spec.md) (required for user stories)

**Tests**: BDD-first Gherkin scenarios stubbed in Phase 1 (`T001b`, Red → Amber `FAIL`) and completed in Phase 6 (`T015`, Green), plus red-amber-green Python stdlib `unittest` suites (`Amber` uses sentinel returns yielding `AssertionError` `FAIL`, zero `errors=`/`skipped=`) and `tests/smoke.sh` bash installer verification.

**Organization**: Tasks are grouped by implementation phase and user story (`[FOUND]`, `[US1]`..`[US5]`, `[POLISH]`). Every task specifies exact file paths, `Satisfies:`, and an executable `Gate:`.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Parallel-safe (different files, no unresolved dependencies)
- **[Story]**: `[FOUND]`, `[US1]`..`[US5]`, `[POLISH]`

---

## Phase 1: Setup & Shared Foundation

**Purpose**: Establish BDD scenarios + Amber step stubs, baseline `default_pricing.json`, package markers (`tests/__init__.py`), shared Markdown parser (`md_parser.py`), and `0600` SQLite persistence layer (`costing.db`).

- [x] T001 [FOUND] Create Gherkin BDD scenarios covering `assay sync`, `assay sync --logs-only`, `assay status`, `assay estimate`, 3-lens `assay pricing`, `temper` A++ hook, `smithy` summary, and `install.sh` in `tests/features/costing-estimate.feature`
  - Satisfies: FR-001, FR-006, FR-009, FR-012, FR-014, FR-015, FR-016, FR-017, FR-018, FR-019, FR-020
  - Gate: `python3 -c "p=open('tests/features/costing-estimate.feature').read(); assert 'Feature:' in p and p.count('Scenario:') >= 5"` exits `0`
- [x] T001b [FOUND] Implement stdlib Gherkin parser and sentinel step stubs in `tests/test_assay_bdd.py` (depends on T001) mapping every scenario in `tests/features/costing-estimate.feature` before implementation begins
  - Satisfies: FR-001, FR-006, FR-009, FR-012, FR-014, FR-015, FR-016, FR-017, FR-018, FR-019, FR-020, NFR-001
  - Gate: `python3 -m unittest tests.test_assay_bdd 2>&1 | tee /tmp/t001b.out | grep -qE 'FAILED \(failures=[1-9][0-9]*\)$' && ! grep -qE 'errors=|skipped=' /tmp/t001b.out` exits `0`
- [x] T002 [P] [FOUND] Create `skills/assay/scripts/__init__.py`, `tests/__init__.py`, `tests/_assay_path.py` (prepends `skills/assay/scripts` to `sys.path` with dual `import _assay_path` / `from tests import _assay_path` support), and `skills/assay/scripts/default_pricing.json` with `schema_version`, `default_org` (`null`), `display_currency`, `fx_rate_from_usd`, `stale_cache_days`, `stage_split`, `default_models`, `models` (`gemini-2.5-pro`, `claude-sonnet-4-5`, `claude-opus-4-5`), `subscription_windows` (`[]`), `hardware_profiles` (`local-hardware` zero-tariff default including `thinking_token_multiplier`), and `log_sources`
  - Satisfies: FR-013, FR-014, FR-015, FR-016, FR-018, NFR-001, NFR-005
  - Gate: `python3 -c "import json, pathlib; assert pathlib.Path('skills/assay/scripts/__init__.py').is_file() and pathlib.Path('tests/__init__.py').is_file() and pathlib.Path('tests/_assay_path.py').is_file(); d=json.load(open('skills/assay/scripts/default_pricing.json')); req={'schema_version','display_currency','fx_rate_from_usd','stale_cache_days','stage_split','default_models','models','subscription_windows','hardware_profiles','log_sources'}; assert req.issubset(d) and 'thinking_token_multiplier' in d['hardware_profiles'][0]"` exits `0`
- [x] T003 [P] [FOUND] Write failing `unittest` cases in `tests/test_assay_db.py` (depends on T002) + sentinel-returning stub in `skills/assay/scripts/db.py` covering XDG path resolution, SQLite table/index creation (`sync_meta`, `repositories`, `pull_requests`, `spec_artifacts`, `harness_sessions`), `PRAGMA journal_mode=DELETE` (no `-wal`/`-shm` sidecars), idempotent schema migration, `0700` dir / `0600` file permissions, `0644` permission warning detection, `sync_meta` persistence, and DB status metrics (`db_size_kb`, `repo_count`, `n_timeline`, `n_tokens`, `n_tokens_by_harness`)
  - Satisfies: FR-001, FR-012, NFR-004
  - Gate: `python3 -m unittest tests.test_assay_db 2>&1 | tee /tmp/t003.out | grep -qE 'FAILED \(failures=[1-9][0-9]*\)$' && ! grep -qE 'errors=|skipped=' /tmp/t003.out` exits `0`
- [x] T004 [FOUND] Implement `skills/assay/scripts/db.py` (depends on T003) with schema initialization, migrations, `PRAGMA journal_mode=DELETE`, `0700`/`0600` enforcement, `sync_meta` helpers, and offline DB status metric queries
  - Satisfies: FR-001, FR-012, NFR-001, NFR-004
  - Gate: `python3 -m unittest tests.test_assay_db -v 2>&1 | tee /tmp/t004.out | grep -qE '^Ran [1-9][0-9]* tests' && grep -qx 'OK' /tmp/t004.out && ! grep -q 'skipped=' /tmp/t004.out` exits `0`
- [x] T004b [P] [FOUND] Write failing `unittest` cases in `tests/test_assay_md_parser.py` (depends on T002) + sentinel-returning stub in `skills/assay/scripts/md_parser.py` covering `.prd/` (`source_type="prd"`, `NULL` triplet fields) vs. spec-triplet (`source_type="triplet"`, `has_triplet=1`), `FR-`/`NFR-` ID deduplication, Markdown header/separator exclusion on `## Entities`/`## Operations`, `T\d+[A-Za-z]*` task/parallel/UX counting, `0.0` `parallel_task_ratio` on zero tasks, `file_touch_count`, `spec_words`, `review.md` rounds/rating, normalized `spec_slug`, and invalid/empty target exit `1`
  - Satisfies: FR-003, FR-009
  - Gate: `python3 -m unittest tests.test_assay_md_parser 2>&1 | tee /tmp/t004b.out | grep -qE 'FAILED \(failures=[1-9][0-9]*\)$' && ! grep -qE 'errors=|skipped=' /tmp/t004b.out` exits `0`
- [x] T004c [FOUND] Implement shared deterministic Markdown parser `skills/assay/scripts/md_parser.py` (depends on T004b) used by both `harvester_gh.py` and `estimator.py`
  - Satisfies: FR-003, FR-009, NFR-001, NFR-006
  - Gate: `python3 -m unittest tests.test_assay_md_parser -v 2>&1 | tee /tmp/t004c.out | grep -qE '^Ran [1-9][0-9]* tests' && grep -qx 'OK' /tmp/t004c.out && ! grep -q 'skipped=' /tmp/t004c.out` exits `0`

**Checkpoint**: Foundation, shared Markdown parser, and BDD step stubs ready — `costing.db` schema and `0600` guarantees verified.

---

## Phase 2: User Story 1 — Incremental 18-Month GitHub History Harvest (`US1`)

**Goal**: Harvest ~18 months (`548 d`) of user-specified GitHub org repos (`--org` / `default_org`), PR timelines, churn, SPDD artifacts, `Model:` trailers, and CI counts incrementally via batched `gh api graphql`.

**Independent Test**: Run `tests/test_assay_harvester_gh.py` with mocked `gh` CLI subprocess outputs covering auth errors, `updatedAt`-safe GraphQL pagination, `effective_since`, `--full`, `active_span_h` fallback, CI counts, `review.md` parsing, idempotent watermarks, wider-lookback backfill, permission `403` skip, and quota `403`/`429` exit `3`.

- [x] T005 [P] [US1] Write failing `unittest` cases in `tests/test_assay_harvester_gh.py` (depends on T004, T004c) + sentinel-returning stub in `skills/assay/scripts/harvester_gh.py` covering `gh auth status` failure (exit `2`), initial `548 d` GraphQL org harvest (`body`, `pageInfo`, `rateLimit`), `--months` / `--since` / `--repo` / `--full` filters (`--months`+`--since` conflict or missing org exit `1`), non-monotonic `updatedAt` vs. `mergedAt` GraphQL pagination, `effective_since` & monotonic `watermark_merged_at`, null-safe `author`/`mergeCommit`/`statusCheckRollup`, `active_span_h` single-commit fallback, `ci_runs`, conditional sibling `SpecArtifactSnapshot` blob parsing, `Model:` trailers, wider-lookback (`--months 3` → `18`) backfill, per-repo permission `403` skip, and quota `403`/`429` exit `3` (verifying completed repos committed and reset time formatted in `s`/`min`)
  - Satisfies: FR-002, FR-003, FR-004, FR-005, NFR-003
  - Gate: `python3 -m unittest tests.test_assay_harvester_gh 2>&1 | tee /tmp/t005.out | grep -qE 'FAILED \(failures=[1-9][0-9]*\)$' && ! grep -qE 'errors=|skipped=' /tmp/t005.out` exits `0`
- [x] T006 [US1] Implement `skills/assay/scripts/harvester_gh.py` (depends on T004c, T005) with `gh auth status` preflight, batched `gh api graphql` (`updatedAt < effective_since` stop rule + `mergedAt` node filter), `effective_since` / `--full` backfill logic, `wall_clock_h` & `active_span_h` fallback, conditional sibling SPDD blob fetching via `md_parser.py`, `Model:` trailer & `ci_runs` extraction, monotonic per-repo commits (`synced_since`, `watermark_merged_at`, `watermark_sha`), permission `403` skip vs. quota `403`/`429` exit `3` reporting reset in `s`/`min`
  - Satisfies: FR-002, FR-003, FR-004, FR-005, NFR-001, NFR-005
  - Gate: `python3 -m unittest tests.test_assay_harvester_gh -v 2>&1 | tee /tmp/t006.out | grep -qE '^Ran [1-9][0-9]* tests' && grep -qx 'OK' /tmp/t006.out && ! grep -q 'skipped=' /tmp/t006.out` exits `0`

**Checkpoint**: `US1` independently complete and tested.

---

## Phase 3: User Story 2 — Hybrid Local Harness Token-Log Harvest (`US2`)

**Goal**: Ingest real token telemetry from Claude Code JSONL, Antigravity `transcript.jsonl`, OpenCode read-only `opencode.db`, and DGX Spark JSONL logs with SHA-256 session+model hashing, `ON CONFLICT DO UPDATE`, and deterministic PR join tiers.

**Independent Test**: Run `tests/test_assay_harvester_logs.py` against temporary multi-harness fixtures verifying chunk deduplication, `agy` `brain/<conv-id>` extraction, `opencode.db` `OperationalError` skip, `dgx` `prompt_tokens` normalization, `duration_s` timestamp fallback, non-usage JSONL ignoring, `--log-dir` expansion, zero prompt storage, `cwd`→repo matching, and `join_confidence`.

- [x] T007 [P] [US2] Write failing `unittest` cases in `tests/test_assay_harvester_logs.py` (depends on T004) + sentinel-returning stub in `skills/assay/scripts/harvester_logs.py` covering Claude Code JSONL (`requestId` chunk dedup, `cache_read` + `cache_creation` normalization, `duration_s` timestamp-delta fallback, ignoring valid non-usage JSONL lines), AGY `transcript.jsonl` (`brain/<conv-id>/...` path extraction + flat fallback + optional metadata), OpenCode read-only `opencode.db` (`immutable=1`, ms→`s` duration, `OperationalError` tolerance), DGX Spark `$ASSAY_DGX_LOG_PATH` JSONL (`input_tokens = prompt_tokens`, clamped `cached_tokens`, `sha256` fallback ID), `ON CONFLICT(session_hash) DO UPDATE` on growing sessions, `--log-dir` directory/file/glob expansion & absent path skip, malformed JSONL counting, case-insensitive `provider` mapping (`anthropic/`/`google/`/`qwen`), zero prompt persistence, `cwd` → `repo_full_name` resolution, and `exact_branch` (window-validated) / `repo_window` / `repo_only` / `unmatched` joins without prorated PR splits
  - Satisfies: FR-006, FR-007, FR-008, NFR-003, NFR-004
  - Gate: `python3 -m unittest tests.test_assay_harvester_logs 2>&1 | tee /tmp/t007.out | grep -qE 'FAILED \(failures=[1-9][0-9]*\)$' && ! grep -qE 'errors=|skipped=' /tmp/t007.out` exits `0`
- [x] T008 [US2] Implement `skills/assay/scripts/harvester_logs.py` (depends on T007) parsing Claude, AGY, OpenCode, and DGX Spark logs, normalizing `input_tokens`, hashing session+model IDs (`SHA-256[:16]`), upserting via `ON CONFLICT DO UPDATE`, mapping `provider` case-insensitively, resolving `cwd` → `repo_full_name`, and assigning `join_confidence`
  - Satisfies: FR-006, FR-007, FR-008, NFR-001, NFR-003, NFR-004
  - Gate: `python3 -m unittest tests.test_assay_harvester_logs -v 2>&1 | tee /tmp/t008.out | grep -qE '^Ran [1-9][0-9]* tests' && grep -qx 'OK' /tmp/t008.out && ! grep -q 'skipped=' /tmp/t008.out` exits `0`

**Checkpoint**: `US1` + `US2` data ingestion pipeline complete and verified.

---

## Phase 4: User Story 3 — Offline PRD & Tempered-Spec Estimation (`US3`)

**Goal**: Extract complexity vectors via `md_parser.py`, aggregate PR snapshots/sessions, run independent top-K k-NN matching over `n_timeline` and `n_tokens` cohorts, emit inclusive `P25`/`P50`/`P80` bands, and degrade honestly with `< 2.0 s` offline zero-socket latency.

**Independent Test**: Run `tests/test_assay_estimator.py` including `socket.socket` monkeypatch (`SC-002`) on a seeded `1,000`-PR / `5,000`-session DB, multi-artifact/multi-session aggregation, `files_changed` fallback, `n < K` / `n == 0` / `m == 0` / `std == 0` / `n_tokens == 0` / `n_tokens == 2` degradation, and deterministic tie-breaking.

- [x] T009 [P] [US3] Write failing `unittest` cases in `tests/test_assay_estimator.py` (depends on T004, T004c) + sentinel-returning stub in `skills/assay/scripts/estimator.py` covering multi-artifact & multi-session PR aggregation, zero-artifact `files_changed` fallback, `total_tokens` calculation, cohort-isolated RMS standardized `log1p` k-NN (`std == 0` / `< 2` non-null exclusion, deterministic `(distance, -m, -merged_at, repo, pr)` tie-breaking), `n < K` and `n == 0` clamping, `m == 0` `low_feature_overlap` fallback, inclusive quantiles, independent `n_timeline` vs. `n_tokens == 0` and `n_tokens == 2` `timeline-only` / `uncalibrated` degradation, missing DB, `--as-of` stale cache (`> 7 d`) warning, byte-identical determinism, and `< 2.0 s` zero-socket benchmark (`socket.socket` monkeypatched) on `1,000` PRs / `5,000` sessions
  - Satisfies: FR-009, FR-010, FR-011, NFR-002, NFR-003, NFR-006
  - Gate: `python3 -m unittest tests.test_assay_estimator 2>&1 | tee /tmp/t009.out | grep -qE 'FAILED \(failures=[1-9][0-9]*\)$' && ! grep -qE 'errors=|skipped=' /tmp/t009.out` exits `0`
- [x] T010 [US3] Implement `skills/assay/scripts/estimator.py` (depends on T004c, T009) using `md_parser.py` for target extraction, PR-level `spec_artifacts`/`harness_sessions` aggregation, cohort-isolated RMS standardized `log1p` k-NN scoring, independent cohort top-K + inclusive linear-interpolation `P25`/`P50`/`P80` bands, `--as-of` cache age check, and zero network calls
  - Satisfies: FR-009, FR-010, FR-011, NFR-001, NFR-002, NFR-003, NFR-005, NFR-006
  - Gate: `python3 -m unittest tests.test_assay_estimator -v 2>&1 | tee /tmp/t010.out | grep -qE '^Ran [1-9][0-9]* tests' && grep -qx 'OK' /tmp/t010.out && ! grep -q 'skipped=' /tmp/t010.out` exits `0`

**Checkpoint**: `US3` offline estimator independently verified.

---

## Phase 5: User Story 4 — 3-Lens Pricing Engine & CLI (`US4`)

**Goal**: Deliver `~/.config/damascus/pricing.json` (with read-only `default_pricing.json` fallback), Lens 1/2/3 calculators, 5-row mixed-tier matrix, active subscription lookup for `status`, and unified `assay_cli.py`.

**Independent Test**: Run `tests/test_assay_pricing.py` and `tests/test_assay_cli.py` verifying all pricing formulas, deduplicated `observed_tokens`, active subscriptions, JSON/Markdown schemas (`null` vs. `"N/A"`), `--as-of`/`--include-timestamp` determinism, `--write-report`, `--append-review`, and exit codes `0`/`1`/`2`/`3`.

- [x] T011 [P] [US4] Write failing `unittest` cases in `tests/test_assay_pricing.py` (depends on T002, T004) + sentinel-returning stub in `skills/assay/scripts/pricing.py` covering `pricing init` (`0700` dir / `0600` file), read-only `default_pricing.json` fallback when default `pricing.json` absent vs. exit `1` on explicit missing `--pricing PATH` or invalid JSON, `0644` `pricing.json` permission warning detection, Lens 1 API (`uncached_input`, cached, output, observed reasoning without double-multiplication + thinking projection), Lens 2 date-ranged overlapping multi-seat subscription windows (`provider` join including `repo_only`/`unmatched` sessions, `--as-of` clamping & `start_date > as_of` skipping, distinct `session_hash` `observed_tokens` deduplication across union of intervals, inclusive partial-month day proration, `end_date: null`, `effective_per_1m`, `sub_projected_cost`, `sub_burn_share_pct`, `N/A`/`null` on zero tokens or no active window, active sub summary for `status`), Lens 3 local hardware (`$0` API, prefill + single/concurrent `tok/s` gated on `(parallel_task_ratio or 0.0) > 0.0`, thinking-off primary vs. thinking-on `thinking_token_multiplier` sensitivity, `W`→`kWh`, capex), 5-row mixed-tier `stage_split` matrix (`calibrated`, `"timeline-only"`, and `"uncalibrated"` shapes, `P25`/`P50`/`P80` fields, non-local `null` cells), and `USD`→`EUR` FX conversion
  - Satisfies: FR-012, FR-013, FR-014, FR-015, FR-016, FR-017, NFR-003, NFR-004, NFR-005
  - Gate: `python3 -m unittest tests.test_assay_pricing 2>&1 | tee /tmp/t011.out | grep -qE 'FAILED \(failures=[1-9][0-9]*\)$' && ! grep -qE 'errors=|skipped=' /tmp/t011.out` exits `0`
- [x] T012 [US4] Implement `skills/assay/scripts/pricing.py` (depends on T011) with `0700`/`0600` config initialization/loading, read-only default fallback, permission check, Lens 1/2/3 calculators, active subscription window summary helper (`FR-012`), 5-strategy comparison matrix, `stage_split` disclosure, and FX conversion
  - Satisfies: FR-012, FR-013, FR-014, FR-015, FR-016, FR-017, NFR-001, NFR-003, NFR-004, NFR-005, NFR-006
  - Gate: `python3 -m unittest tests.test_assay_pricing -v 2>&1 | tee /tmp/t012.out | grep -qE '^Ran [1-9][0-9]* tests' && grep -qx 'OK' /tmp/t012.out && ! grep -q 'skipped=' /tmp/t012.out` exits `0`
- [x] T013 [P] [US4] Write failing CLI integration tests in `tests/test_assay_cli.py` (depends on T006, T008, T010, T012) + sentinel-returning stub in `skills/assay/scripts/assay_cli.py` covering `sync` (bare GH, `--logs`, `--logs-only` with zero `gh` calls, `--pricing`, `--log-dir harness=PATH` isolation & repeated append, invalid `--log-dir` exit `1`, `--months`+`--since` exit `1`), `status --format text|json` (missing DB, stale `> 7 d` DB, missing default `pricing.json` fallback, `0644` `pricing.json` & `costing.db` permission warnings, `n_timeline`, `n_tokens`, `n_tokens_by_harness`, `active_subscriptions`, and `< 2.0 s` zero-socket benchmark on `1,000` PRs / `5,000` sessions), `pricing init [--force] | show --format text|json` (invalid JSON exit `1`, `$XDG_CONFIG_HOME`), and `estimate <target>` (`--k`, `--gemini-model`, `--claude-model`, `--dgx-profile`, `--format markdown|json` nested schema validation with JSON `null` vs. Markdown `"N/A"`, `--as-of` byte-identical determinism, `--include-timestamp`, `< 2.0 s` zero-socket benchmark with `socket.socket` monkeypatched on `1,000` PRs / `5,000` sessions and active subscription windows exercising Lens 2, `--write-report` on spec dir & `<prd_dir>/<prd_stem>.cost-estimate.md`, `--output`, `--append-review` marker replacement idempotency & missing `review.md` skip, exit codes `0`/`1`/`2`/`3`)
  - Satisfies: FR-001, FR-004, FR-005, FR-006, FR-011, FR-012, FR-013, FR-014, FR-016, FR-017, NFR-002, NFR-006
  - Gate: `python3 -m unittest tests.test_assay_cli 2>&1 | tee /tmp/t013.out | grep -qE 'FAILED \(failures=[1-9][0-9]*\)$' && ! grep -qE 'errors=|skipped=' /tmp/t013.out` exits `0`
- [x] T014 [US4] Implement `skills/assay/scripts/assay_cli.py` (depends on T013) bootstrapping `sys.path[0]`, wiring `sync`, `status`, `pricing`, and `estimate` subcommands, exact JSON/Markdown formatters, `--write-report` / `--output` / `--append-review` writers, `--as-of` / `--include-timestamp`, and exit codes `0`/`1`/`2`/`3`
  - Satisfies: FR-001, FR-004, FR-005, FR-006, FR-011, FR-012, FR-013, FR-014, FR-016, FR-017, NFR-001, NFR-002, NFR-005, NFR-006
  - Gate: `python3 -m unittest tests.test_assay_cli -v 2>&1 | tee /tmp/t014.out | grep -qE '^Ran [1-9][0-9]* tests' && grep -qx 'OK' /tmp/t014.out && ! grep -q 'skipped=' /tmp/t014.out` exits `0`

**Checkpoint**: Full Python CLI (`sync`, `status`, `pricing`, `estimate`) verified offline and via mocked `gh`.

---

## Phase 6: User Story 5 — Damascus Skill, Hooks, Installer, CI & BDD Green (`US5`)

**Goal**: Package `assay` and `prd-cost-estimate` into Damascus, wire `temper`/`smithy` hooks, update `install.sh`, `tests/smoke.sh`, and `.github/workflows/ci.yml`, and turn the Phase 1 BDD suite Green.

**Independent Test**: Run `tests/smoke.sh`, CI lint checks, `temper`/`smithy` contract checks, and `tests/test_assay_bdd.py` Green across all scenarios in `tests/features/costing-estimate.feature`.

- [x] T016 [P] [US5] Author `skills/assay/SKILL.md` (valid YAML frontmatter `name: assay` and `description`) and create relative symlink `skills/prd-cost-estimate -> assay`
  - Satisfies: FR-018
  - Gate: `test "$(readlink skills/prd-cost-estimate)" = "assay" && awk '/^---$/{c++; next} c==1 && /^name: assay$/{n=1} c==1 && /^description:/{d=1} END{exit !(n && d)}' skills/assay/SKILL.md` exits `0`
- [x] T017 [US5] Update `skills/temper/SKILL.md` (portable multi-harness paths checking `.claude/skills/assay/scripts/assay_cli.py`, `.agents/skills/assay/scripts/assay_cli.py`, `.gemini/skills/assay/scripts/assay_cli.py` else `skills/assay/scripts/assay_cli.py`, invoking `estimate <spec-dir> --if-configured --write-report --append-review` on `A++`, staying completely silent when unconfigured per user and preserving local-only review invariant) and update `skills/smithy/SKILL.md` (surface `cost-estimate.md` P50 summary at `temper → quench` gate only when configured and present) (depends on T014, T016)
  - Satisfies: FR-019, FR-020
  - Gate: `grep -q '.claude/skills/assay/scripts/assay_cli.py' skills/temper/SKILL.md && grep -q 'skills/assay/scripts/assay_cli.py' skills/temper/SKILL.md && grep -q -- '--write-report' skills/temper/SKILL.md && grep -q -- '--append-review' skills/temper/SKILL.md && grep -qi 'uncalibrated' skills/temper/SKILL.md && grep -q 'cost-estimate.md' skills/smithy/SKILL.md` exits `0`
- [x] T018 [US5] Update `install.sh` (`STAGE_SKILLS` + `ALIASES` in bash 3.2 style), `tests/smoke.sh` (assert `assay` and `prd-cost-estimate` install/verify/prune/uninstall), and `.github/workflows/ci.yml` (check `assay`, `prd-cost-estimate`, and add a unit-test job/step with `submodules: recursive` running `python3 -m unittest discover -t . -s tests -p "test_assay*.py"`) (depends on T014, T016)
  - Satisfies: FR-018, NFR-001
  - Gate: `bash -n install.sh tests/smoke.sh && shellcheck install.sh tests/smoke.sh && tests/smoke.sh && grep -q 'assay' .github/workflows/ci.yml && grep -q 'prd-cost-estimate' .github/workflows/ci.yml && python3 -c "import re; y=open('.github/workflows/ci.yml').read(); jobs=[b for b in re.split(r'\n  (?=[A-Za-z0-9_-]+:)', y) if 'test_assay' in b]; assert jobs and all('submodules: recursive' in b for b in jobs)"` exits `0`
- [x] T015 [US5] Complete step definitions in `tests/test_assay_bdd.py` (depends on T001b, T014, T017, T018) executing all scenarios in `tests/features/costing-estimate.feature` end-to-end against `assay_cli.py`, `temper`/`smithy` contracts, and `install.sh`
  - Satisfies: FR-001, FR-006, FR-009, FR-012, FR-014, FR-015, FR-016, FR-017, FR-018, FR-019, FR-020, NFR-001
  - Gate: `python3 -m unittest tests.test_assay_bdd -v 2>&1 | tee /tmp/t015.out | grep -qE '^Ran [5-9][0-9]* tests|^Ran [1-9][0-9]+ tests' && grep -qx 'OK' /tmp/t015.out && ! grep -q 'skipped=' /tmp/t015.out` exits `0`

**Checkpoint**: `assay` fully packaged and wired into Damascus pipeline, CI, and BDD Green gate.

---

## Phase 7: Polish, Docs & End-to-End Verification

**Purpose**: Document the feature cleanly for users and validate every CI, smoke, BDD, frontmatter, and unit test gate.

- [x] T019 [P] [POLISH] Update `README.md` (document `assay` / `prd-cost-estimate`, `assay sync`, `assay pricing`, 3-lens comparison matrix, and privacy boundary) and add `[Unreleased]` entries in `CHANGELOG.md`
  - Satisfies: FR-020, NFR-004, NFR-005
  - Gate: `grep -q 'assay' README.md && grep -q 'prd-cost-estimate' README.md && ! grep -Eqi '\b(inches|miles|pounds|fahrenheit)\b' README.md && (git diff --name-only HEAD -- CHANGELOG.md; git diff --name-only origin/master...HEAD -- CHANGELOG.md) | grep -qx 'CHANGELOG.md'` exits `0`
- [x] T020 [POLISH] Run full local verification suite: `bash -n install.sh tests/smoke.sh`, `shellcheck install.sh tests/smoke.sh`, `tests/smoke.sh`, symlink & YAML frontmatter lint checks across `skills/*/SKILL.md` and `agents/*.md`, `temper`/`smithy` contract checks, and `python3 -m unittest discover -t . -s tests -p "test_assay*.py" -v` (depends on T015, T017, T018, T019)
  - Satisfies: FR-018, FR-019, FR-020, NFR-001, NFR-002, NFR-003, NFR-005, NFR-006
  - Gate: `bash -n install.sh tests/smoke.sh && shellcheck install.sh tests/smoke.sh && tests/smoke.sh && test "$(readlink skills/prd-cost-estimate)" = "assay" && for f in skills/*/SKILL.md agents/*.md; do head -1 "$f" | grep -qx -- '---' || exit 1; awk '/^---$/{c++; next} c==1 && /^name:/{n=1} c==1 && /^description:/{d=1} END{exit !(n && d)}' "$f" || exit 1; done && grep -q 'assay_cli.py' skills/temper/SKILL.md && grep -q 'cost-estimate.md' skills/smithy/SKILL.md && python3 -m unittest discover -t . -s tests -p "test_assay*.py" -v 2>&1 | tee /tmp/t020.out | grep -qE '^Ran [1-9][0-9]* tests' && grep -qx 'OK' /tmp/t020.out && ! grep -q 'skipped=' /tmp/t020.out` exits `0`

---

## FR / NFR ↔ Task Traceability Matrix

| Requirement | Mapped Tasks |
|-------------|--------------|
| `FR-001` | T001, T001b, T003, T004, T013, T014, T015 |
| `FR-002` | T005, T006 |
| `FR-003` | T004b, T004c, T005, T006 |
| `FR-004` | T005, T006, T013, T014 |
| `FR-005` | T005, T006, T013, T014 |
| `FR-006` | T001, T001b, T007, T008, T013, T014, T015 |
| `FR-007` | T007, T008 |
| `FR-008` | T007, T008 |
| `FR-009` | T001, T001b, T004b, T004c, T009, T010, T015 |
| `FR-010` | T009, T010 |
| `FR-011` | T009, T010, T013, T014 |
| `FR-012` | T001, T001b, T003, T004, T011, T012, T013, T014, T015 |
| `FR-013` | T002, T011, T012, T013, T014 |
| `FR-014` | T001, T001b, T002, T011, T012, T013, T014, T015 |
| `FR-015` | T001, T001b, T002, T011, T012, T015 |
| `FR-016` | T001, T001b, T002, T011, T012, T013, T014, T015 |
| `FR-017` | T001, T001b, T011, T012, T013, T014, T015 |
| `FR-018` | T001, T001b, T002, T015, T016, T018, T020 |
| `FR-019` | T001, T001b, T015, T017, T020 |
| `FR-020` | T001, T001b, T015, T017, T019, T020 |
| `NFR-001` | T001b, T002, T004, T004c, T006, T008, T010, T012, T014, T015, T018, T020 |
| `NFR-002` | T009, T010, T013, T014, T020 |
| `NFR-003` | T005, T007, T008, T009, T010, T011, T012, T020 |
| `NFR-004` | T003, T004, T007, T008, T011, T012, T019 |
| `NFR-005` | T002, T006, T010, T011, T012, T014, T019, T020 |
| `NFR-006` | T004c, T009, T010, T012, T013, T014, T020 |
