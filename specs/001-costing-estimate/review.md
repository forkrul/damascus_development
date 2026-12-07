# Adversarial Review Log — Historical PRD Costing & Timeline Estimation (`assay`)

## Round 1 — 2026-12-07 16:05
- Critics: completeness, feasibility, testability
- Blocking: 11  Nits: 3 (1 killed by judge)
- Rating: B
- Findings applied:
  1. `plan.md:Approach §2` & `spec.md:FR-006..FR-008`: Defined exact local harness formats, paths, env var (`$ASSAY_DGX_LOG_PATH`), chunk dedup (`requestId`), `input_tokens` normalization, `(session_id, model_id)` aggregation, `provider` mapping, and `cwd -> repo_full_name` resolution across `claude`, `agy`, `opencode` (`opencode.db`), and `dgx`.
  2. `spec.md:Key Entities`, `plan.md:Entities`, `tasks.md:T002/T011`: Added `HardwareProfile.thinking_token_multiplier` across all three artifacts and specified concrete baseline `default_pricing.json` defaults (`models`, `default_models`, `stage_split`, `subscription_windows: []`, `hardware_profiles`, `log_sources`).
  3. `spec.md:FR-002..FR-004 & Key Entities`, `plan.md:Approach §1 & SQLite Schema`: Specified batched `gh api graphql` queries, conditional SPDD blob fetch via `mergeCommit.oid`, `review.md` parsing regexes, non-null `spec_slug`, permission `403` skip vs. quota `403`/`429` exit `3`, backfill-safe `synced_since` / `watermark_merged_at` / `watermark_sha`, and aligned `spec.md` Key Entities with `plan.md`.
  4. `spec.md:FR-009..FR-011`, `plan.md:Approach §3`: Removed unshareable `additions + deletions` proxy, switched to RMS distance `sqrt(sum(dz^2)/m)` with `m == 0` fallback, separated top-`K` searches on `n_timeline` vs. `n_tokens` cohorts, deduplicated `FR-`/`NFR-` IDs, set `.prd/` missing triplet fields to `NULL`, and aggregated `spec_artifacts`/`harness_sessions` per PR.
  5. `spec.md:FR-014..FR-017 & NFR-006`, `plan.md:Approach §4 & Operations`: Clarified `uncached_input`, eliminated reasoning-token double-multiplication, added `default_models` + CLI overrides, defined Lens 2 `provider` join + `observed_tokens` + partial-month day proration + `end_date: null`, defined Lens 3 thinking-off/on math and mixed-tier `stage_split` allocation, and added `--as-of` / `--include-timestamp` for `NFR-006` determinism.
  6. `spec.md:FR-006/FR-017`, `plan.md:Operations`: Defined exact JSON keys and Markdown section structure for `estimate`, `status`, and `pricing show`, plus `sync` vs. `--logs` vs. `--logs-only`, `--log-dir harness=PATH`, `--since`/`--months` mutual exclusion, and `.prd/` `--write-report` output.
  7. `spec.md:FR-019`, `plan.md:Structure & Operations`, `tasks.md:T002/T013/T014/T017`: Standardized `sys.path` bootstrap (`assay_cli.py` + `tests/_assay_path.py`), portable hook path lookup (`.claude/skills/assay/scripts/assay_cli.py` else `skills/assay/scripts/assay_cli.py`), and `--append-review` CLI ownership/idempotency.
  8. `plan.md:Structure`, `tasks.md:T005..T008`: Split `tests/test_assay_harvesters.py` into `tests/test_assay_harvester_gh.py` and `tests/test_assay_harvester_logs.py` to eliminate `[P]` write/gate collisions.
  9. `tasks.md:T003/T005/T007/T009/T011/T013`: Separated Red (missing module `ImportError`) from Amber (minimal stub triggering behavioral `AssertionError`) in TDD gates.
  10. `plan.md:Norms`, `tasks.md:T015/T020`: Added stdlib BDD runner `tests/test_assay_bdd.py` wired into `T020` and CI to execute `tests/features/costing-estimate.feature`.
  11. `spec.md:SC-002/SC-008`, `tasks.md:T001..T020`: Upgraded non-executable/trivial gates (`T001`, `T002`, `T017`, `T018`, `T020`) and added explicit tests for `socket.socket` monkeypatching (`SC-002`), `n < K`/`n == 0` clamping, malformed/partial PRD, `0644` permission warning, `active_span_h`/`ci_runs`/filter tests, and `Ran > 0` / `0` skipped assertion.
  12. (NIT 1–3) Mandated `PRAGMA journal_mode=DELETE` + `0700`/`0600` (`plan.md:Entities`), split `FR-012` ownership (`db.py` + `pricing.py` + `assay_cli.py`), and fixed `T017` dependencies (removing `[P]`).
