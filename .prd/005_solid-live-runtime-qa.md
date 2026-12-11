# PRD 005: Undeniably Solid Non-UX Live Runtime QA (`[LIVE]` + `damascus live-check`)

**Status:** Confirmed (ready for anvil)
**Sequence:** 005
**Author:** Damascus Maintainers
**Created:** 2026-12-11

> **Raw Idea:**
> Wave 4: Smithy Upgrade #5 — Undeniably Solid Non-UX Live Runtime QA (`[LIVE]` + `damascus live-check`) on a new branch `feat/solid-live-runtime-qa` created from `origin/master`.
> 1. New mechanized stdlib CLI gate: `scripts/damascus-live-check` (wired as `install.sh live-check` in `install.sh`, bash 3.2 compatible):
>    - Reads a declarative live-probe manifest (e.g. `specs/NNN-<slug>/live-checks.json` or CLI flags `--id`, `--cmd`, `--expect-exit`, `--expect-stdout-regex`, `--forbid-stdout-regex`, `--timeout`) supporting:
>      - Optional ephemeral start/teardown lifecycle (`setup_cmd` / `start_cmd` with readiness probe `ready_cmd` or HTTP/TCP loopback-only readiness check, guaranteed `finally:` process-group termination so zero orphan processes leak).
>      - Mandatory BOTH positive (`happy-path`) and negative (`error/refusal-path`) probes per runtime surface so a stub returning `200 OK` or exit `0` unconditionally fails the gate.
>      - Security hardening matching `tests/test_scripts_security.py`: `shell=False` by default (argv list or `shlex.split`, opt-in `--allow-shell`), loopback-only URL enforcement for HTTP readiness/probes (`127.0.0.1`, `localhost`, `::1`), path containment inside `--repo`, bounded `--timeout`, clean exit codes (`0` all pass, `1` probe failed / missing positive+negative pair / bad manifest).
>      - Writes an auditable JSON evidence report (`--report-out specs/NNN-<slug>/live-qa-report.json`) with command, exit code, duration (`ms` — SI units), positive/negative polarity, and truncated stdout/stderr excerpts.
> 2. Skill & Agent contracts (`<= 260` lines per `SKILL.md`, `<= 150` lines per `agents/*.md`, `model: inherit`):
>    - `skills/anvil/SKILL.md`: Add `[LIVE]` task tag (sibling to `[UX]`): any task introducing or modifying an executable runtime boundary (CLI entrypoint, HTTP/RPC server, daemon/worker, DB migration, container/process wiring) MUST be tagged `[LIVE]` with a real-process/ephemeral-stack smoke probe in its `Gate:`.
>    - `skills/quench/SKILL.md`: Broaden the Playwright section into **Live QA Triggers (`[UX]` Playwright & `[LIVE]` Runtime Probes)**: `[LIVE]` tasks MUST execute `damascus live-check` against the real process/CLI/service (no mock-only substitutes, both positive + negative polarity) and record `live-qa: ok (<N> probes, <report path>)` in `quench-log.md`. If no task is `[LIVE]`/`[UX]`, record skipped explicitly.
>    - `skills/hone/SKILL.md` & `agents/hone-critic.md`: Under `critic-a` (Conformance / Proof Audit), verify every `[LIVE]` task has a passing `live-qa-report.json` covering real runtime wiring (missing or mock-only verification for a runtime boundary = `BLOCKING`).
> 3. Tests, Security Tests, Smoke & Dogfood, Eval Harness, Docs:
>    - `tests/test_live_check.py`, `tests/test_scripts_security.py`, `tests/smoke.sh`, `tests/dogfood_e2e.sh`, `evals/run_eval.py`, `README.md`, `docs/architecture.md`, `docs/reference.md`, `examples/cart-discounts/`, and `CHANGELOG.md` (`## [Unreleased]`), plus Sphinx zero-warning rebuild.

---

## Requirements

