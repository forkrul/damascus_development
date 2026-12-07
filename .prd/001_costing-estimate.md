# PRD 001: Historical PRD Costing & Timeline Estimation (`assay`)

**Status:** Confirmed (ready for anvil)
**Sequence:** 001
**Author:** Damascus Maintainers
**Created:** 2026-12-07

> **Problem Statement:**
> Build an optional historical PRD costing and timeline estimation module (`assay`) that benchmarks PRDs and tempered spec triplets against a user's locally cached private GitHub history and local harness token telemetry to estimate expected timelines and token/dollar execution costs across cloud APIs, overlapping subscriptions, and local hardware, while staying silent unless configured per user.

---

## Requirements

### Functional
- **FR-1 (Incremental GitHub org harvester):** Harvest ~18 months (default lookback `548 d`, configurable) of real history across user-specified GitHub organization/repositories (`--org <org>` or `default_org` in `pricing.json`) via `gh` CLI into a local SQLite database (`~/.cache/damascus/costing.db`). Capture repositories, pull requests, commits, diff/LOC/file churn, PR open→merge and commit-span wall-clock timelines, `.prd/`/`specs/`/`review.md`/`quench-log.md` artifacts, `Model:` trailers, and CI run metadata using incremental per-repo watermarks.
- **FR-2 (Hybrid local harness token-log harvester):** Ingest real token telemetry (input, cached-input, output, reasoning/thinking tokens, exact model ID, and wall-clock latency in `s`) from local Claude Code, Antigravity (AGY), OpenCode, and local gateway logs. Join sessions to harvested repos, branches, PRs, and time windows; explicitly separate `timeline-verified` vs. `token-verified` cohorts and always report exact sample sizes (`n_timeline`, `n_tokens`).
- **FR-3 (Feature extraction & nearest-neighbor analog estimator):** Extract structural complexity vectors from any PRD (`.prd/NNN_*.md`) or tempered spec triplet (`specs/NNN-<slug>/{spec,plan,tasks}.md`) and match against historical org features/PRs to emit **P25 / P50 / P80** quantile bands for wall-clock duration and token usage alongside the **top-K closest real historical PRs/features** as auditable analogs.
- **FR-4 (3-lens pricing & execution comparison matrix):** Compute and render cost and duration across **Gemini**, **Claude**, **Local DGX Spark**, and **mixed-tier pipeline routing** (e.g., Gemini or Claude for `forge`/`anvil`/`temper`, paired with local DGX Spark for `quench`) using a user-editable local rate card (`~/.config/damascus/pricing.json`) across three lenses:
  1. **Pay-as-you-go API pricing:** separate rates for input, cached input, output, and reasoning/thinking tokens (including thinking-token multipliers).
  2. **Subscription pricing with date-ranged windows:** track overlapping or stacked historical and current subscription windows (e.g., 2× Claude subscriptions + Gemini AI subscription) to compute both historical effective amortized cost (`$/1M tokens`, `$/feature`) and projected burn against active plan allowances.
  3. **Local DGX Spark costing:** `$0` marginal API fee, wall-clock duration derived from measured single-stream and concurrent `tok/s` plus prefill throughput, and optional configurable electricity draw (`W` × `h` → `kWh` × tariff) and hardware capital amortization.
- **FR-5 (`assay` skill, alias, and `temper` A++ exit hook):** Ship a new Damascus skill **`assay`** (`skills/assay/SKILL.md`) with relative symlink alias **`prd-cost-estimate -> assay`**, invokable standalone on any PRD or spec triplet, AND integrate an automatic local-only costing step at **`temper`'s A++ exit gate** that is surfaced at **`smithy`'s `temper → quench` gate**.
- **FR-6 (Installer & CI integration):** Wire `assay`, `prd-cost-estimate`, and its bundled scripts into `install.sh` (install, `--verify`, `--dry-run`, `--uninstall`, stale-link pruning), `tests/smoke.sh`, and `.github/workflows/ci.yml` (frontmatter, symlink integrity, and unit tests).