- Findings rejected:
  1. `completeness#4-sub` (`log1p` handling on binary `has_triplet`) — killed by judge as non-substantive math nit (z-score standardization cancels monotonic linear scaling of `{0, 1}`).

## Round 2 — 2026-12-07 16:15
- Critics: completeness, feasibility, testability
- Blocking: 10  Nits: 5 (3 killed by judge)
- Rating: B
- Findings applied:
  1. `spec.md:FR-015`, `plan.md:Approach §4`, `tasks.md:T011/T012`: Defined exact Lens 2 burn share formulas (`sub_projected_cost = (stage_tokens / 1_000_000) * effective_per_1m`, `burn_share_pct = sub_projected_cost / active_monthly_spend * 100`, `N/A` if `observed_tokens == 0` or `active_monthly_spend == 0`), inclusive `[start_date, end_date]` calendar bounds on both session filtering and day-proration, and inclusion of `repo_only`/`unmatched` sessions matching `provider`.
  2. `plan.md:Approach §4 & Operations`, `tasks.md:T011..T014`: Defined Mixed-row wall-clock `h` formula (`planning_temper_share * analog_P50_wall_clock_h + dgx_quench_h` thinking-off primary + `dgx_thinking_on_h`), `Full Local DGX` Lens 1/2 values (`0.0` / `N/A`), `status` enum (`calibrated` | `timeline-only` | `uncalibrated`), and complete nested JSON schemas for `status` and `estimate`.
  3. `spec.md:FR-009`, `plan.md:Approach §1/§3`, `tasks.md:T005/T009/T010`: Defined deterministic regex/table parsing rules for all 10 `FeatureComplexityVector` / `SpecArtifactSnapshot` fields (`parallel_task_ratio = 0.0` when `task_count == 0`, computed before PR aggregation) and normalized `spec_slug` across `.prd/` and `specs/`.
  4. `plan.md:Approach §1`, `tasks.md:T005/T006`: Fixed GraphQL `UPDATED_AT DESC` pagination early-stop (`updatedAt < effective_since` stop rule with `mergedAt` node filter), added `mergeCommit.statusCheckRollup` and null-safe fallbacks, and added a regression test case in `T005`.
  5. `plan.md:Approach §2`, `tasks.md:T007/T008/T013`: Clarified `--log-dir harness=PATH` replacement/repeat-append semantics, fixed `agy` `<conv-id>` extraction (`brain/<conv-id>/...` / `parents[2]` with flat fallback + optional metadata), and required `exact_branch` to validate the PR time window (degrading on multi-PR branch ambiguity).
  6. `plan.md:Approach §3`, `spec.md:FR-010`: Isolated z-score `mean`/`std` per cohort, excluded features with `< 2` non-null values or `std == 0`, and mandated inclusive linear interpolation (`pos = (n - 1) * q`).
  7. `spec.md:FR-012`, `plan.md:Operations`, `tasks.md:T003/T013`: Added `n_tokens` to `status` JSON and defined `n_tokens` (verified PRs) vs. `n_tokens_by_harness` (session rows per harness).
  8. `tasks.md:T001/T001b/T015..T018`, `plan.md:Norms/Phases`: Added Phase 1 `T001b` BDD step stubs (`Red` → `Amber`), fixed `T015`/`T017`/`T018` dependency graph (`T018` no longer depends on `T015`; `T015` depends on `T001b, T014, T017, T018`), required `submodules: recursive` in the `ci.yml` unit-test job, and expanded `T001`/`T001b`/`T015` traceability to `FR-012`, `FR-015`–`FR-017`, `FR-020`.
  9. `tasks.md:T003..T014, T020`: Changed Amber stubs to sentinel/empty returns yielding `AssertionError` (`FAIL`) rather than `NotImplementedError` (`ERROR`), and replaced prose `Gate:` lines with executable verification commands checking Amber `FAIL` and per-module Green (`Ran > 0`, `0` skipped).
  10. `tasks.md:T009/T011/T013`: Added explicit tests for `n_tokens == 0`, `repo_only`/`unmatched` sessions in Lens 2 `observed_tokens`, `0644` `pricing.json` warning, `status` missing/stale DB, and `< 2.0 s` zero-socket `status` benchmark on `1,000`/`5,000` DB.
  11. (NIT 1–5) Defined HTML-marker `--append-review` idempotency + `<prd_dir>/<prd_stem>.cost-estimate.md`, specified `ON CONFLICT(session_hash) DO UPDATE` for `harness_sessions`, added `opencode` `OperationalError` handling + `sha256` `dgx` fallback ID, added `-t .` + dual `_assay_path` import fallback, and added both portable `assay_cli.py` path greps to `T017` Gate.