### Scope In (User Outcomes & Concrete Examples)
- **Outcome 1 (Mechanized `damascus-live-check` CLI Gate):** Running `./install.sh live-check --manifest specs/NNN-<slug>/live-checks.json --report-out specs/NNN-<slug>/live-qa-report.json` (or CLI flags) executes real-process / ephemeral-stack runtime probes with optional `setup_cmd` / `start_cmd` / `ready_*` / `teardown_cmd`, enforces that every runtime surface has BOTH `positive` (happy-path) and `negative` (error/refusal-path) probes, tears down spawned process groups cleanly in `finally:` with zero orphan processes, and writes an auditable JSON report containing command/URL, exit/HTTP status, duration in `ms` (SI units), polarity, and truncated stdout/stderr excerpts.
- **Outcome 2 (Security Hardening):** `damascus-live-check` runs commands with `shell=False` by default (opt-in `--allow-shell`), rejects non-loopback HTTP/TCP readiness or probe endpoints (allowing only `127.0.0.1`, `localhost`, `::1`), enforces `--repo` path containment for manifests, reports, and probe `cwd`, and enforces bounded `--timeout` (`0 < timeout_s <= 600.0`).
- **Outcome 3 (SPDD `[LIVE]` Contract Across `anvil`, `quench`, `hone`, `hone-critic`):** `anvil` tags runtime-boundary tasks `[LIVE]` with real-process smoke probes in `Gate:`; `quench` broadens Playwright triggers into **Live QA Triggers (`[UX]` Playwright & `[LIVE]` Runtime Probes)**, executes `damascus live-check` for `[LIVE]` tasks, and logs `live-qa: ok (<N> probes, <report path>)` (or explicit skipped) in `quench-log.md`; `hone` and `agents/hone-critic.md` (`critic-a`) flag missing or mock-only runtime-boundary verification without a passing `live-qa-report.json` as `BLOCKING`.
- **Outcome 4 (Verification, Evals & Docs):** `tests/test_live_check.py`, `tests/test_scripts_security.py`, `tests/smoke.sh`, `tests/dogfood_e2e.sh`, and `evals/run_eval.py` (`J_damascus >= 95.00`, target `100.00 / 100.00`) cover the new gate and contract; `README.md`, `docs/architecture.md`, `docs/reference.md`, `examples/cart-discounts/`, and `CHANGELOG.md` (`## [Unreleased]`) are updated and build cleanly under `sphinx-build -W --keep-going -n`.

### Non-Goals (Scope Out)
- Do not replace `[UX]` Playwright browser testing for frontend/UI flows (`[LIVE]` is its non-UX runtime sibling).
- Do not permit remote/non-loopback HTTP targets or third-party external dependencies in `scripts/damascus-live-check` (stdlib Python 3.9+ only).
- Do not modify `vendor/` submodules or break bash 3.2 compatibility in `install.sh`.

### Non-Functional
- **NFR-1 (Prompt line budgets):** Every `skills/<stage>/SKILL.md` stays `<= 260` lines; every `agents/*.md` stays `<= 150` lines with `model: inherit`.
- **NFR-2 (Stdlib & bash 3.2 portability):** `scripts/damascus-live-check` uses Python 3.9+ standard library only; `install.sh` remains bash 3.2 compatible and passes `bash -n` and `shellcheck`.
- **NFR-3 (SI units & empirical integrity):** Report durations exclusively in `ms` (SI); zero synthetic/mocked live-QA claims; `J_damascus >= 95.00` (`100.00 / 100.00`), `check_control_plane_decay.py` 0 broken refs, Sphinx 0 warnings, and `wp-local: gate ALLOW`.

---

## Entities

| Name | Description | Key fields |
|------|-------------|------------|
| LiveCheckManifest | Declarative JSON manifest of runtime surfaces, lifecycle commands, and probes | `surface`, `setup_cmd`, `start_cmd`, `ready_cmd`, `ready_url`, `ready_tcp`, `teardown_cmd`, `timeout_s`, `probes`, `surfaces` |
| LiveProbe | Individual positive or negative probe specification | `id`, `surface`, `polarity`, `cmd`, `url`, `method`, `body`, `expect_exit`, `expect_status`, `expect_stdout_regex`, `forbid_stdout_regex`, `timeout_s`, `cwd` |
| LiveQAReport | Auditable JSON evidence artifact emitted by `damascus-live-check` | `all_passed`, `surface_coverage_ok`, `surfaces`, `total`, `passed_count`, `failed_count`, `duration_ms`, `results` |

---

## Approach