### Non-Functional
- **NFR-1 (Zero-build portability):** Implement the harvester, estimator, and pricing CLI in Python 3 standard library only (`sqlite3`, `json`, `subprocess`, `statistics`, `pathlib`, etc. — zero `pip` dependencies) bundled under `skills/assay/scripts/`. Preserve `install.sh` bash 3.2 compatibility.
- **NFR-2 (Local-only `temper` speed):** Post-temper estimation executes 100% locally against `~/.cache/damascus/costing.db` and `~/.config/damascus/pricing.json` with zero network calls and completes in `< 2 s`.
- **NFR-3 (Empirical integrity — zero synthetic data):** Never fabricate, simulate, or mock historical records or token counts. When the local cache is missing or `n_tokens` is below threshold, degrade transparently to `uncalibrated` or `timeline-only` with exact `n` counts and sync instructions.
- **NFR-4 (Privacy & MIT repo boundary):** Private repo metadata, PR details, harness logs, `default_org`, and personal subscription/billing figures remain strictly out-of-repo (`~/.cache/damascus/costing.db` and `~/.config/damascus/pricing.json`, `0600` permissions) and are never committed to Damascus or consumer repositories; automated pipeline hooks (`--if-configured`) remain completely silent unless configured per user.
- **NFR-5 (SI units only):** Report all durations, rates, power, energy, and sizes strictly in SI units (`s`, `min`, `h`, `d`, `tok/s`, `W`, `kWh`, `kB`, `MB`).

---

## Entities

| Name | Description | Key fields |
|------|-------------|------------|
| `Repository` | Tracked GitHub repo metadata and sync watermark | `repo_full_name`, `default_branch`, `is_private`, `last_synced_at`, `watermark_sha` |
| `PullRequestRecord` | Historical PR metrics, diff churn, timeline, and model provenance | `repo_full_name`, `pr_number`, `title`, `branch`, `created_at`, `merged_at`, `wall_clock_h`, `files_changed`, `additions`, `deletions`, `commit_count`, `model_trailers`, `ci_runs` |
| `SpecArtifactSnapshot` | Captured PRD/spec/plan/tasks/review/quench metadata linked to a PR or branch | `repo_full_name`, `pr_number`, `prd_path`, `fr_count`, `nfr_count`, `entity_count`, `task_count`, `parallel_task_count`, `ux_task_count`, `temper_rounds`, `review_rating` |
| `HarnessTokenSession` | Real local agent/gateway token session joined to repo/branch/time window | `session_hash`, `harness`, `model_id`, `repo_full_name`, `branch`, `started_at`, `duration_s`, `input_tokens`, `cached_input_tokens`, `output_tokens`, `reasoning_tokens`, `join_confidence` |
| `FeatureComplexityVector` | Normalized structural profile extracted from a target PRD or spec triplet | `source_type`, `fr_count`, `entity_count`, `operation_count`, `task_count`, `ux_task_count`, `file_touch_count`, `spec_words`, `has_triplet` |
| `ModelPricingTier` | Per-model API rates and thinking-token overhead configuration | `provider`, `model_id`, `input_per_1m`, `cached_input_per_1m`, `output_per_1m`, `reasoning_per_1m`, `thinking_multiplier` |
| `SubscriptionWindow` | Date-ranged subscription slot supporting stacked/multi-sub periods | `window_id`, `provider`, `plan_label`, `quantity`, `monthly_cost`, `start_date`, `end_date` |
| `HardwareProfile` | Local DGX Spark throughput, power draw, electricity tariff, and amortization | `profile_name`, `model_id`, `prefill_tok_s`, `decode_tok_s`, `concurrent_tok_s`, `power_w`, `electricity_per_kwh`, `amortization_per_h` |
| `CostEstimateReport` | Rendered P25/P50/P80 estimate, top-K analogs, cohort counts, and 3-lens matrix | `target_path`, `n_timeline`, `n_tokens`, `cache_age_d`, `analogs`, `duration_bands_h`, `token_bands`, `matrix_rows` |

---

## Approach