- Findings rejected:
  1. `completeness#1-partial` (`monthly_token_allowance` on `SubscriptionWindow`) — killed by judge (subscriptions are dynamically rate-limited; burn share uses `monthly_cost` & historical observed rate).
  2. `feasibility#3-partial` (claim `tasks.md` has no `[UX]` tag) — killed by judge (`quench/SKILL.md:73` defines `[UX]` tags).
  3. `testability-NIT#1-partial` & `testability#4-partial` (`[P]` on `T003` and `Scenario: >= 5` on `T001`) — killed by judge (`T003 [P]` runs in parallel with `T001` after `T002`; `T001b` + `T015` execute all `.feature` scenarios).

## Round 3 — 2026-12-07 16:25
- Critics: completeness, feasibility, testability
- Blocking: 13  Nits: 7 (2 killed by judge)
- Rating: B
- Findings applied:
  1. `plan.md:Structure` & `tasks.md:T002`: Added `tests/__init__.py` so `python3 -m unittest discover -t . -s tests -p "test_assay*.py"` works cleanly without `ImportError`.
  2. `plan.md:Structure/Phases` & `tasks.md:T004b/T004c`: Extracted shared deterministic Markdown complexity parser into Phase 1 `skills/assay/scripts/md_parser.py` (with `tests/test_assay_md_parser.py`) so Phase 2 `harvester_gh.py` and Phase 4 `estimator.py` share one implementation without cross-phase inversion.
  3. `plan.md:Approach §1` & `spec.md:FR-002/FR-004`: Defined exact `effective_since` derivation (`requested_since` on first sync/`--full`/backfill, else `watermark_merged_at`), strict `>` skip on incremental syncs, monotonic `watermark_merged_at = max(...)`, `body`/`pageInfo`/`rateLimit` GraphQL fields, and sibling SPDD blob fetching.
  4. `plan.md:Approach §2`: Specified OpenAI/vLLM `dgx` normalization (`input_tokens = prompt_tokens`, `cached_input_tokens = min(cached_tokens, prompt_tokens)`).
  5. `plan.md:Approach §2`: Defined `--log-dir` file/directory/glob expansion, silent skip on absent paths (exit `1` only on bad syntax/unknown harness), ignoring non-usage JSON lines, and case-insensitive substring/prefix `provider` mapping.
  6. `plan.md:Approach §3` & `tasks.md:T009`: Defined multi-`spec_artifacts` per-PR aggregation rules, zero-artifact `files_changed` fallback, `total_tokens`, deterministic tie-breaking `(distance, -m, -merged_at_epoch, repo_full_name, pr_number)`, `T\d+[A-Za-z]*` task regex, and Markdown table header exclusion.
  7. `spec.md:FR-015`, `plan.md:Approach §4`, `tasks.md:T011`: Fixed Lens 2 `observed_tokens` double-counting by deduplicating `harness_sessions` (`DISTINCT session_hash`) over the union of `--as-of`-clamped `[start_date, min(end_date or as_of, as_of)]` intervals (skipping `start_date > as_of`).
  8. `plan.md:Approach §3/§4 & Operations`: Standardized `float|null` JSON types (`null` in JSON, `"N/A"` in Markdown/text) and defined `matrix` shapes under `"uncalibrated"` (`[]`) and `"timeline-only"`.
  9. `plan.md:Approach §4 & Operations`: Gated concurrent DGX throughput on `(parallel_task_ratio or 0.0) > 0.0`, added `dgx_single_stream_h` and `P25`/`P80` fields (`api_cost_p25/p80`, `wall_clock_p25_h/p80_h`), and specified exact non-DGX `null` and Mixed DGX-share values across all 5 matrix rows.
  10. `plan.md:Approach §4 & Operations`, `spec.md:FR-012/FR-013`: Specified read-only fallback to bundled `default_pricing.json` when default `pricing.json` is absent (`exit 1` on explicit missing `--pricing PATH` or invalid JSON) and added `--pricing PATH` to `sync`.
  11. `spec.md:Key Entities` & `plan.md:Approach §3/Operations`: Defined `FeatureComplexityVector.source_type` enum (`"prd"` | `"triplet"`).
  12. `tasks.md:T001b/T003/T004b/T005/T007/T009/T011/T013`: Enforced `! grep -qE 'errors=|skipped='` on all Red→Amber Gates.
  13. `tasks.md:T019`: Fixed `CHANGELOG.md` Gate to inspect `HEAD` and `origin/master...HEAD` diffs rather than unstaged working tree only.
  14. (NIT 1–7) Aligned `plan.md:Phases` Phase 3 dependency (`Phase 1`), scoped `T018` `submodules: recursive` check to the unit-test job, added secondary CLI/harvester test bullets (`--full`, `exit 3` commits, `duration_s` fallback, `--force`, `$XDG_CONFIG_HOME`, model/profile flags), and added the YAML frontmatter `awk` lint loop to `T020` Gate.
