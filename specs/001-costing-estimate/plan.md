# Implementation Plan: Historical PRD Costing & Timeline Estimation (`assay`)

**Branch**: `costing-estimate` | **Date**: 2026-12-07 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-costing-estimate/spec.md`

---

## Requirements

- **Functional coverage (`FR-001`..`FR-020`):** Deliver an optional, per-user local costing subsystem (`assay`) spanning (1) incremental `gh api graphql` harvesting across ~18 months (`548 d`) of user-configured org repos (`--org` / `default_org`) with `updatedAt`-safe pagination, exact `effective_since`, monotonic `watermark_merged_at`, and wider-lookback backfill, (2) local harness token-log ingestion across Claude Code, Antigravity (AGY), OpenCode (`opencode.db`), and local inference gateways with SHA-256 session+model hashing, `ON CONFLICT DO UPDATE`, and explicit `join_confidence` tiers, (3) a shared Phase 1 Markdown complexity parser (`md_parser.py`) feeding both `harvester_gh.py` and `estimator.py`, plus RMS standardized `log1p` k-NN analog matching emitting inclusive `P25`/`P50`/`P80` bands and independent `n_timeline` / `n_tokens` cohorts, (4) a 3-lens rate-card engine (API, deduplicated date-ranged multi-subscription amortization & burn share, and local hardware wall-clock + `kWh`/capex) with 5-row mixed-tier matrix, read-only default `pricing.json` fallback, and deterministic `--as-of` / `--include-timestamp` controls, and (5) first-class Damascus packaging (`skills/assay/`, `skills/prd-cost-estimate -> assay`, `temper` silent-when-unconfigured `--if-configured` hook, `smithy` conditional handoff summary, `install.sh`, `tests/smoke.sh`, `tests/__init__.py`, stdlib BDD suite, and CI).
- **Non-functional targets (`NFR-001`..`NFR-006`):** Python 3.9+ stdlib-only runtime (zero `pip` dependencies), bash 3.2 compatibility in `install.sh`, `< 2.0 s` offline execution on `1,000` PRs / `5,000` sessions, `PRAGMA journal_mode=DELETE` with `0700` parent dirs and `0600` files, zero synthetic data fabrication, SI units exclusively (`s`, `min`, `h`, `d`, `tok/s`, `W`, `kWh`, `kB`, `MB`), and byte-identical deterministic output under `--as-of`.

---

## Entities

All persistent entities live out-of-repo in SQLite (`~/.cache/damascus/costing.db`, honoring `$XDG_CACHE_HOME/damascus/costing.db`). `db.py` creates parent directories with `0700`, pre-creates the DB file via `os.open(..., 0o600)`, and enforces `PRAGMA journal_mode=DELETE` so no `-wal`/`-shm` sidecar files appear under default `umask`.

### SQLite Schema (`costing.db`)

| Table | Primary Key | Unique / Indexes | Columns & Notes |
|-------|-------------|------------------|-----------------|
| `sync_meta` | `key` (`TEXT`) | — | `key`, `value`, `updated_at`. Stores `schema_version`, `last_gh_sync_at`, `last_logs_sync_at`, `default_lookback_d`. |
| `repositories` | `repo_full_name` (`TEXT`) | `idx_repos_synced (last_synced_at)` | `repo_full_name`, `default_branch`, `is_private` (`INTEGER`), `pushed_at`, `last_synced_at`, `synced_since` (`TEXT`), `watermark_merged_at` (`TEXT`), `watermark_sha` (`TEXT`, latest synced `mergeCommit.oid`). |
| `pull_requests` | `id` (`INTEGER AUTOINCREMENT`) | `UNIQUE(repo_full_name, pr_number)`, `idx_pr_merged (merged_at)`, `idx_pr_branch (repo_full_name, branch)` | `repo_full_name`, `pr_number`, `title`, `branch`, `author`, `created_at`, `merged_at`, `wall_clock_h` (`REAL`), `active_span_h` (`REAL`), `files_changed` (`INTEGER`), `additions` (`INTEGER`), `deletions` (`INTEGER`), `commit_count` (`INTEGER`), `model_trailers` (`TEXT` JSON array), `ci_runs` (`INTEGER`). |
| `spec_artifacts` | `id` (`INTEGER AUTOINCREMENT`) | `UNIQUE(repo_full_name, pr_number, spec_slug)` | `repo_full_name`, `pr_number`, `spec_slug` (`TEXT NOT NULL`, normalized slug stripping leading `\d+[-_]`), `prd_path`, `fr_count` (`INTEGER`), `nfr_count` (`INTEGER`), `entity_count` (`INTEGER`), `operation_count` (`INTEGER`), `task_count` (`INTEGER NULL`), `parallel_task_count` (`INTEGER NULL`), `ux_task_count` (`INTEGER NULL`), `file_touch_count` (`INTEGER`), `spec_words` (`INTEGER`), `has_triplet` (`INTEGER`), `temper_rounds` (`INTEGER`), `review_rating` (`TEXT`), `has_quench_log` (`INTEGER`). |
| `harness_sessions` | `session_hash` (`TEXT`) | `idx_sess_repo (repo_full_name, started_at)`, `idx_sess_pr (repo_full_name, pr_number)`, `idx_sess_prov (provider, started_at)` | `session_hash` (first 16 hex chars of `sha256(harness + ":" + raw_session_id + ":" + model_id)`), `harness` (`claude`\|`agy`\|`opencode`\|`dgx`), `provider` (`anthropic`\|`google`\|`local_dgx`\|`other`), `model_id`, `repo_full_name`, `branch`, `pr_number` (`INTEGER NULL`), `join_confidence` (`exact_branch`\|`repo_window`\|`repo_only`\|`unmatched`), `started_at`, `duration_s` (`REAL`), `input_tokens` (`INTEGER`, normalized total input including cached reads), `cached_input_tokens` (`INTEGER`), `output_tokens` (`INTEGER`), `reasoning_tokens` (`INTEGER`), `source_file` (hashed/basename only). Upserted via `ON CONFLICT(session_hash) DO UPDATE`. |

### Configuration Entities (`~/.config/damascus/pricing.json`, honoring `$XDG_CONFIG_HOME`)

- **`default_pricing.json` Baseline Defaults** (written with `0700` parent dir and `0600` mode on `assay pricing init`; also used as read-only fallback by `estimate`, `status`, `sync --logs`/`--logs-only`, and `pricing show` when default `pricing.json` does not exist yet):
  - `schema_version`: `1`
  - `display_currency`: `"USD"`
  - `fx_rate_from_usd`: `1.0`
  - `stale_cache_days`: `7`
  - `stage_split`: `{"planning_temper_share": 0.25, "quench_share": 0.75}`
  - `default_models`: `{"google": "gemini-2.5-pro", "anthropic": "claude-sonnet-4-5", "local_dgx": "local-hardware"}` (plus `"default_org": null`)
  - `models` (`ModelPricingTier` list, USD per 1M tokens, user-editable):
    - `gemini-2.5-pro` (`provider: "google"`, `input_per_1m: 1.25`, `cached_input_per_1m: 0.31`, `output_per_1m: 10.00`, `reasoning_per_1m: 10.00`, `thinking_multiplier: 1.0`)
    - `claude-sonnet-4-5` (`provider: "anthropic"`, `input_per_1m: 3.00`, `cached_input_per_1m: 0.30`, `output_per_1m: 15.00`, `reasoning_per_1m: 15.00`, `thinking_multiplier: 1.0`)
    - `claude-opus-4-5` (`provider: "anthropic"`, `input_per_1m: 15.00`, `cached_input_per_1m: 1.50`, `output_per_1m: 75.00`, `reasoning_per_1m: 75.00`, `thinking_multiplier: 1.0`)
  - `subscription_windows` (`SubscriptionWindow` list): `[]` by default (zero personal billing data committed; fields: `window_id`, `provider`, `plan_label`, `quantity`, `monthly_cost`, `start_date`, `end_date` where `null` means active through `--as-of`).
  - `hardware_profiles` (`HardwareProfile` list):
    - `local-hardware` (`model_id: "local-model"`, `prefill_tok_s: 1000.0`, `decode_tok_s: 40.0`, `concurrent_tok_s: 80.0`, `thinking_token_multiplier: 1.0`, `power_w: 0.0`, `electricity_per_kwh: 0.0`, `amortization_per_h: 0.0`)
  - `log_sources`: `{"claude": ["~/.claude/projects/*/*.jsonl"], "agy": ["~/.gemini/antigravity-cli/brain/*/.system_generated/logs/transcript.jsonl"], "opencode": ["~/.opencode/share-opencode/opencode.db", "~/.local/share/opencode/opencode.db"], "dgx": ["$ASSAY_DGX_LOG_PATH", "~/.cache/dgx-spark/usage.jsonl"]}`

---

## Approach

### 1. Incremental `gh api graphql` Harvesting (`harvester_gh.py`)
- **Auth & Lookback:** Runs `gh auth status` first; failure or unreachable host exits `2` before opening `costing.db`. Lookback computes `requested_since` from `--since YYYY-MM-DD` or `--months N` (`round(N * 30.44)` days, default `18` / `548 d`); passing both `--since` and `--months` exits `1`.
- **Exact `effective_since` & Watermark Rules:**
  - `is_backfill = (repo.synced_since is not None) and (requested_since < repo.synced_since)`
  - If `--full` or `repo.synced_since is None` or `is_backfill`: `effective_since = requested_since` (and PR nodes are skipped only when `mergedAt is None` or `mergedAt < requested_since`, idempotently upserting on `UNIQUE(repo_full_name, pr_number)`).
  - Else (normal incremental forward sync): `effective_since = repo.watermark_merged_at or requested_since`, and PR nodes are skipped when `mergedAt is None` or `mergedAt <= repo.watermark_merged_at` (strict `>` boundary per `Spec`).
  - On commit per repo: `synced_since = min(existing_synced_since, requested_since)` (or `requested_since` if `None`), and `watermark_merged_at = max(existing_watermark_merged_at, max_seen_merged_at)` (monotonic — never regresses if a backfill finds no newer PRs).
- **Repo Discovery & Batched GraphQL:** Lists private org repos via paginated `gh api graphql` (`organization(login: $org) { repositories(privacy: PRIVATE, first: 100, after: $cursor) { pageInfo { hasNextPage endCursor } nodes { ... } } }`) or fetches `--repo owner/name`, also requesting `rateLimit { remaining resetAt }`. For each repo, queries `pullRequests(states: MERGED, first: 50, orderBy: {field: UPDATED_AT, direction: DESC}, after: $cursor)` returning `pageInfo { hasNextPage endCursor }` and node fields: `number`, `title`, `body`, `author { login }`, `headRefName`, `createdAt`, `updatedAt`, `mergedAt`, `mergeCommit { oid statusCheckRollup { contexts { totalCount } } }`, `additions`, `deletions`, `changedFiles`, `commits(last: 100) { totalCount nodes { commit { committedDate message statusCheckRollup { contexts { totalCount } } } } }`, and `files(first: 100) { nodes { path } }`.
- **Pagination & Null-Safety Rules:** Because `UPDATED_AT DESC` is not monotonic on `mergedAt`, pagination stops ONLY once `node.updatedAt < effective_since` (since `mergedAt <= updatedAt`). Null-safe fallbacks: `author.login` → `"unknown"`, `mergeCommit` → `default_branch` for blob fetches, `statusCheckRollup` → `mergeCommit.statusCheckRollup` then latest commit `statusCheckRollup`, defaulting to `0`.
- **Metrics & Conditional SPDD Blobs:** Computes `wall_clock_h = max(0.0, (mergedAt - createdAt) / 3600)` and `active_span_h = (max(committedDate) - min(committedDate)) / 3600` (falling back to `wall_clock_h` when `<= 1` commit). Extracts `Model:` trailers case-insensitively (`^\s*Model:\s*(.+)$`) from commit messages + PR `body`. **Only** when `files` touches `.prd/` or `specs/<slug>/` paths, executes one batched GraphQL `object(expression: "<ref>:<path>")` query (`ref = mergeCommit.oid or default_branch`) fetching the touched `.prd/` file(s) and all sibling `specs/<slug>/{spec,plan,tasks,review,quench-log}.md` files at `ref`, extracting complexity counts via `md_parser.py` (§3 rules) and parsing `review.md` (`temper_rounds` = count of `^##\s+Round\s+\d+`, `review_rating` = last `^-?\s*Rating:\s*([A-F][+]{0,2})`). Normalizes `spec_slug` by stripping leading `\d+[-_]` from `specs/NNN-<slug>/` or `.prd/NNN_<slug>.md` stem so PRD + triplet on the same PR merge cleanly on `UNIQUE(repo_full_name, pr_number, spec_slug)`.
- **Rate Limits:** Commits SQLite transaction **per completed repository**. If `gh` returns HTTP `429`, `"rate limit"` in stderr/body, or GraphQL `rateLimit.remaining == 0`, preserves completed repos, computes reset delta in `s`/`min`, prints remaining quota + completed/remaining repo counts, and exits `3`. A repo-specific permission `403` (without quota exhaustion) logs a warning and skips that repo.