Implement `scripts/damascus-live-check` as a self-contained stdlib CLI using `subprocess.Popen(..., start_new_session=True)` and `os.killpg` inside `finally:` for orphan-free ephemeral process-group management, strict `shlex`/argv `shell=False` command parsing, `urllib.parse` loopback-only URL/TCP checks, and `Path.resolve().relative_to(repo_root)` containment. Wire `live-check` into `install.sh`, encode `[LIVE]` consistently across `anvil`, `quench`, `hone`, and `hone-critic.md` within prompt budgets, and enforce both behavioral and security invariants through `unittest`, `smoke.sh`, `dogfood_e2e.sh`, `evals/run_eval.py`, and Sphinx docs.

---

## Structure

```
scripts/damascus-live-check        # new stdlib live runtime probe gate
install.sh                         # wire live-check subcommand & help
skills/anvil/SKILL.md              # [LIVE] task tag contract
skills/quench/SKILL.md             # Live QA Triggers ([UX] Playwright & [LIVE] Runtime Probes)
skills/hone/SKILL.md               # critic-a [LIVE] live-qa-report.json audit
agents/hone-critic.md              # critic-a [LIVE] BLOCKING audit rule
tests/test_live_check.py           # unit & process-cleanup tests
tests/test_scripts_security.py     # security tests for damascus-live-check
tests/smoke.sh                     # smoke check for install.sh live-check
tests/dogfood_e2e.sh               # dogfood live-check positive+negative + refusal
evals/run_eval.py                  # J_damascus live-check + [LIVE] checks
README.md                          # CLI table & pipeline summary
docs/architecture.md               # pipeline diagrams/prose sync
docs/reference.md                  # live-check CLI & manifest reference
examples/cart-discounts/           # [LIVE] marker/note alignment
CHANGELOG.md                       # [Unreleased] entries
```

---

## Operations

| Operation | Input | Output | Notes |
|-----------|-------|--------|-------|
| `damascus live-check --manifest ...` | JSON manifest + `--repo` + `--report-out` | JSON report + exit `0`/`1` | Runs optional lifecycle + mandatory positive/negative probes per surface |
| `damascus live-check --id ... --cmd ...` | CLI probe flags (+ optional `--neg-cmd`) | JSON report + exit `0`/`1` | Rejects single-polarity invocation with exit `1` |
| `Live QA Triggers` (`quench`) | `[LIVE]` tasks in `tasks.md` | `live-qa-report.json` + `quench-log.md` entry | `live-qa: ok (<N> probes, <report path>)` or explicit skipped |
| `critic-a` audit (`hone`) | Diff + `tasks.md` + `live-qa-report.json` | `BLOCKING` if runtime boundary lacks live proof | Covers CLI, HTTP/RPC, daemon, DB migration, process wiring |

---

## Norms

- Bash 3.2 compatibility in `install.sh`; pass `bash -n` and `shellcheck`.
- Python 3.9+ stdlib only in `scripts/damascus-live-check` and `tests/`; pass `py_compile` and `unittest`.
- Strict line-count limits: `skills/*/SKILL.md <= 260`, `agents/*.md <= 150`.
- Sphinx docs build with `-W --keep-going -n` (zero warnings).
- Local Woodpecker CI (`wp-local run --sync .` -> `wp-local: gate ALLOW`).

---

## Safeguards

- Must-not (INV-001): A stub unconditionally returning `200 OK` or exit `0` must never pass `damascus live-check` (mandatory positive + negative probe polarity per surface).
- Must-not (INV-002): Spawned `start_cmd` process groups must never leak orphan child processes after probe pass, failure, or timeout (`finally:` `killpg` termination).
- Must-not (INV-003): Untrusted manifests or CLI flags must never execute shell injection (`shell=False` default), reach non-loopback hosts, or read/write paths escaping `--repo`.
- Must-not (INV-004): No skill prompt may exceed 260 lines or agent prompt exceed 150 lines.
- Failure modes considered: hung probes/servers (`--timeout` enforcement), premature server crash before readiness, symlink traversal escaping `--repo`, missing negative probes.
- Security/privacy: loopback-only HTTP/TCP validation (`127.0.0.1`, `localhost`, `::1`), `shell=False` default, path containment inside `--repo`, bounded timeout.
- Formal verification: none (lifecycle teardown, polarity pairing, and security guards verified empirically via real subprocess/socket tests and `test_scripts_security.py`).

---

## Open Questions

- None (all requirements specified in Wave 4 brief).

## Assumptions (mark each as confirmed before anvil)

- Confirmed: `specs/005-solid-live-runtime-qa/` is the sequential SPDD ID after `004-optional-formal-verification-choice`.