Build **`assay`** as an optional, per-user zero-dependency Python 3 stdlib module bundled inside Damascus (`skills/assay/`) that decouples slow, explicit data collection (`assay sync`) from instant, offline estimation (`assay estimate`) and stays silent (`--if-configured`) unless the user has initialized `pricing.json` or `costing.db`. An incremental harvester pulls ~18 months of user-configured GitHub PR/commit/spec timelines alongside real token logs from local Claude, Antigravity, OpenCode, and local inference gateways into `~/.cache/damascus/costing.db`, keeping private org data out of the MIT repository. When invoked standalone or on configured users' `temper` A++ exit gate, the estimator extracts a structural complexity vector from the PRD or tempered spec triplet, finds top-K nearest-neighbor historical analogs, computes P25/P50/P80 timeline and token bands with explicit `n_timeline` / `n_tokens` cohort counts, and prices Gemini, Claude, Local Hardware, and mixed-tier execution paths across API, date-ranged multi-subscription, and local hardware lenses.

---

## Structure

```text
damascus (in-repo):
├── skills/
│   ├── assay/
│   │   ├── SKILL.md                    # Stage-companion skill contract (assay)
│   │   └── scripts/
│   │       ├── assay_cli.py            # Unified CLI entrypoint (sync, status, pricing, estimate)
│   │       ├── db.py                   # SQLite schema, migrations, 0600 cache lifecycle
│   │       ├── harvester_gh.py         # Incremental gh CLI harvester for org repos
│   │       ├── harvester_logs.py       # Local Claude / AGY / OpenCode / DGX Spark token log parser
│   │       ├── estimator.py            # Feature vector extraction, k-NN analogs, P25/P50/P80 bands
│   │       ├── pricing.py              # 3-lens pricing engine (API, date-ranged subs, DGX Spark)
│   │       └── default_pricing.json    # Baseline non-sensitive rate card template
│   ├── prd-cost-estimate -> assay      # Relative invocation alias symlink
│   ├── temper/SKILL.md                 # Invoke local assay estimate at A++ exit gate
│   └── smithy/SKILL.md                 # Surface cost estimate at temper → quench handoff gate
├── tests/
│   ├── smoke.sh                        # Extended installer assertions for assay + alias
│   └── test_assay.py                   # Stdlib unittest suite (DB, analogs, 3-lens pricing, CLI)
├── .github/workflows/ci.yml            # Validate assay skill, alias symlink, and unit tests
├── install.sh                          # Install/verify/prune assay skill + prd-cost-estimate alias
├── README.md                           # Document assay skill and sync workflow
└── CHANGELOG.md                        # [Unreleased] entries

local machine (out-of-repo, 0600, never committed):
├── ~/.cache/damascus/costing.db        # Local GitHub + token log SQLite store
└── ~/.config/damascus/pricing.json     # User-editable API rates, multi-sub windows, DGX Spark profile
```

---

## Operations

| Operation | Input | Output | Notes |
|-----------|-------|--------|-------|
| `assay sync` | `--org <org>` (or `default_org`), `--months 18` (or `--since YYYY-MM-DD`), optional `--repo` | Updated `~/.cache/damascus/costing.db`, sync summary (`repos`, `PRs`, `n_timeline`, `n_tokens`) | Uses `gh` CLI + incremental watermarks; handles rate limits cleanly |
| `assay sync --logs` | Local harness log paths (Claude, AGY, OpenCode, DGX Spark) | Joined `HarnessTokenSession` rows in `costing.db` | Extracts real token counts & latency; hashes session IDs; stores zero prompt text |
| `assay status` | Local `costing.db` & `pricing.json` | Cache freshness (`d`), repo coverage, `n_timeline` vs. `n_tokens`, missing sources | Warns if cache age exceeds configured threshold |
| `assay pricing init \| show` | Optional `--edit` / config overrides | Initializes or prints `~/.config/damascus/pricing.json` | Manages Gemini/Claude API rates, date-ranged subscription windows (e.g., 2× Claude), and DGX Spark profile |
| `assay estimate <target>` | Path to `.prd/NNN_*.md` or `specs/NNN-<slug>/` | Markdown/terminal report + optional `specs/NNN-<slug>/cost-estimate.md` | 100% local (`< 2 s`); shows P25/P50/P80 bands, top-K analogs, and 3-lens comparison matrix |
| `temper` A++ exit hook | Tempered spec triplet after 2nd consecutive clean pass | `specs/NNN-<slug>/cost-estimate.md` + summary link appended to `review.md` | Zero network calls; degrades gracefully if `costing.db` is uninitialized |
| `install.sh` lifecycle | `--install`, `--verify`, `--dry-run`, `--uninstall` | Managed `.claude/skills/assay` and `.claude/skills/prd-cost-estimate` symlinks | Preserves consumer files and bash 3.2 compatibility |