### 2. Local Harness Token-Log Ingestion (`harvester_logs.py`)
- **CLI Modes & `--log-dir` Expansion:** Bare `assay sync` runs GitHub only; `--logs` runs GitHub + local logs; `--logs-only` runs local logs only (zero `gh` calls); `--pricing PATH` overrides `pricing.json` path (for `log_sources` overrides; missing default `pricing.json` falls back read-only to `default_pricing.json`). Passing `--log-dir harness=PATH` **replaces** `log_sources[harness]` (leaving unspecified harnesses intact); repeating `--log-dir harness=PATH2` appends to that override list. Path expansion per entry: if `PATH` is an existing file, scan that file; if `PATH` is an existing directory, scan `*.jsonl` (`claude`, `dgx`), `**/transcript.jsonl` (`agy`), or `opencode.db` (`opencode`); if `PATH` contains glob tokens, expand via `glob.glob`; if `PATH` does not exist, skip silently (`missing_paths_skipped`). Only malformed `harness=PATH` syntax (missing `=`) or unknown harness names exit `1`.
- **Per-Harness Parsers & Normalization:** Every parser normalizes `input_tokens` to **total input tokens (including cached reads)**, ignores prompt/code text, ignores valid JSON objects lacking token usage fields without incrementing `malformed_skipped`, computes `duration_s` from `max(ts) - min(ts)` when explicit duration is absent, and upserts into `harness_sessions` via `ON CONFLICT(session_hash) DO UPDATE`:
  - `claude` (JSONL): Reads `sessionId`, `requestId`, `cwd`, `gitBranch`, `timestamp`, `message.model`, `message.usage.{input_tokens, cache_read_input_tokens, cache_creation_input_tokens, output_tokens}`. Deduplicates streaming chunks sharing `requestId` (retaining last/max-output record), sums per `(sessionId, model)`, sets `cached_input_tokens = cache_read_input_tokens`, and `input_tokens = uncached + cache_read + cache_creation`.
  - `agy` (JSONL): Reads rows with `input_tokens` or `output_tokens` from `transcript.jsonl`. Extracts `<conv-id>` from the segment immediately following `brain/` (`parents[2]` on `brain/<conv-id>/.system_generated/logs/transcript.jsonl`), falling back to `path.parent.name` for flat `--log-dir` paths. Reads `model`, `input_tokens` (already total), `cache_read_tokens`, `output_tokens`, optional `reasoning_tokens` / `thinking_tokens` (default `0`), optional `cwd`/`repo`/`branch` (`NULL` when absent), and `created_at`; sums per `(conv_id, model)`.
  - `opencode` (SQLite): Opens `opencode.db` strictly read-only via `file:<path>?mode=ro&immutable=1`; catches `sqlite3.OperationalError` (incrementing `malformed_skipped` with warning if schema differs); reads `session` (`id`, `directory`, `model`, `tokens_input`, `tokens_output`, `tokens_reasoning`, `tokens_cache_read`, `tokens_cache_write`, `time_created`, `time_updated`); sets `cached_input_tokens = tokens_cache_read`, `input_tokens = tokens_input + tokens_cache_read + tokens_cache_write`, and converts ms timestamps (`>= 1e12`) to `s` for `duration_s`.
  - `dgx` (JSONL): Uses OpenAI/vLLM semantics where `prompt_tokens` already includes cached tokens (`input_tokens = prompt_tokens`, `cached_input_tokens = min(cached_tokens, prompt_tokens)` with `cached_tokens` defaulting to `0`); reads `$ASSAY_DGX_LOG_PATH` (or configured path) extracting `timestamp`, `session_id` (fallback `sha256(resolved_path)[:8]:<line>`), `model`, `prompt_tokens`, `cached_tokens`, `completion_tokens`, `reasoning_tokens` (default `0`), `duration_s`, `cwd`, `repo`, `branch`.