- Findings rejected:
  1. `feasibility-NIT#6` (unexpanded `$ASSAY_DGX_LOG_PATH` literal fallback) — killed by judge (absent paths already skip silently).
  2. `completeness-NIT#2-part1` (root-level `quench-log.md` outside `specs/<slug>/`) — killed by judge (`quench-log.md` lives inside `specs/<slug>/` per `quench`).

## Round 4 — 2026-12-07 16:35
- Critics: completeness, feasibility, testability (Completeness returned 0 findings)
- Blocking: 3  Nits: 0 (0 killed by judge)
- Rating: A
- Findings applied:
  1. `tasks.md:T018`: Replaced `rsplit('\n  ', 1)[-1]` with 2-space top-level job-key split (`re.split(r'\n  (?=[A-Za-z0-9_-]+:)', y)`) so step-level indentation no longer strips `submodules: recursive` from `.github/workflows/ci.yml` validation.
  2. `tasks.md:T020`: Added `|| exit 1` on both `head -1` and `awk` checks inside the YAML frontmatter lint loop so earlier file failures cannot be masked by `agents/*.md`.
  3. `tasks.md:T013`: Added `< 2.0 s` zero-socket (`socket.socket` monkeypatched) end-to-end benchmark on `1,000` PRs / `5,000` sessions (with active subscription windows exercising Lens 2) for `estimate <target>` per `SC-002`.

## Round 5 — 2026-12-07 16:45
- Critics: completeness, feasibility, testability
- Blocking: 0  Nits: 0 (0 killed by judge)
- Rating: A+  (clean pass 1 of 2)
- Notes: All 3 critics independently attacked ingestion/parser/k-NN isolation, 3-lens math/matrix JSON schemas, and DAG/Gate/CI/bash-3.2 contracts and returned zero findings. Maximum 5 rounds reached (`A++` requires 2 consecutive clean passes); escalating to user per `temper` / `smithy` Gate #2.

## Round 6 — 2026-12-07 16:30 (User-Approved Confirmation Pass)
- Critics: completeness, feasibility, testability
- Blocking: 0  Nits: 0 (0 killed by judge)
- Rating: A++  ← exit (clean pass 2 of 2)
- Notes: User-approved confirmation round after Round 5 `A+`. All 3 fresh critics independently tested schema/edge-case completeness, GraphQL/SQLite/3-lens feasibility & repo contracts, and task DAG/Gate/BDD testability across 9 attack angles with zero surviving findings.
