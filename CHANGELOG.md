# Changelog

## [Unreleased]

### Added

- Publish Wave 3 Georgian (`ka`, Mkhedruli) *Damascus User Manual* `v0.0.1` native PDF 1.4 edition (`docs/assets/damascus-user-manual-v0.0.1-ka.pdf`) and link all 11 editions under `# Damascus` in `README.md`.
- Publish Wave 2 *Damascus User Manual* `v0.0.1` native PDF 1.4 editions for French (`docs/assets/damascus-user-manual-v0.0.1-fr.pdf`), Brazilian Portuguese (`docs/assets/damascus-user-manual-v0.0.1-pt.pdf`), Russian (`docs/assets/damascus-user-manual-v0.0.1-ru.pdf`), Hindi (`docs/assets/damascus-user-manual-v0.0.1-hi.pdf`), and Arabic RTL (`docs/assets/damascus-user-manual-v0.0.1-ar.pdf`), and link all 10 editions under `# Damascus` in `README.md`.
- Publish *The Damascus User Manual* `v0.0.1` PDF editions across five languages (`docs/assets/damascus-user-manual-v0.0.1-en.pdf` EN, `docs/assets/damascus-user-manual-v0.0.1-de.pdf` DE, `docs/assets/damascus-user-manual-v0.0.1-ja.pdf` JA, `docs/assets/damascus-user-manual-v0.0.1-es.pdf` ES, and `docs/assets/damascus-user-manual-v0.0.1-zh.pdf` ZH) and link them under the project title in `README.md`.

### Fixed

- Rebuild all five `v0.0.1` user manual PDF editions as native LuaLaTeX PDF 1.4 (`%PDF-1.4`, uncompressed object streams `/ObjStm=False`, explicit `\pagecolor{white}`, `\AtBeginDocument{\color{damInk}}`) to fix PDF.js white-on-white rendering while preserving intact `ToUnicode` CMaps and selectable Unicode text; tighten Appendix A spacing in DE and JA so Appendix A fits on 1 page across all five editions (DE: 60 → 59 pages, JA: 62 → 61 pages).

## [0.2.0] - 2026-12-11

### Added