- **Provider Mapping & PR Join:** Maps `model_id` case-insensitively by substring/prefix (`"claude"` or `"anthropic/"` → `"anthropic"`, `"gemini"` or `"google/"` → `"google"`, `"qwen"` or `"dgx"` → `"local_dgx"`, else `"other"`). Resolves `repo_full_name` via (1) explicit `repo` field, (2) `git -C <cwd> remote get-url origin` normalized to `owner/repo` if `cwd` exists on disk, (3) unique repo-basename match in `costing.db`, else `NULL`. Joins to `pull_requests` via: (1) `exact_branch` (`repo_full_name` AND `branch` match AND `started_at` inside `[created_at - 24 h, merged_at + 1 h]` for exactly one PR — degrading if >1 PR matches), (2) `repo_window` (exactly one PR in `repo_full_name` covers `[created_at - 24 h, merged_at + 1 h]`), (3) `repo_only` (`pr_number = NULL`, never splitting overlapping PRs), else `unmatched`.

### 3. Shared Markdown Parser (`md_parser.py`) & k-NN Estimator (`estimator.py`)
- **Shared Deterministic Markdown Rules (`md_parser.py`, Phase 1 — imported by both `harvester_gh.py` and `estimator.py`):**
  - `source_type`: `"triplet"` if `spec.md`, `plan.md`, and `tasks.md` all exist and are non-empty (`has_triplet = 1`), else `"prd"` (`has_triplet = 0`).
  - `fr_count`: count of unique `FR-\d+` IDs across PRD or `spec.md`.
  - `nfr_count`: count of unique `NFR-\d+` IDs across PRD or `spec.md`.
  - `entity_count`: in `spec.md`, count bullet lines under `## Key Entities` / `### Key Entities` matching `^\s*[-*]\s+\*\*[^*]+\*\*`; in PRD or `plan.md`, count data rows under `## Entities` excluding both the Markdown table header row (`| Name | ... |` immediately above `|---|`) and the `|---|` separator row (`spec.md` preferred when triplet exists).
  - `operation_count`: count Markdown table data rows under `## Operations` in `plan.md` or PRD excluding both the table header row and `|---|` separator row (`0` if section absent).
  - `task_count`: count lines matching `^\s*-\s+\[[ xX]\]\s+T\d+[A-Za-z]*\b` in `tasks.md` (`NULL` when `tasks.md` absent).
  - `parallel_task_count`: count `task_count` lines containing `[P]` (`NULL` when `tasks.md` absent).
  - `parallel_task_ratio`: `parallel_task_count / task_count` when `task_count > 0`, `0.0` when `task_count == 0`, `NULL` when `tasks.md` absent (computed per snapshot prior to PR aggregation).
  - `ux_task_count`: count `task_count` lines containing `[UX]` or path substrings `frontend/`, `web/`, `ui/` (`NULL` when `tasks.md` absent).
  - `file_touch_count`: count distinct path tokens matching `(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+\.[A-Za-z0-9]+` across `tasks.md` (if triplet exists) or `## Structure` in `plan.md`/PRD.
  - `spec_words`: whitespace-split word count across `spec.md` + `plan.md` + `tasks.md` (if triplet exists) else the `.prd/` file.
  - Unreadable, missing, empty, or headingless targets exit `1`.