---

## Norms

- **Zero-build & bash 3.2 portability:** `install.sh` must remain POSIX/bash 3.2 compatible (`tests/smoke.sh` verified); `assay` scripts must run on Python 3.9+ using only the standard library.
- **CI & repo hygiene:** Preserve relative alias symlinks (`prd-cost-estimate -> assay`), valid YAML frontmatter (`name` + `description`), `tests/smoke.sh` + `tests/test_assay.py` passing, and `CHANGELOG.md` updated under `[Unreleased]`.
- **Fowler's Golden Rule:** When reality diverges from the prompt, fix the prompt (PRD / spec) before the code.
- **Empirical honesty & zero synthetic data:** Never extrapolate or fabricate token records; explicitly surface `n_timeline`, `n_tokens`, join-confidence tier, and `uncalibrated` status whenever local token telemetry is absent.
- **SI units everywhere:** Use `s`, `min`, `h`, `d`, `tok/s`, `W`, `kWh`, `kB`, `MB` exclusively across code, configs, reports, and UI tables.
- **Branch, commit & merge discipline:** Branch from `master`, record `Model:` trailers on commits/PRs, pass `wp-local` CI on rebased `HEAD`, and integrate via PR (`--rebase`, retaining branches).

---

## Safeguards

- **Must-not:**
  - Never commit private repository names, PR titles/URLs, diff metrics, harness logs, or personal billing records into Damascus or consumer repositories.
  - Never execute network requests (`gh` API calls or remote fetches) during `temper` or `assay estimate`.
  - Never fabricate, simulate, or mock historical token counts or timeline rows (`NFR-3`).
  - Never alter `temper`'s local-only adversarial review panel contract or touch non-Damascus symlinks in `.claude/`.
- **Failure modes considered:**
  - *GitHub rate-limit exhaustion during initial 18-month backfill:* Save per-repo progress/watermarks after each repo and report exact remaining API quota and backoff guidance rather than failing atomically or guessing missing repos.
  - *Sparse token-log join coverage:* Most 18-month historical GitHub PRs predate or lack local harness logs; report `n_timeline` and `n_tokens` separately and label estimates `timeline-only` when `n_tokens` is insufficient rather than silently inventing tokens.
  - *Offline or unauthenticated `gh`:* `assay sync` fails fast with an actionable auth message; `assay estimate` continues working offline against cached `costing.db`.
  - *Stale cache drift:* Surface cache age (`d`) prominently and warn when `costing.db` is stale beyond the configured threshold.
  - *Reasoning-token inflation (extended thinking / local reasoning mode):* Model reasoning-token multipliers explicitly in `pricing.json` so quench wall-clock time (single-stream vs. concurrent `tok/s`, plus reasoning token expansion) is not underestimated.
- **Security / privacy:**
  - Enforce `0600` file permissions on `~/.cache/damascus/costing.db` and `~/.config/damascus/pricing.json`.
  - Hash raw harness session identifiers on ingest and store only aggregate token/timing/repo-linkage metadata — never prompt bodies, secrets, or source file contents.

---

## Open Questions

- [ ] Confirm exact local filesystem paths and formats for your historical Claude Code, Antigravity (AGY), OpenCode, and DGX Spark gateway logs so `harvester_logs.py` targets the exact files present on your machines.
- [ ] Confirm your historical subscription start/end dates and monthly rates (e.g., 2× Claude subscriptions window + Gemini AI subscription) to seed your local `~/.config/damascus/pricing.json` (never committed).

## Assumptions (mark each as confirmed before anvil)

- `[CONFIRMED]` Default initial `assay sync` lookback is `548 d` (~18 months), configurable via `--since` or `--months`.
- `[CONFIRMED]` Default display currency is `USD` (configurable to `EUR` or another ISO currency with a user-editable FX rate in `~/.config/damascus/pricing.json`).
- `[CONFIRMED]` Post-temper estimation writes the full costing report to `specs/NNN-<slug>/cost-estimate.md` and appends a concise summary + link inside `specs/NNN-<slug>/review.md` upon `A++`.
- `[CONFIRMED]` A stale-cache warning triggers when the last successful `assay sync` is older than `7 d` (configurable).