- Add `damascus live-check` (`scripts/damascus-live-check`, wired via `install.sh live-check`) for mechanized non-UX live runtime QA: supports declarative manifests (`specs/NNN-<slug>/live-checks.json`) and CLI probe flags, optional `setup_cmd`/`start_cmd`/`ready_cmd`/loopback `ready_url`/`ready_tcp`/`teardown_cmd` with guaranteed `finally:` process-group termination (zero orphan processes), mandatory positive (`happy-path`) and negative (`error/refusal-path`) probes per runtime surface, `shell=False` default, loopback-only URL/TCP enforcement, `--repo` path containment, bounded timeouts, and auditable JSON reports (`live-qa-report.json` with SI `duration_ms`), plus unit/security/smoke/dogfood/eval coverage (`tests/test_live_check.py`, `tests/test_scripts_security.py`, `tests/smoke.sh`, `tests/dogfood_e2e.sh`, `evals/run_eval.py`) and docs (`README.md`, `docs/architecture.md`, `docs/reference.md`) ([#56](https://github.com/forkrul/damascus_development/pull/56))
- Add explicit opt-in formal verification (`none (default) | TLA+/TLC | Lean 4 | Z3/Alloy`) across the SPDD pipeline: `forge` elicitation and `## Safeguards` recording, `anvil` propagation into `plan.md` (`Norms`/`Safeguards`) and `[HARD]` tasks, `temper` (`critic-b` criteria verification and `Needs your call` gate for unrecorded concurrency/protocol choices), `quench`'s 3rd opt-in `[HARD]` mode (Bounded Formal Model Check with explicit `formal:` lines in `quench-log.md`), `smithy` gate surfacing, unit/eval coverage (`tests/test_formal_verification_contract.py`, `evals/run_eval.py`), and `.damascus/addenda/{temper,quench}.md` TLA+/Lean 4 recipe in `docs/reference.md` (with `README.md` and `docs/architecture.md` synced) ([#55](https://github.com/forkrul/damascus_development/pull/55))
- Add verification vs. rework churn telemetry to `assay`: `costing.db` `SCHEMA_VERSION = "2"` idempotent `ALTER TABLE` migration (`db.py`), factual `specs/NNN-<slug>/` trail parser (`md_parser.py`), evidence-only SPDD stage attribution in `harvester_logs.py` (`planning`, `temper`, `quench`, `hone`, `unknown` without storing prompts), GitHub `code-review.md`/`smithy-log.md` blob harvesting (`harvester_gh.py`), offline `assay churn` subcommand (`estimator.py`, `assay_cli.py`), unit + BDD tests (`tests/test_assay_churn.py`, `tests/test_assay_bdd.py`), and docs (`skills/assay/SKILL.md`, `README.md`, `docs/reference.md`) ([#54](https://github.com/forkrul/damascus_development/pull/54))
- Add seeded fake-green / tautological-test defect case (`hone-03-fake-green-tests`) to `evals/corpus/seeded_cases.json`, dual-trace test-integrity protocol checks to `evals/run_eval.py`, and regression unit tests in `tests/test_hone_eval_protocol.py` ([#53](https://github.com/forkrul/damascus_development/pull/53))
- Add optional `assay` skill (`prd-cost-estimate` alias) with zero-dependency Python stdlib scripts (`db.py`, `md_parser.py`, `harvester_gh.py`, `harvester_logs.py`, `estimator.py`, `pricing.py`, `assay_cli.py`) for offline PRD/spec timeline & 3-lens cost estimation (API, date-ranged subscriptions, and local hardware), configured per user via XDG cache/config (`default_org: null`) ([#52](https://github.com/forkrul/damascus_development/pull/52))
- Add silent-by-default `--if-configured` `assay` hook in `temper` (`--write-report --append-review`) and `cost-estimate.md` handoff summary in `smithy` (no-op unless user configured `pricing.json` or `costing.db`) ([#52](https://github.com/forkrul/damascus_development/pull/52))
- Add stdlib BDD runner (`tests/test_assay_bdd.py` + `tests/features/costing-estimate.feature`), unit/CLI test suite (`tests/test_assay_*.py`), and `unit` CI workflow job in `.github/workflows/ci.yml` ([#52](https://github.com/forkrul/damascus_development/pull/52))
- Add verified Feature & Reality Audit Atlas under `atlas-damascus/` (`4` domain clusters, `20` items, `atlas.md`, self-contained `atlas.html`, and `live-api-surface.md`) ([#50](https://github.com/forkrul/damascus_development/pull/50))
- Add `smithy --auto-after-temper` (hands-free `quench → hone` execution after `temper` A++ signoff, still halting on Golden Rule ambiguity, drift, stall, or `hone` lap-3 escalation), a 3-strike stall circuit-breaker in `smithy`, and a pre-drafting `Recon & Baseline` step in `anvil` ([#48](https://github.com/forkrul/damascus_development/pull/48))
- Add local Woodpecker CI pipelines (`.woodpecker/ci.yml`, `.woodpecker/security.yml`, `.woodpecker/run-ci.sh`) and `.gitleaks.toml` for containerized `wp-local` verification ([#47](https://github.com/forkrul/damascus_development/pull/47))
- Add the 5-stage Damascus SPDD pipeline blueprint diagram (`docs/assets/pipeline-map.png`) to `README.md` ([#46](https://github.com/forkrul/damascus_development/pull/46))
- Add `AGENTS.md` as the canonical vendor-neutral project guide (with `CLAUDE.md` importing `@AGENTS.md`), and move release and vendor-submodule maintenance rituals to `docs/maintaining.md` ([#45](https://github.com/forkrul/damascus_development/pull/45))
- Add `damascus hook-guard` (`scripts/damascus-hook-guard`), an opt-in `PreToolUse` hook blocking edits to `vendor/damascus/` and Amber-locked test files, plus consumer hook/policy templates in `docs/reference.md` and a consumer `AGENTS.md` snippet in `README.md` ([#45](https://github.com/forkrul/damascus_development/pull/45))
- Add `SECURITY.md`, `.github/CODEOWNERS`, and stdlib-only script security unit tests (`tests/test_scripts_security.py`) run in CI ([#45](https://github.com/forkrul/damascus_development/pull/45))

### Changed

- Add `[LIVE]` task tag (sibling to `[UX]`) in `skills/anvil/SKILL.md`, broaden `skills/quench/SKILL.md` to **Live QA Triggers (`[UX]` Playwright & `[LIVE]` Runtime Probes)** requiring `damascus live-check` and explicit `live-qa:` logging in `quench-log.md`, and enforce `critic-a` verification of `live-qa-report.json` for runtime boundaries (`BLOCKING` if missing or mock-only) in `skills/hone/SKILL.md` and `agents/hone-critic.md` (with `examples/cart-discounts/` T004 tagged `[LIVE]`) ([#56](https://github.com/forkrul/damascus_development/pull/56))
- Upgrade `hone` conformance (`critic-a`), `agents/hone-critic.md`, and `agents/review-judge.md` to require dual `FR/INV → prod file:line + falsifying test assertion file:line` traces auditing test integrity itself, classify fake-green tests (mocked-out SUT, assertion-free/tautological tests, weakened/skipped `INV-NNN` property tests, and existence-only E2E checks) as `BLOCKING` with concrete repros, discard opinions missing the dual-trace artifact, and sync `examples/cart-discounts/` `code-review.md`, `README.md`, `docs/architecture.md`, and `docs/reference.md` ([#53](https://github.com/forkrul/damascus_development/pull/53))
- Remove redundant `hero.png` banner and left-to-right stage caption from `README.md` (now superseded by `docs/assets/pipeline-map.png`) ([#51](https://github.com/forkrul/damascus_development/pull/51))
- Sync Sphinx `docs/` (`index.md`, `architecture.md`, `reference.md`, `maintaining.md`, `assets/README.md`) and `README.md` with `pipeline-map.png`, local Woodpecker CI, `--auto-after-temper`, stall guard, `anvil` Recon & Baseline, `[P]` pre-flight disjointness checks, and `atlas-damascus/` ([#50](https://github.com/forkrul/damascus_development/pull/50))
- Bump vendored submodules to `obra/superpowers` `v7.0.2` and `github/spec-kit` `v1.5.0` ([#49](https://github.com/forkrul/damascus_development/pull/49))
- Tighten `[P]` shared-file disjointness rules across `anvil` (explicit full file lists, forbidding `[P]` on shared hubs) and `quench` (pre-flight disjointness check and sequential fallback on undeclared overlap) ([#48](https://github.com/forkrul/damascus_development/pull/48))
- Close the SPDD bidirectional loop: add a brownfield codebase/prior-spec scan, explicit `Non-Goals (Scope Out)`, and exploratory/visual exclusions to `forge`, and sync behavior-preserving refactors back into `plan.md` in `quench`, `hone`, and `smithy`'s finish step ([#45](https://github.com/forkrul/damascus_development/pull/45))
- Scope `install.sh` alias symlinks to `.claude/skills/` only (omitting duplicate aliases in `.agents/skills/` and `.gemini/skills/`), and extend `prune` and `--verify` across all active harnesses ([#45](https://github.com/forkrul/damascus_development/pull/45))
- Tighten `damascus revert-proof` to execute `test_cmd` with `shell=False` by default (opt-in `--allow-shell`), validate production paths stay inside the worktree, and disable repo-controlled git hooks and `fsmonitor` ([#45](https://github.com/forkrul/damascus_development/pull/45))
- Harden `damascus agent-run`: enforce `http`/`https` schemes, restrict repo-local `.damascus/models.conf` `LOCAL_OPENAI_URL` to loopback unless `--allow-remote` is passed, never forward `OPENAI_API_KEY` to repo-configured URLs, block cross-origin redirects, pipe `gemini` prompts over `stdin`, and run `claude`/`codex` critic and judge roles read-only ([#45](https://github.com/forkrul/damascus_development/pull/45))
- Scope multi-agent security hygiene to where it applies: untrusted-data boundaries in `temper-critic`, `hone-critic`, `review-judge`, `temper`, and `hone`; local-only/no-network/no-secrets Bash repro rules in `hone-critic`; diff-triggered AI-coding checks in `hone`'s security lens; secret/PII/size hygiene + `Needs your call` review for `.damascus/experience.md`; and CI-provider-agnostic checks in `quench`/`hone` (never assuming GitHub Actions) ([#45](https://github.com/forkrul/damascus_development/pull/45))
- Harden `damascus upgrade-consumers` to skip symlinked `vendor/damascus/install.sh` targets resolving outside the consumer repo unless `--allow-external-installer` is passed ([#45](https://github.com/forkrul/damascus_development/pull/45))
- Harden this repo's existing `.github/workflows/` files (SHA-pinned checkout, `permissions: contents: read`, `BASE_REF` via `env`) and credit Wei Zhang & Jessie Jie Xia alongside Martin Fowler for SPDD ([#45](https://github.com/forkrul/damascus_development/pull/45))

### Fixed

- Fix `forge`'s internal contradiction on `FR-` numbering in PRDs, `quench`'s traceability grep matching prefix IDs (`-Fw`), `review-judge`'s hardcoded `.claude/skills/` path, `evals/run_eval.py` not asserting the reverted-state `INCONCLUSIVE` revert-proof case, and `damascus bdd-check` accepting comment/string-only references as bindings ([#45](https://github.com/forkrul/damascus_development/pull/45))
- Remove leaked hardware-domain SI-unit checklist lines from generic quench agents, fix `mapped_column(nullable=False)` and deprecated `HTTP_422_UNPROCESSABLE_ENTITY` in `fastapi-implementer.md`, and fix `references/spdd-and-requirements-engineering.md`'s SPDD citation and `O = Operations` definition ([#45](https://github.com/forkrul/damascus_development/pull/45))

## [0.1.3] - 2026-10-23

### Added

- Add an experience ledger, `.damascus/experience.md`: smithy's finish step records at most one lesson per feature with its stage, cue, evidence from the trail and confidence, and refuses one without them; each stage applies the entries tagged for it whose cue matches, and temper and hone pass the lesson to critics without its evidence. The worked example records its hone ownership finding as an anvil lesson, and the `FINISH:` line names the entry ([#38](https://github.com/forkrul/damascus_development/pull/38))

### Fixed

- Keep temper's and hone's round bundles blind after a round that changed nothing: leave the diff out (hone: say nothing about fix commits) instead of writing "no edits", which tells a critic the last round was clean and this round is the confirmation pass; leave out triplet lines that name a round or rating; and word the red-team framing without reference to an earlier review ([#37](https://github.com/forkrul/damascus_development/pull/37))

## [0.1.2] - 2026-10-17

### Changed

- Pack hone's review into units of consecutive tasks up to ~400 changed lines instead of one unit per task, and after round 1 re-review only units not yet done: a unit is done after two consecutive clean reviews, and a fix re-opens every unit whose files it touches. Each round still logs a feature `- Rating:` line (the lowest unit rating), which smithy reads; the worked example's `code-review.md` shows the units ([#35](https://github.com/forkrul/damascus_development/pull/35))
- Drop "Don't do this" items and sentences that restate a rule already given in its own section of the same skill (forge, anvil, temper, quench, hone), and merge temper's and hone's Convergence Rule and Iteration Cap sections. No rule is removed; hone is back within the 260-line prompt budget, so `./install.sh eval` scores 100 ([#31](https://github.com/forkrul/damascus_development/pull/31))

### Added

- Add `--runs N` and `--critic-timeout` to `./install.sh eval --live-llm`: repeat the corpus and report recall per run, its mean and range, clean-control findings per run and how often each defect was found; and give slow backends more than the fixed 170 s per critic call ([#34](https://github.com/forkrul/damascus_development/pull/34))
- Document the scorer-tuning rule in `evals/program.md`: diagnosis terms added after reading replies come from a backend other than the one being reported, and the reported run uses a frozen scorer ([#34](https://github.com/forkrul/damascus_development/pull/34))
- Add read-only review agents `temper-critic` (Read, Glob, Grep), `hone-critic` (plus Bash, for repros run in a throwaway worktree) and `review-judge`. Temper and hone now write each round's inputs to a bundle file and dispatch these agents on it, so critics can't edit the work under review and stay blind to earlier rounds and ratings. `tools:` is enforced only by harnesses that honour it; elsewhere the agents' no-edit rule still binds ([#33](https://github.com/forkrul/damascus_development/pull/33))

### Fixed

- Stop `install.sh` looping forever when a link target and its directory share no root (e.g. two drives under Git Bash): `relpath` now fails, and the link is skipped with an error and counted as a problem ([#32](https://github.com/forkrul/damascus_development/pull/32))
- Check install.sh's skill lists in CI with an in-process loop instead of `printf | grep -q`, which can die of SIGPIPE once `pipefail` is on ([#32](https://github.com/forkrul/damascus_development/pull/32))

## [0.1.1] - 2026-10-17

### Changed

- Rewrite the README around a quick start: the real clone URL, how to start a feature with smithy, red-amber-green next to the gates it belongs to, a table of the `damascus` commands, and a `vX.Y.Z` upgrade example instead of a release that doesn't exist ([#28](https://github.com/forkrul/damascus_development/pull/28))
- Mark `docs/production-readiness.md` as a record of the original plan, with `master` protected by a repository ruleset, and describe the docs as harness-agnostic rather than Claude Code-only ([#28](https://github.com/forkrul/damascus_development/pull/28))

### Added

- Add `docs/reference.md`, a configuration and CLI reference written from the code: model routing through `.damascus/models.conf` and `DAMASCUS_*` variables, every gate's flags, exit codes and file formats, stage addenda, and the evaluation harness with the live critic benchmark ([#28](https://github.com/forkrul/damascus_development/pull/28))
- Add `evals/run_eval.py --check-corpus`, run in CI, which fails when echoing the prompt earns credit, when a defect is not matched by its own description or is matched by a sibling's, or when a NIT counts as BLOCKING ([#27](https://github.com/forkrul/damascus_development/pull/27))

### Fixed

- Make `upgrade-consumers` run each repo's own `vendor/damascus/install.sh`, so its links keep pointing at its pinned submodule instead of the checkout running the command; skip a repo without one unless `--link-to-this-checkout` is given, and exit 1 when an install or verify fails ([#29](https://github.com/forkrul/damascus_development/pull/29))
- Cap a review round at B+ in the eval's reference adjudicator at under 25 % overlap, as the temper and hone skills specify, instead of 20 % ([#29](https://github.com/forkrul/damascus_development/pull/29))
- Stop `damascus agent-run` from falling back to a hardcoded Ollama model name; with no model pulled, configured or in `OLLAMA_MODEL`, it now says so and exits 1 ([#29](https://github.com/forkrul/damascus_development/pull/29))
- Correct the `test-lock` manifest name in its docstring to `.damascus/locks/amber-tests.sha256.json` ([#29](https://github.com/forkrul/damascus_development/pull/29))
- Fix the README's install and upgrade snippets, which committed whatever `master` was instead of the pinned tag: initialise damascus's submodules from inside `vendor/damascus` rather than from the repo root ([#28](https://github.com/forkrul/damascus_development/pull/28))
- Make `./install.sh eval --live-llm` measure something: a seeded defect now counts only when a `[BLOCKING]` finding names it and diagnoses it in words absent from the prompt. Before, any keyword anywhere in the reply counted, and echoing the prompt scored 12/12. The clean control is now scored for false positives, the echo baseline is reported, and every prompt and raw reply is saved under `.damascus/eval-runs/`. The corpus `keywords` field becomes `anchors` + `diagnosis` (corpus 0.3.0) ([#27](https://github.com/forkrul/damascus_development/pull/27))
- Fix the clean control's FR-001, which did not say how to round, so INV-001 failed for sub-cent subtotals; it now rounds down ([#27](https://github.com/forkrul/damascus_development/pull/27))

## [0.1.0] - 2026-10-16

_Initial release._

### Added

- Add the five SPDD stage skills `forge`, `anvil`, `temper`, `quench` and `hone`, and the `smithy` orchestrator that resumes any feature from its disk artifacts ([#1](https://github.com/forkrul/damascus_development/pull/1))
- Add `install.sh` to symlink the skills, aliases, agents and KEEP-class superpowers skills into a consumer's `.claude/` with relative links ([#1](https://github.com/forkrul/damascus_development/pull/1), [#3](https://github.com/forkrul/damascus_development/pull/3))
- Support stock macOS bash 3.2 in `install.sh` ([#3](https://github.com/forkrul/damascus_development/pull/3))
- Add `--verify`, `--dry-run` and `--uninstall` to `install.sh`, which touches only links it owns and exits non-zero when a link cannot be placed ([#3](https://github.com/forkrul/damascus_development/pull/3), [#19](https://github.com/forkrul/damascus_development/pull/19))
- Vendor `obra/superpowers` 7.0.0 and `github/spec-kit` 1.2.0 as submodules pinned to upstream tags ([#18](https://github.com/forkrul/damascus_development/pull/18), [#26](https://github.com/forkrul/damascus_development/pull/26)) ([`e17bbff`](https://github.com/forkrul/damascus_development/commit/e17bbff))
- Add the DENY / KEEP / CONDITIONAL policy that keeps seven superpowers skills out of the install, including the transcript analyser `diagnosing-superpowers` ([#1](https://github.com/forkrul/damascus_development/pull/1), [#26](https://github.com/forkrul/damascus_development/pull/26)) ([`e17bbff`](https://github.com/forkrul/damascus_development/commit/e17bbff))
- Add the quench dispatch agents `bdd-scenario-writer`, `tdd-test-generator`, `playwright-e2e-tester`, `fastapi-implementer` and `labcoat` ([#1](https://github.com/forkrul/damascus_development/pull/1)) ([`cc17dc9`](https://github.com/forkrul/damascus_development/commit/cc17dc9))
- Add the aliases `prd-authoring`, `speckit-decomposition`, `adversarial-review-loop`, `bdd-tdd-execution`, `code-review-loop` and `spdd-pipeline` ([#1](https://github.com/forkrul/damascus_development/pull/1)) ([`cc17dc9`](https://github.com/forkrul/damascus_development/commit/cc17dc9))
- Add red-amber-green to quench: tests freeze at amber, then mutation, static, traceability and stable-green gates ([`cc17dc9`](https://github.com/forkrul/damascus_development/commit/cc17dc9))
- Add temper's mandatory critic procedures and overlap signal; A++ takes two consecutive clean rounds ([`cc17dc9`](https://github.com/forkrul/damascus_development/commit/cc17dc9))
- Add hone, which reviews the diff in units of at most 400 lines and shows every fix failing without itself ([#12](https://github.com/forkrul/damascus_development/pull/12)) ([`cc17dc9`](https://github.com/forkrul/damascus_development/commit/cc17dc9))
- Add smithy's finish step, which updates README and CHANGELOG, runs Atlas when installed and logs `FINISH:` ([`ebfc01e`](https://github.com/forkrul/damascus_development/commit/ebfc01e))
- Add stopping rules for long runs: keep going between gates; stop at a gate, a refusal or before anything destructive ([#22](https://github.com/forkrul/damascus_development/pull/22))
- Lead every gate message with a "Needs your call" block ([#22](https://github.com/forkrul/damascus_development/pull/22))
- Require a repro or an implementer's question on blocking findings, and add the `UNCONFIRMED` finding class ([#22](https://github.com/forkrul/damascus_development/pull/22))
- Run quench's `[P]` tasks in parallel git worktrees and merge them one at a time ([#22](https://github.com/forkrul/damascus_development/pull/22))
- Add `examples/cart-discounts/`, one feature's artifact trail through all five gates ([`e17bbff`](https://github.com/forkrul/damascus_development/commit/e17bbff))
- Add `damascus agent-run`, a stdlib-only runner that sends a critic, judge or implementer prompt to a local OpenAI-compatible server (llama.cpp, vLLM, LM Studio, SGLang, LocalAI), Ollama or an agent CLI (`claude`, `gemini`, `codex`, `opencode`, `llm`), with `--probe`, `.damascus/models.conf` routing and model/provider self-identification stripped for blind judging ([#24](https://github.com/forkrul/damascus_development/pull/24))
- Add mechanized gates as `install.sh` subcommands: `revert-proof` (each fix reverted in an isolated worktree must turn its test RED, not GREEN or INCONCLUSIVE), `proof-coverage` (every changed production file has such a proof), `test-lock` (amber tests frozen by SHA-256, verified at green) and `bdd-check` (every `.feature` file is bound to a step runner) ([#24](https://github.com/forkrul/damascus_development/pull/24))
- Add `install.sh upgrade-consumers` to inspect or upgrade downstream repos' damascus installs, skipping read-only mounts ([#24](https://github.com/forkrul/damascus_development/pull/24))
- Add `./install.sh eval` (`evals/run_eval.py`), a scored harness over the smoke test, the mechanized gates, skill invariants and a prompt-size budget, with a seeded-defect corpus and an autoresearch-style `evals/program.md` ([#24](https://github.com/forkrul/damascus_development/pull/24))
- Add `--all-harnesses` to also link skills and agents into `.agents/` and `.gemini/` (linked automatically when those directories exist), and `--print-root` ([#24](https://github.com/forkrul/damascus_development/pull/24))
- Add `.damascus/addenda/<stage>.md` hooks so a host repo can add domain checks or a fourth critic lens to any stage without forking it ([#24](https://github.com/forkrul/damascus_development/pull/24))
- Add `[DELTA]` / `[INVARIANT]` requirement tags and `INV-NNN` safeguards to anvil, a vacuity check for every SC in temper's testability lens, and a one-round M0 micro-temper for localized spec changes (`SCR-NNN`) ([#24](https://github.com/forkrul/damascus_development/pull/24))
- Cap a review round at B+ for low overlap only when at least four distinct blocking findings were raised and under 25 % of them by two or more critics, so disjoint nits can no longer block convergence ([#24](https://github.com/forkrul/damascus_development/pull/24))
- Keep critics blind to the round number and prior grade, pass only the previous round's diff after round 1, and rotate a critic on the A+ → A++ confirmation round ([#24](https://github.com/forkrul/damascus_development/pull/24))
- Add a bounded autoresearch keep/revert loop to quench for `[HARD]` tasks with a quantitative target ([#24](https://github.com/forkrul/damascus_development/pull/24))
- Switch the dispatch agents to `model: inherit`, cut each to at most 150 lines, and teach Pydantic v2, SQLAlchemy 2.0, timezone-aware UTC and property-based tests for `INV-NNN` safeguards ([#24](https://github.com/forkrul/damascus_development/pull/24))
- Add `references/`, the research notes behind these changes, and `tests/dogfood_e2e.sh`, an end-to-end run of every gate on a throwaway project ([#24](https://github.com/forkrul/damascus_development/pull/24))
- Document the pipeline in a Sphinx site with mermaid architecture diagrams, generated from the shipped files ([#23](https://github.com/forkrul/damascus_development/pull/23))
- Document install, upgrades, pins and the superpowers policy in the README ([#1](https://github.com/forkrul/damascus_development/pull/1)) ([`e17bbff`](https://github.com/forkrul/damascus_development/commit/e17bbff))
- Document the single-founder production-readiness plan ([#3](https://github.com/forkrul/damascus_development/pull/3))
- License the project under MIT; vendored submodules keep their upstream licenses ([#3](https://github.com/forkrul/damascus_development/pull/3))

[Unreleased]: https://github.com/forkrul/damascus_development/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/forkrul/damascus_development/releases/tag/v0.2.0
[0.1.3]: https://github.com/forkrul/damascus_development/releases/tag/v0.1.3
[0.1.2]: https://github.com/forkrul/damascus_development/releases/tag/v0.1.2
[0.1.1]: https://github.com/forkrul/damascus_development/releases/tag/v0.1.1
[0.1.0]: https://github.com/forkrul/damascus_development/releases/tag/v0.1.0