- **Per-PR Corpus Aggregation (`estimator.py`):**
  - When a PR has multiple `spec_artifacts` rows: sum `fr_count`, `nfr_count`, `entity_count`, `operation_count`, `task_count`, `parallel_task_count`, `ux_task_count`, `file_touch_count`, and `spec_words` (keeping task fields `NULL` if all snapshots lack `tasks.md`); set `has_triplet = max(has_triplet)`, `has_quench_log = max(has_quench_log)`, `temper_rounds = max(temper_rounds)`, `spec_slug` = primary/first slug sorted lexicographically, and `parallel_task_ratio` = arithmetic mean of non-null snapshot ratios (`NULL` if none).
  - When a PR has zero `spec_artifacts` rows: `spec_slug = None`, `has_triplet = 0`, `fr_count`..`ux_task_count` = `None`, and `file_touch_count = pull_requests.files_changed` (if non-null).
  - Per-PR token totals aggregate `harness_sessions` (`exact_branch` + `repo_window`) summing `input_tokens`, `cached_input_tokens`, `output_tokens`, `reasoning_tokens`, with `total_tokens = input_tokens + output_tokens + reasoning_tokens`.
- **Cohort Standardization, Distance & Inclusive Quantiles:** Computes `log1p(x)` mean and population `std` **independently per cohort** (`n_timeline` vs. `n_tokens`), excluding any feature with `< 2` non-null candidate values or `std == 0.0`. Computes RMS Euclidean distance `sqrt(sum(dz^2) / m)` over shared valid features (`m`), sorting analogs deterministically by `(distance, -m, -merged_at_epoch, repo_full_name, pr_number)`. If `m == 0` for all candidates, falls back deterministically to full-corpus quantiles with warning `"low_feature_overlap"`. Selects top-`K` (`min(K, n)`, default `K=5`) independently per cohort and computes **inclusive** linear-interpolation quantiles (`pos = (len(vals) - 1) * q`, supporting `n >= 1`). Status enum: `"uncalibrated"` (`n_timeline == 0` or DB missing, `matrix = []`), `"timeline-only"` (`n_timeline > 0` and `n_tokens < 3`, `token_bands = null`, token/cost/DGX cells `null` in JSON / `"N/A"` in Markdown), `"calibrated"` (`n_tokens >= 3`).

