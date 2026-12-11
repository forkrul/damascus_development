#!/usr/bin/env python3
"""Unified CLI entrypoint for Damascus assay (sync, status, pricing, estimate)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import db
import estimator
import harvester_gh
import harvester_logs
import pricing

_REVIEW_START = "<!-- assay:cost-estimate:start -->"
_REVIEW_END = "<!-- assay:cost-estimate:end -->"


def _fmt_num(val: float | None, suffix: str = "", prefix: str = "") -> str:
    if val is None:
        return "N/A"
    return f"{prefix}{val:,.2f}{suffix}"


def is_user_configured(db_path: str | None = None, pricing_path: str | None = None) -> bool:
    """Return True only when the user has initialized costing.db or pricing.json."""
    return db.resolve_cache_db_path(db_path).is_file() or pricing.resolve_pricing_path(pricing_path).is_file()


def _render_status_text(st: dict[str, Any]) -> str:
    lines = [
        f"Assay Status: {st['status']}",
        f"DB Path: {st['db_path']} (exists={st['db_exists']}, size={st['db_size_kb']} kB)",
        f"Cache Age: {st['cache_age_d']} d (stale_warning={st['stale_warning']})"
        if st["cache_age_d"] is not None
        else "Cache Age: N/A (not synced)",
        f"Repos: {st['repo_count']} | Timeline PRs (n_timeline): {st['n_timeline']} | Token-verified PRs (n_tokens): {st['n_tokens']}",
        f"Token Sessions by Harness: {json.dumps(st['n_tokens_by_harness'], sort_keys=True)}",
        f"Active Subscriptions: {len(st['active_subscriptions'])}",
    ]
    for w in st["permission_warnings"]:
        lines.append(f"WARNING: {w}")
    return "\n".join(lines) + "\n"


def _render_pricing_text(cfg: dict[str, Any], warnings: list[str]) -> str:
    lines = [
        f"Currency: {cfg.get('display_currency', 'USD')} (fx={cfg.get('fx_rate_from_usd', 1.0)})",
        f"Stale Threshold: {cfg.get('stale_cache_days', 7)} d",
        f"Stage Split: {json.dumps(cfg.get('stage_split', {}))}",
        f"Default Models: {json.dumps(cfg.get('default_models', {}))}",
        f"Configured Models: {len(cfg.get('models', []))}",
        f"Subscription Windows: {len(cfg.get('subscription_windows', []))}",
        f"Hardware Profiles: {len(cfg.get('hardware_profiles', []))}",
    ]
    for w in warnings:
        lines.append(f"WARNING: {w}")
    return "\n".join(lines) + "\n"


def _render_estimate_markdown(payload: dict[str, Any]) -> str:
    cur = payload["display_currency"]
    lines = [
        f"# Cost & Timeline Estimate — `{payload['target_path']}`",
        "",
        f"- **Status:** `{payload['status']}`",
        f"- **Cohort Sizes:** `n_timeline = {payload['n_timeline']}`, `n_tokens = {payload['n_tokens']}`",
        f"- **Cache Age:** `{payload['cache_age_d']} d`"
        if payload["cache_age_d"] is not None
        else "- **Cache Age:** `N/A`",
        f"- **Display Currency:** `{cur}`",
    ]
    if payload.get("generated_at"):
        lines.append(f"- **Generated At:** `{payload['generated_at']}`")
    if payload["warnings"]:
        lines.append("")
        lines.append("### Warnings")
        for w in payload["warnings"]:
            lines.append(f"- {w}")

    cv = payload["complexity_vector"]
    lines.extend(
        [
            "",
            "## Complexity Vector",
            f"- `source_type`: `{cv.get('source_type')}` | `has_triplet`: `{cv.get('has_triplet')}` | `spec_words`: `{cv.get('spec_words')}`",
            f"- `fr_count`: `{cv.get('fr_count')}` | `nfr_count`: `{cv.get('nfr_count')}` | `entity_count`: `{cv.get('entity_count')}` | `operation_count`: `{cv.get('operation_count')}`",
            f"- `task_count`: `{cv.get('task_count')}` | `parallel_task_ratio`: `{cv.get('parallel_task_ratio')}` | `ux_task_count`: `{cv.get('ux_task_count')}` | `file_touch_count`: `{cv.get('file_touch_count')}`",
            "",
            "## Top-K Historical Analogs",
        ]
    )
    tl_analogs = payload["analogs"]["timeline"]
    if tl_analogs:
        lines.append("| Repo | PR | Title | Distance | Shared | Wall-Clock (h) | Active Span (h) |")
        lines.append("|---|---:|---|---:|---:|---:|---:|")
        for a in tl_analogs:
            lines.append(
                f"| {a['repo_full_name']} | #{a['pr_number']} | {a['title']} | {a['distance']:.3f} | {a['shared_features']} | {a['wall_clock_h']:.2f} | {a['active_span_h']:.2f} |"
            )
    else:
        lines.append("_No historical timeline analogs available (`n_timeline = 0`)._")

    lines.extend(["", "## P25 / P50 / P80 Bands"])
    tb = payload["timeline_bands_h"]
    if tb["wall_clock_h"]:
        wc = tb["wall_clock_h"]
        ac = tb["active_span_h"]
        lines.append(f"- **Wall-Clock (`h`):** P25 `{wc['p25']:.2f}` | P50 `{wc['p50']:.2f}` | P80 `{wc['p80']:.2f}`")
        lines.append(f"- **Active Span (`h`):** P25 `{ac['p25']:.2f}` | P50 `{ac['p50']:.2f}` | P80 `{ac['p80']:.2f}`")
    else:
        lines.append("- **Wall-Clock (`h`):** N/A")

    tokb = payload["token_bands"]
    if tokb:
        for k in ("input", "cached_input", "output", "reasoning"):
            b = tokb[k]
            lines.append(f"- **{k} tokens:** P25 `{int(round(b['p25'])):,}` | P50 `{int(round(b['p50'])):,}` | P80 `{int(round(b['p80'])):,}`")
    else:
        lines.append("- **Token Bands:** N/A (uncalibrated / timeline-only)")

    sp = payload["stage_split"]
    lines.extend(
        [
            "",
            f"## 3-Lens Execution Comparison Matrix (Stage Split: {sp['planning_temper_share']:.2f} cloud / {sp['quench_share']:.2f} quench)",
        ]
    )
    if payload["matrix"]:
        lines.append(
            f"| Strategy | Models | API P50 ({cur}) | API P25–P80 ({cur}) | Sub Eff/1M ({cur}) | Sub Burn ({cur} / %) | Wall-Clock P50 (h) | DGX Thinking-On (h) | Energy (kWh / {cur}) |"
        )
        lines.append("|---|---|---:|---|---:|---|---:|---:|---|")
        for r in payload["matrix"]:
            api_range = (
                f"{_fmt_num(r['api_cost_p25'])}–{_fmt_num(r['api_cost_p80'])}"
                if r["api_cost_p25"] is not None
                else "N/A"
            )
            sub_burn = (
                f"{_fmt_num(r['sub_projected_cost'])} ({r['sub_burn_share_pct']:.2f}%)"
                if r["sub_projected_cost"] is not None
                else "N/A"
            )
            energy = (
                f"{r['energy_kwh']:.3f} kWh / {_fmt_num(r['energy_cost'])}"
                if r["energy_kwh"] is not None
                else "N/A"
            )
            lines.append(
                f"| {r['strategy']} | {r['provider_models']} | {_fmt_num(r['api_cost'])} | {api_range} | {_fmt_num(r['sub_effective_per_1m'])} | {sub_burn} | {_fmt_num(r['wall_clock_h'])} | {_fmt_num(r['dgx_thinking_on_h'])} | {energy} |"
            )
    else:
        lines.append("_Matrix unavailable (`uncalibrated`). Run `assay sync` to populate cache._")
    return "\n".join(lines) + "\n"


def _fmt_int_opt(val: int | None) -> str:
    return f"{val:,}" if val is not None else "N/A"


def _fmt_pct_opt(val: float | None) -> str:
    return f"{val:.2f}%" if val is not None else "N/A"


def _render_churn_text(payload: dict[str, Any]) -> str:
    st = payload["stage_tokens"]
    tot = payload["trail"]["totals"]
    rework_share = (
        f"{tot['rework_round_share'] * 100.0:.2f}%"
        if tot["rework_round_share"] is not None
        else "N/A"
    )
    lines = [
        f"Assay Churn Status: {payload['status']}",
        f"Scope: {payload['scope_path']} (specs_scanned={payload['trail']['specs_scanned']})",
        f"Sessions: total={st['total_sessions']} | stage_attributed={st['attributed_sessions']} | total_tokens={_fmt_int_opt(st['total_tokens'])}",
        "Stage Token Breakdown:",
    ]
    for stage_name in ("planning", "temper", "quench", "hone", "unknown"):
        row = st["stages"][stage_name]
        dur = f"{row['duration_s']:.1f} s" if row["duration_s"] is not None else "N/A"
        lines.append(
            f"  - {stage_name}: sessions={row['sessions']}, total_tokens={_fmt_int_opt(row['total_tokens'])}, "
            f"attributed_share={_fmt_pct_opt(row['share_of_attributed_pct'])}, "
            f"total_share={_fmt_pct_opt(row['share_of_total_pct'])}, duration={dur}"
        )
    lines.extend(
        [
            "Trail Verification & Rework Churn:",
            f"  - Temper: rounds={tot['temper_rounds']} (clean={tot['temper_clean_rounds']}, rework={tot['temper_rework_rounds']}; first_pass_specs={tot['temper_first_pass_specs']}, rework_specs={tot['temper_rework_specs']})",
            f"  - Hone: rounds={tot['hone_rounds']} (clean={tot['hone_clean_rounds']}, rework={tot['hone_rework_rounds']}; first_pass_specs={tot['hone_first_pass_specs']}, rework_specs={tot['hone_rework_specs']})",
            f"  - Review Rework Share: {tot['rework_rounds']}/{tot['total_review_rounds']} ({rework_share})",
            f"  - Quench: tasks={tot['quench_task_count']}, back_to_red_retries={tot['quench_retry_count']}, waivers={tot['quench_waiver_count']}, freeze_exceptions={tot['freeze_exception_count']}",
            f"  - Smithy: stalls={tot['stall_count']}, bypasses={tot['bypass_count']}, micro_tempers_scr={tot['micro_temper_count']}",
        ]
    )
    for w in payload["warnings"]:
        lines.append(f"WARNING: {w}")
    return "\n".join(lines) + "\n"


def _render_churn_markdown(payload: dict[str, Any]) -> str:
    st = payload["stage_tokens"]
    tot = payload["trail"]["totals"]
    rework_share = (
        f"{tot['rework_round_share'] * 100.0:.2f}%"
        if tot["rework_round_share"] is not None
        else "N/A"
    )
    lines = [
        f"# Verification vs. Rework Churn Telemetry — `{payload['scope_path']}`",
        "",
        f"- **Status:** `{payload['status']}`",
        f"- **Sessions:** `total = {st['total_sessions']}`, `attributed = {st['attributed_sessions']}`, `total_tokens = {_fmt_int_opt(st['total_tokens'])}`",
        f"- **Specs Scanned:** `{payload['trail']['specs_scanned']}`",
        "",
    ]
    if payload["warnings"]:
        lines.append("### Warnings")
        for w in payload["warnings"]:
            lines.append(f"- {w}")
        lines.append("")

    lines.extend(
        [
            "## Empirical Stage Token Breakdown",
            "| Stage | Sessions | Total Tokens | Attributed Share | Total Share | Duration (s) |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for stage_name in ("planning", "temper", "quench", "hone", "unknown"):
        row = st["stages"][stage_name]
        dur = f"{row['duration_s']:.1f}" if row["duration_s"] is not None else "N/A"
        lines.append(
            f"| `{stage_name}` | {row['sessions']} | {_fmt_int_opt(row['total_tokens'])} | "
            f"{_fmt_pct_opt(row['share_of_attributed_pct'])} | {_fmt_pct_opt(row['share_of_total_pct'])} | {dur} |"
        )

    lines.extend(
        [
            "",
            "## Trail Verification & Rework Churn",
            f"- **Temper:** `{tot['temper_rounds']}` rounds (`{tot['temper_clean_rounds']}` clean / `{tot['temper_rework_rounds']}` rework; `{tot['temper_first_pass_specs']}` first-pass specs, `{tot['temper_rework_specs']}` rework specs)",
            f"- **Hone:** `{tot['hone_rounds']}` rounds (`{tot['hone_clean_rounds']}` clean / `{tot['hone_rework_rounds']}` rework; `{tot['hone_first_pass_specs']}` first-pass specs, `{tot['hone_rework_specs']}` rework specs)",
            f"- **Rework-Round Share:** `{tot['rework_rounds']}/{tot['total_review_rounds']}` (`{rework_share}`)",
            f"- **Quench:** `{tot['quench_task_count']}` tasks, `{tot['quench_retry_count']}` back-to-red retries, `{tot['quench_waiver_count']}` waivers, `{tot['freeze_exception_count']}` freeze exceptions",
            f"- **Smithy:** `{tot['stall_count']}` `STALL:` events, `{tot['bypass_count']}` `BYPASS:` events, `{tot['micro_temper_count']}` `SCR-NNN` micro-tempers",
        ]
    )
    if payload["trail"]["specs"]:
        lines.extend(
            [
                "",
                "| Spec | Temper (clean/rework) | Hone (clean/rework) | Tasks | Retries | Waivers | Freeze Exc | Stalls | SCR | Rework Share |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for sp in payload["trail"]["specs"]:
            t_str = (
                f"{sp['temper_rounds']} ({sp['temper_clean_rounds']}/{sp['temper_rework_rounds']})"
                if sp["temper_rounds"] is not None
                else "N/A"
            )
            h_str = (
                f"{sp['hone_rounds']} ({sp['hone_clean_rounds']}/{sp['hone_rework_rounds']})"
                if sp["hone_rounds"] is not None
                else "N/A"
            )
            rs_str = (
                f"{sp['rework_round_share'] * 100.0:.1f}%"
                if sp["rework_round_share"] is not None
                else "N/A"
            )
            lines.append(
                f"| `{sp['spec_dir']}` | {t_str} | {h_str} | {_fmt_int_opt(sp['quench_task_count'])} | "
                f"{_fmt_int_opt(sp['quench_retry_count'])} | {_fmt_int_opt(sp['quench_waiver_count'])} | "
                f"{_fmt_int_opt(sp['freeze_exception_count'])} | {_fmt_int_opt(sp['stall_count'])} | "
                f"{_fmt_int_opt(sp['micro_temper_count'])} | {rs_str} |"
            )
    return "\n".join(lines) + "\n"


def _write_report_and_review(
    target_path: Path,
    payload: dict[str, Any],
    md_text: str,
    write_report: bool,
    output_override: str | None,
    append_review: bool,
) -> list[str]:
    notes: list[str] = []
    report_path: Path | None = None
    if write_report:
        if output_override:
            report_path = Path(output_override)
        elif target_path.is_dir():
            report_path = target_path / "cost-estimate.md"
        else:
            report_path = target_path.parent / f"{target_path.stem}.cost-estimate.md"
        report_path.write_text(md_text, encoding="utf-8")

    if append_review:
        review_path = (target_path / "review.md") if target_path.is_dir() else (target_path.parent / "review.md")
        if not review_path.is_file():
            notes.append(f"WARNING: --append-review skipped because {review_path} does not exist.")
        else:
            wc_p50 = ((payload["timeline_bands_h"].get("wall_clock_h") or {}).get("p50"))
            wc_str = f"{wc_p50:.2f} h" if wc_p50 is not None else "N/A"
            link_target = report_path.name if report_path and report_path.parent == review_path.parent else (str(report_path) if report_path else "cost-estimate.md")
            block = (
                f"{_REVIEW_START}\n"
                f"### Cost & Timeline Estimate\n"
                f"- Status: `{payload['status']}` (`n_timeline={payload['n_timeline']}`, `n_tokens={payload['n_tokens']}`), P50 Wall-Clock: `{wc_str}`\n"
                f"- Full breakdown: [{link_target}]({link_target})\n"
                f"{_REVIEW_END}"
            )
            existing = review_path.read_text(encoding="utf-8")
            pattern = re.compile(re.escape(_REVIEW_START) + r".*?" + re.escape(_REVIEW_END), re.S)
            if pattern.search(existing):
                updated = pattern.sub(block, existing, count=1)
            else:
                sep = "" if existing.endswith("\n\n") else ("\n" if existing.endswith("\n") else "\n\n")
                updated = f"{existing}{sep}{block}\n"
            review_path.write_text(updated, encoding="utf-8")
    return notes


def _handle_sync(args: argparse.Namespace) -> int:
    if args.months is not None and args.since is not None:
        print("Error: --months and --since are mutually exclusive.", file=sys.stderr)
        return 1
    try:
        cfg, cfg_warns = pricing.load_pricing_config(args.pricing)
        if args.logs_only or args.logs:
            # Validate --log-dir syntax upfront
            harvester_logs.resolve_log_sources(cfg, args.log_dir)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    conn = db.init_db(args.db)
    try:
        gh_res: dict[str, Any] = {}
        log_res: dict[str, Any] = {}
        if not args.logs_only:
            try:
                target_org = args.org if args.org is not None else cfg.get("default_org")
                gh_res = harvester_gh.sync_github_history(
                    conn,
                    org=target_org,
                    months=args.months,
                    since=args.since,
                    repo=args.repo,
                    full=args.full,
                )
            except harvester_gh.GhArgError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
            except harvester_gh.GhAuthError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 2
            except harvester_gh.GhRateLimitError as exc:
                print(f"Rate limit error: {exc}", file=sys.stderr)
                return 3

        if args.logs or args.logs_only:
            log_res = harvester_logs.sync_local_logs(conn, cfg, log_dirs=args.log_dir)

        metrics = db.get_db_status_metrics(db.resolve_cache_db_path(args.db))
        summary = {
            "repos": metrics["repo_count"],
            "prs": metrics["n_timeline"],
            "n_timeline": metrics["n_timeline"],
            "n_tokens": metrics["n_tokens"],
            "sessions_upserted": log_res.get("sessions_upserted", 0),
            "malformed_skipped": log_res.get("malformed_skipped", 0),
            "missing_paths_skipped": log_res.get("missing_paths_skipped", 0),
            "warnings": cfg_warns + gh_res.get("warnings", []) + log_res.get("warnings", []),
        }
        print(json.dumps(summary, sort_keys=True))
        return 0
    finally:
        conn.close()


def _handle_status(args: argparse.Namespace) -> int:
    try:
        cfg, cfg_warns = pricing.load_pricing_config(args.pricing)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    db_path = db.resolve_cache_db_path(args.db)
    stale_days = int(cfg.get("stale_cache_days", 7))
    metrics = db.get_db_status_metrics(db_path, as_of=args.as_of, stale_cache_days=stale_days)
    if not metrics["db_exists"] or metrics["n_timeline"] == 0:
        status_val = "uncalibrated"
    elif metrics["n_tokens"] < 3:
        status_val = "timeline-only"
    else:
        status_val = "calibrated"

    payload = {
        "status": status_val,
        "db_exists": metrics["db_exists"],
        "db_path": metrics["db_path"],
        "db_size_kb": metrics["db_size_kb"],
        "cache_age_d": metrics["cache_age_d"],
        "stale_warning": metrics["stale_warning"],
        "permission_warnings": metrics["permission_warnings"] + cfg_warns,
        "repo_count": metrics["repo_count"],
        "n_timeline": metrics["n_timeline"],
        "n_tokens": metrics["n_tokens"],
        "n_tokens_by_harness": metrics["n_tokens_by_harness"],
        "active_subscriptions": pricing.get_active_subscriptions(cfg, as_of=args.as_of),
    }
    if args.format == "json":
        print(json.dumps(payload, sort_keys=True))
    else:
        print(_render_status_text(payload), end="")
    return 0


def _handle_pricing(args: argparse.Namespace) -> int:
    if args.pricing_cmd == "init":
        try:
            path = pricing.init_pricing_config(args.pricing, force=args.force)
        except FileExistsError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(f"Initialized pricing config at {path}")
        return 0

    try:
        cfg, warns = pricing.load_pricing_config(args.pricing)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if args.format == "json":
        print(json.dumps(cfg, sort_keys=True))
    else:
        print(_render_pricing_text(cfg, warns), end="")
    return 0


def _handle_estimate(args: argparse.Namespace) -> int:
    if getattr(args, "if_configured", False) and not is_user_configured(args.db, args.pricing):
        return 0
    try:
        cfg, cfg_warns = pricing.load_pricing_config(args.pricing)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    try:
        est = estimator.estimate_target(
            args.target,
            db_path=args.db,
            k=args.k,
            as_of=args.as_of,
            stale_cache_days=int(cfg.get("stale_cache_days", 7)),
        )
        resolved_db = db.resolve_cache_db_path(args.db)
        matrix = pricing.build_comparison_matrix(
            est,
            cfg,
            db_path=resolved_db if resolved_db.is_file() else None,
            gemini_model=args.gemini_model,
            claude_model=args.claude_model,
            dgx_profile=args.dgx_profile,
            as_of=args.as_of,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    payload: dict[str, Any] = {
        "status": est["status"],
        "target_path": est["target_path"],
        "display_currency": cfg.get("display_currency", "USD"),
        "n_timeline": est["n_timeline"],
        "n_tokens": est["n_tokens"],
        "cache_age_d": est["cache_age_d"],
        "warnings": cfg_warns + est["warnings"],
        "complexity_vector": est["complexity_vector"],
        "analogs": est["analogs"],
        "timeline_bands_h": est["timeline_bands_h"],
        "token_bands": est["token_bands"],
        "stage_split": cfg.get("stage_split", {"planning_temper_share": 0.25, "quench_share": 0.75}),
        "matrix": matrix,
    }
    if args.include_timestamp:
        payload["generated_at"] = db.utc_now_iso()

    md_text = _render_estimate_markdown(payload)
    extra_notes = _write_report_and_review(
        Path(args.target),
        payload,
        md_text,
        write_report=args.write_report,
        output_override=args.output,
        append_review=args.append_review,
    )
    if extra_notes:
        payload["warnings"].extend(extra_notes)
        md_text = _render_estimate_markdown(payload)

    if args.format == "json":
        print(json.dumps(payload, sort_keys=True))
    else:
        print(md_text, end="")
    return 0


def _handle_churn(args: argparse.Namespace) -> int:
    if getattr(args, "if_configured", False) and not is_user_configured(args.db, args.pricing):
        return 0
    try:
        payload = estimator.compute_churn_telemetry(
            target=args.target,
            repo_dir=args.repo_dir,
            db_path=args.db,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.format == "json":
        print(json.dumps(payload, sort_keys=True))
    elif args.format == "markdown":
        print(_render_churn_markdown(payload), end="")
    else:
        print(_render_churn_text(payload), end="")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="assay", description="Damascus historical PRD costing & timeline estimator.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_sync = sub.add_parser("sync", help="Harvest GitHub organization history and/or local harness logs.")
    p_sync.add_argument("--org", default=None)
    p_sync.add_argument("--months", type=int, default=None)
    p_sync.add_argument("--since", default=None)
    p_sync.add_argument("--full", action="store_true")
    p_sync.add_argument("--repo", default=None)
    p_sync.add_argument("--logs", action="store_true")
    p_sync.add_argument("--logs-only", action="store_true")
    p_sync.add_argument("--log-dir", action="append", default=None)
    p_sync.add_argument("--db", default=None)
    p_sync.add_argument("--pricing", default=None)

    p_st = sub.add_parser("status", help="Inspect local costing.db and pricing.json offline.")
    p_st.add_argument("--db", default=None)
    p_st.add_argument("--pricing", default=None)
    p_st.add_argument("--as-of", default=None)
    p_st.add_argument("--format", choices=["text", "json"], default="text")

    p_pr = sub.add_parser("pricing", help="Initialize or inspect local rate card.")
    pr_sub = p_pr.add_subparsers(dest="pricing_cmd", required=True)
    p_pr_init = pr_sub.add_parser("init")
    p_pr_init.add_argument("--pricing", default=None)
    p_pr_init.add_argument("--force", action="store_true")
    p_pr_show = pr_sub.add_parser("show")
    p_pr_show.add_argument("--pricing", default=None)
    p_pr_show.add_argument("--as-of", default=None)
    p_pr_show.add_argument("--format", choices=["text", "json"], default="text")

    p_est = sub.add_parser("estimate", help="Estimate PRD or spec triplet offline.")
    p_est.add_argument("target")
    p_est.add_argument("--db", default=None)
    p_est.add_argument("--pricing", default=None)
    p_est.add_argument("--k", type=int, default=5)
    p_est.add_argument("--gemini-model", default=None)
    p_est.add_argument("--claude-model", default=None)
    p_est.add_argument("--dgx-profile", default=None)
    p_est.add_argument("--as-of", default=None)
    p_est.add_argument("--include-timestamp", action="store_true")
    p_est.add_argument("--format", choices=["markdown", "json"], default="markdown")
    p_est.add_argument("--write-report", action="store_true")
    p_est.add_argument("--if-configured", action="store_true", help="Exit 0 silently when neither costing.db nor pricing.json exists.")
    p_est.add_argument("--output", default=None)
    p_est.add_argument("--append-review", action="store_true")

    p_ch = sub.add_parser("churn", help="Inspect offline SPDD stage token breakdown and trail rework churn.")
    p_ch.add_argument("target", nargs="?", default=None, help="Optional spec dir or repo root (defaults to --repo-dir or .).")
    p_ch.add_argument("--repo-dir", default=None)
    p_ch.add_argument("--db", default=None)
    p_ch.add_argument("--pricing", default=None)
    p_ch.add_argument("--format", choices=["text", "markdown", "json"], default="text")
    p_ch.add_argument("--if-configured", action="store_true", help="Exit 0 silently when neither costing.db nor pricing.json exists.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 1

    if args.command == "sync":
        return _handle_sync(args)
    if args.command == "status":
        return _handle_status(args)
    if args.command == "pricing":
        return _handle_pricing(args)
    if args.command == "estimate":
        return _handle_estimate(args)
    if args.command == "churn":
        return _handle_churn(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