### 4. 3-Lens Pricing Engine & Matrix Formulas (`pricing.py`, `assay_cli.py`)
- **Pricing Config Loading & Clock (`NFR-006`):** When default `~/.config/damascus/pricing.json` is absent, `estimate`, `status`, `sync --logs`/`--logs-only`, and `pricing show` fall back **read-only** to bundled `default_pricing.json` without creating files on disk; explicit missing `--pricing PATH` or invalid JSON exits `1`. `status` and `estimate` accept `--as-of YYYY-MM-DDTHH:MM:SSZ` (default UTC now) and omit `generated_at` unless `--include-timestamp` is passed.
- **Lens 1 (Pay-as-you-go API):** Uses `default_models` (overridable via `--gemini-model` / `--claude-model`). `uncached_input = max(0, input_tokens - cached_input_tokens)`. Bills observed `reasoning_tokens` directly at `reasoning_per_1m` (no double-multiplication); if observed `reasoning_tokens == 0` and `thinking_multiplier > 1.0`, thinking-mode projection bills `(thinking_multiplier - 1.0) * output_tokens` at `reasoning_per_1m`.
- **Lens 2 (Deduplicated Date-Ranged Multi-Subscriptions):** Skips any `SubscriptionWindow` with `start_date > as_of_date`, and clamps effective window end to `min(end_date or as_of_date, as_of_date)`. `total_spend` sums `window.quantity * window.monthly_cost * (active_days / days_in_month(M))` across all clamped `(window, calendar_month)` pairs (`active_days = (min(month_end, eff_end) - max(month_start, start_date)).days + 1`). `total_observed_tokens` sums `(input_tokens + output_tokens + reasoning_tokens)` **at most once per distinct `session_hash`** matching `provider` (including `repo_only`/`unmatched`) whose `started_at` UTC date falls within the **union** of clamped `[start_date, eff_end]` intervals for that `provider`. Historical `effective_per_1m = total_spend / (total_observed_tokens / 1_000_000)` (`None` if `total_observed_tokens == 0`). On `--as-of`, `active_monthly_spend` sums `quantity * monthly_cost` for windows active on `as_of_date`; if `active_monthly_spend == 0` or `effective_per_1m is None`, `sub_projected_cost = None` and `sub_burn_share_pct = None`; else `sub_projected_cost = (stage_tokens / 1_000_000) * effective_per_1m` and `sub_burn_share_pct = (sub_projected_cost / active_monthly_spend) * 100.0`.
- **Lens 3 (Local DGX Spark):** `api_cost = 0.0`, `sub_* = None`. `prefill_h = uncached_input / prefill_tok_s / 3600`. Computes `dgx_single_stream_h = prefill_h + (output_tokens / decode_tok_s / 3600)` and `dgx_concurrent_h = prefill_h + (output_tokens / concurrent_tok_s / 3600)` (populated when `(parallel_task_ratio or 0.0) > 0.0`, else `None`). Primary thinking-off rate selects `concurrent_tok_s` when `(parallel_task_ratio or 0.0) > 0.0` else `decode_tok_s`. Thinking-on sensitivity: `dgx_thinking_on_h = prefill_h + (max(output_tokens + reasoning_tokens, round(output_tokens * thinking_token_multiplier)) / rate / 3600)`. `energy_kwh = (power_w / 1000.0) * dgx_wall_h`, `energy_cost = energy_kwh * electricity_per_kwh`, `capex_cost = dgx_wall_h * amortization_per_h`.
- **5-Row Matrix (`P50` primary + `P25`/`P80` fields):** Evaluates (1) `Full Gemini`, (2) `Full Claude`, (3) `Mixed Gemini + DGX`, (4) `Mixed Claude + DGX`, (5) `Full Local DGX`.
  - `Full Gemini` / `Full Claude`: `wall_clock_h = analog_P50_wall_clock_h` (`wall_clock_p25_h`, `wall_clock_p80_h`), `api_cost` (`api_cost_p25`, `api_cost_p80`), Lens 2 fields (`sub_*`), and all DGX/energy/capex fields = `null`.
  - `Full Local DGX`: `api_cost = 0.0` (`api_cost_p25 = 0.0`, `api_cost_p80 = 0.0`), `sub_* = null`, `wall_clock_h = dgx_concurrent_h or dgx_single_stream_h` (`wall_clock_p25_h`, `wall_clock_p80_h` on `P25`/`P80` tokens), `dgx_single_stream_h`, `dgx_concurrent_h`, `dgx_thinking_on_h`, `energy_kwh`, `energy_cost`, `capex_cost`.
  - `Mixed * + DGX`: cloud portion (`planning_temper_share * tokens`) fills `api_cost*` and `sub_*`; DGX quench portion (`quench_share * tokens`) fills `dgx_single_stream_h`, `dgx_concurrent_h`, `dgx_thinking_on_h` (DGX-only quench thinking-on duration), `energy_kwh`, `energy_cost`, `capex_cost`; mixed `wall_clock_h = (planning_temper_share * analog_P50_wall_clock_h) + dgx_quench_h` (and `wall_clock_p25_h` / `wall_clock_p80_h` analogously).
  - Under `"timeline-only"`, all 5 rows emit `wall_clock_h*` for `Full Gemini`/`Full Claude` and `null` for all token-derived cells; under `"uncalibrated"`, `matrix = []`. All USD amounts multiply by `fx_rate_from_usd`. JSON emits `null` for `None`; Markdown/text renders `None` as `"N/A"`.

---

## Structure

```text
skills/
├── assay/
│   ├── SKILL.md                        # Stage-companion skill contract (assay)
│   └── scripts/
│       ├── __init__.py                 # Package marker
│       ├── assay_cli.py                # CLI entrypoint; prepends scripts dir to sys.path[0]
│       ├── db.py                       # SQLite schema, PRAGMA journal_mode=DELETE, 0600/0700, DB stats
│       ├── md_parser.py                # Shared deterministic Markdown complexity parser (Phase 1)
│       ├── harvester_gh.py             # Batched gh api graphql harvester & watermark/rate-limit manager
│       ├── harvester_logs.py           # Claude / AGY / OpenCode / DGX Spark parser, SHA-256 hash, PR joiner
│       ├── estimator.py                # PR aggregation, RMS log1p k-NN, independent cohort quantiles
│       ├── pricing.py                  # Config loader/fallback, Lens 1/2/3 calculators, matrix
│       └── default_pricing.json        # Baseline non-sensitive rate card & log_sources defaults
├── prd-cost-estimate -> assay          # Relative invocation alias symlink
├── temper/SKILL.md                     # Portable offline assay hook at A++ exit gate
└── smithy/SKILL.md                     # Surface cost-estimate.md P50 summary at temper → quench gate
install.sh                              # Add assay to STAGE_SKILLS & prd-cost-estimate:assay to ALIASES
tests/
├── __init__.py                         # Package marker enabling unittest discover -t . -s tests
├── _assay_path.py                      # Shared test sys.path helper (supports tests.* and discover -t .)
├── features/
│   └── costing-estimate.feature        # Gherkin BDD scenarios for US1..US5
├── smoke.sh                            # Verify assay + prd-cost-estimate symlinks, pruning, uninstall
├── test_assay_bdd.py                   # Stdlib Gherkin parser & runner (Phase 1 stubs -> Phase 6 Green)
├── test_assay_db.py                    # DB schema, migrations, journal_mode=DELETE, 0600/0700, status
├── test_assay_md_parser.py             # Deterministic PRD/triplet Markdown parser unit tests (Phase 1)
├── test_assay_harvester_gh.py          # Mocked gh GraphQL/updatedAt/effective_since/403/rate-limit-3 tests
├── test_assay_harvester_logs.py        # Claude/AGY/OpenCode/DGX parsing, ON CONFLICT UPDATE, PR joiner
├── test_assay_estimator.py             # Multi-artifact PR aggregation, RMS k-NN, n<K/m==0/n_tokens==0/2, <2s
├── test_assay_pricing.py               # Lens 1/2/3 math, deduplicated multi-seat sub windows, local HW, FX
└── test_assay_cli.py                   # CLI subcommands, JSON schemas, --as-of, --write-report, --append-review
.github/workflows/ci.yml                # Check assay + prd-cost-estimate + unittest discover (submodules: recursive)
README.md                               # Document assay skill, sync workflow, and 3-lens pricing
CHANGELOG.md                            # [Unreleased] entries
```

---

## Operations

| Command / Hook | Arguments & Flags | Exit Codes & JSON / Markdown Schemas | Output / Side Effects |
|----------------|-------------------|---------------------------------------|-----------------------|
| `assay_cli.py sync` | `--org <org>` \| `default_org`, `--months 18` \| `--since YYYY-MM-DD`, `--full`, `--repo owner/name`, `--logs`, `--logs-only`, `--log-dir harness=PATH`, `--db PATH`, `--pricing PATH` | `0` ok, `1` bad/missing org or explicit `--pricing`, `2` gh auth/offline, `3` rate-limit | Updates `costing.db` (`0600`); prints `repos`, `prs`, `n_timeline`, `n_tokens`, `malformed_skipped` |
| `assay_cli.py status` | `--db PATH`, `--pricing PATH`, `--as-of ISO8601`, `--format text\|json` | `0` ok, `1` bad args/explicit `--pricing`. JSON: `{status ("calibrated"\|"timeline-only"\|"uncalibrated"), db_exists (bool), db_path (str), db_size_kb (float), cache_age_d (float\|null), stale_warning (bool), permission_warnings (list[str]), repo_count (int), n_timeline (int), n_tokens (int), n_tokens_by_harness (dict[str,int]), active_subscriptions ([{window_id, provider, plan_label, quantity, monthly_cost, start_date, end_date}])}` | Zero network (`< 2.0 s`); inspects DB metrics (`db.py`) + active sub windows (`pricing.py`) |
| `assay_cli.py pricing init \| show` | `init [--pricing PATH] [--force]`; `show [--pricing PATH] [--as-of ISO8601] [--format text\|json]` | `0` ok, `1` exists/invalid JSON/explicit missing `--pricing`. JSON: `{schema_version, display_currency, fx_rate_from_usd, stale_cache_days, stage_split, default_models, models, subscription_windows, hardware_profiles, log_sources}` | `init` creates `pricing.json` (`0700` dir / `0600` file); `show` falls back read-only to `default_pricing.json` when default file absent |
| `assay_cli.py estimate <target>` | `--db PATH`, `--pricing PATH`, `--k 5`, `--gemini-model`, `--claude-model`, `--dgx-profile`, `--as-of ISO8601`, `--include-timestamp`, `--format markdown\|json`, `--write-report`, `--output PATH`, `--append-review` | `0` ok, `1` missing/unreadable/empty target or explicit missing `--pricing`. JSON: `{status ("calibrated"\|"timeline-only"\|"uncalibrated"), target_path, display_currency, n_timeline, n_tokens, cache_age_d (float\|null), warnings (list[str]), complexity_vector ({source_type ("prd"\|"triplet"), fr_count, nfr_count, entity_count, operation_count, task_count, parallel_task_ratio, ux_task_count, file_touch_count, spec_words, has_triplet}), analogs ({timeline: [{repo_full_name, pr_number, title, spec_slug, distance, shared_features, wall_clock_h, active_span_h}], tokens: [{repo_full_name, pr_number, title, spec_slug, distance, shared_features, total_tokens}]}), timeline_bands_h ({wall_clock_h: {p25, p50, p80}\|null, active_span_h: {p25, p50, p80}\|null}), token_bands ({input, cached_input, output, reasoning} each {p25,p50,p80} \| null), stage_split, matrix ([{strategy, provider_models, api_cost, api_cost_p25, api_cost_p80, sub_effective_per_1m, sub_projected_cost, sub_burn_share_pct, active_monthly_spend, wall_clock_h, wall_clock_p25_h, wall_clock_p80_h, dgx_single_stream_h, dgx_concurrent_h, dgx_thinking_on_h, energy_kwh, energy_cost, capex_cost}])}`, plus `generated_at` only if `--include-timestamp` | Markdown sections: Header/Status, Complexity Vector, Top-K Analogs, P25/P50/P80 Bands, 3-Lens Matrix (renders `null` as `"N/A"`). `--write-report` writes `<spec-dir>/cost-estimate.md` or `<prd_dir>/<prd_stem>.cost-estimate.md` (or `--output`). `--append-review` replaces/appends marker block `<!-- assay:cost-estimate:start -->`...`<!-- assay:cost-estimate:end -->` in `review.md` (skipping with warning if `review.md` absent) |
| `temper` A++ hook | Resolves `.claude/skills/assay/scripts/assay_cli.py` else `skills/assay/scripts/assay_cli.py`; runs `estimate <spec-dir> --write-report --append-review` | Non-blocking inside `temper` | Writes `cost-estimate.md` + updates `review.md` marker block; degrades cleanly to `uncalibrated` if `costing.db` missing |

---

## Norms

- **Bash 3.2 & zero-build:** `install.sh` uses plain indexed arrays (`STAGE_SKILLS`, `ALIASES`) with zero associative arrays or GNU-only flags; `skills/assay/scripts/` uses Python 3.9+ stdlib exclusively and bootstraps `sys.path` via `assay_cli.py` + `tests/_assay_path.py` (with dual import fallback in tests and `tests/__init__.py` so both `tests.test_assay_*` and `unittest discover -t . -s tests` resolve cleanly).
- **SI units exclusively:** Report wall-clock and active spans in `h` / `min` / `s`, cache age in `d`, throughput in `tok/s`, power in `W`, energy in `kWh`, and file sizes in `kB` / `MB`.
- **Empirical honesty & zero synthetic data:** Never invent tokens or split overlapping `repo_only` sessions across PRs; surface exact `n_timeline`, `n_tokens`, and `uncalibrated` / `N/A` (`null` in JSON) labels whenever real data is sparse.
- **TDD & CI gates:** Follow `quench` BDD-first + red-amber-green TDD (`tests/features/costing-estimate.feature` stubbed in `T001b` Red→Amber and completed in `T015` Green, plus `test_assay_*.py` verifying Red → Amber sentinel `AssertionError` `FAIL` with zero `errors=`/`skipped=` → Green), keep `tests/smoke.sh` and `.github/workflows/ci.yml` (`submodules: recursive`) green, and maintain `CHANGELOG.md` `[Unreleased]`.

---

## Safeguards

- **Repo isolation:** Harvested repo/token data (`costing.db`) and personal billing (`pricing.json`) stay strictly in `$XDG_CACHE_HOME/damascus/` and `$XDG_CONFIG_HOME/damascus/` (`0700` dirs, `0600` files, `PRAGMA journal_mode=DELETE`), never committed inside Damascus or consumer repos. `--if-configured` makes pipeline hooks a silent no-op unless initialized per user.
- **Privacy minimization:** `harvester_logs.py` hashes raw session+model identifiers (`SHA-256[:16]`) and discards prompt text, tool payloads, and source code.
- **Rate-limit & failure safety:** `harvester_gh.py` verifies `gh auth status` upfront (exit `2`), commits per-repo watermarks so quota exhaustion never loses completed repos (exit `3`), skips permission-`403` repos with a warning, and `estimate` / `status` never open network sockets.
- **Non-blocking `temper` invariant:** If `costing.db` or `pricing.json` is missing during `temper`'s A++ exit gate, `temper` falls back read-only to `default_pricing.json`, records the `uncalibrated` notice cleanly, and completes without failing the local review loop.

---

## Phases

| Phase | Scope | Primary Stories / FRs | Dependency |
|-------|-------|-----------------------|------------|
| **Phase 1: Foundation** | BDD feature + step stubs (`T001`/`T001b`), `default_pricing.json`, `tests/__init__.py`, `_assay_path.py`, SQLite schema (`db.py`), shared `md_parser.py` | `FR-001`, `FR-003`, `FR-009`, `FR-012`, `FR-013`, `NFR-001`, `NFR-004`, `NFR-005` | None |
| **Phase 2: GitHub Harvester** | Batched `gh api graphql` org/PR/spec/trailer/CI harvester (`harvester_gh.py`) using `md_parser.py`, `updatedAt`-safe pagination, `effective_since` backfill watermarks & rate-limit handling | `US1` (`FR-002`..`FR-005`) | Phase 1 |
| **Phase 3: Harness Log Harvester** | Claude / AGY / OpenCode (`opencode.db`) / DGX Spark parser (`harvester_logs.py`), SHA-256 hash, `ON CONFLICT DO UPDATE`, `cwd`→repo & PR joiner | `US2` (`FR-006`..`FR-008`, `NFR-003`) | Phase 1 |
| **Phase 4: Estimator & k-NN Analogs** | PR-level `spec_artifacts`/`harness_sessions` aggregation, cohort-isolated RMS `log1p` k-NN matcher, inclusive `P25`/`P50`/`P80` bands, `< 2.0 s` zero-socket check | `US3` (`FR-009`..`FR-012`, `NFR-002`, `NFR-006`) | Phase 1, Phase 2, Phase 3 |
| **Phase 5: 3-Lens Pricing & CLI** | Lens 1/2/3 calculators, deduplicated stacked sub burn share, local HW sensitivity, 5-row matrix, CLI JSON/Markdown, `--if-configured`, `--write-report`, `--append-review` | `US4` (`FR-013`..`FR-017`) | Phase 1, Phase 4 |
| **Phase 6: Damascus, Installer, CI & BDD Green** | `skills/assay/SKILL.md`, `prd-cost-estimate -> assay`, `temper` A++ hook, `smithy` gate, `install.sh`, `tests/smoke.sh`, CI (`submodules: recursive`), BDD Green (`T015`) | `US5` (`FR-018`..`FR-020`) | Phase 5 |
| **Phase 7: Polish & Full Verification** | `README.md`, `CHANGELOG.md`, full `unittest` (`-t .`, `Ran > 0`, `0` skipped) + `smoke.sh` + `shellcheck` + `temper`/`smithy` + frontmatter lint checks | All `SC-001`..`SC-008` | Phase 6 |

---

## Constitution & Policy Check

- **Damascus local-only `temper` policy (`CLAUDE.md`):** Preserved — `temper` calls `assay_cli.py estimate` strictly offline against `costing.db` with zero external API calls.
- **Bash 3.2 & zero-build policy (`CLAUDE.md`):** Preserved — `install.sh` avoids associative arrays/GNU-only flags; `assay` has zero build step and zero external Python packages.
- **Zero synthetic data rule:** Preserved — missing/sparse token cohorts yield `uncalibrated` / `N/A` (`null` in JSON) with exact `n_timeline` and `n_tokens`.
- **SI units rule:** Preserved — all numeric labels and durations use SI units exclusively.
