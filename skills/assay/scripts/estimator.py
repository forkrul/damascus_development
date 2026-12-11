"""Offline feature extraction, PR aggregation, and cohort-isolated k-NN estimator."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import db
import md_parser

_FEATURE_KEYS = (
    "fr_count",
    "nfr_count",
    "entity_count",
    "operation_count",
    "task_count",
    "parallel_task_ratio",
    "ux_task_count",
    "file_touch_count",
    "spec_words",
    "has_triplet",
)
_QUANTILES = (("p25", 0.25), ("p50", 0.50), ("p80", 0.80))


def inclusive_quantile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(float(v) for v in values)
    if len(ordered) == 1:
        return ordered[0]
    pos = (len(ordered) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return ordered[lo]
    return ordered[lo] + (pos - lo) * (ordered[hi] - ordered[lo])


def _band_dict(values: list[float]) -> dict[str, float] | None:
    if not values:
        return None
    return {label: round(float(inclusive_quantile(values, q)), 4) for label, q in _QUANTILES}


def _rank_cohort(
    candidates: list[dict[str, Any]],
    target_vec: dict[str, Any],
    k: int,
) -> tuple[list[dict[str, Any]], bool]:
    if not candidates:
        return [], False

    stats: dict[str, tuple[float, float]] = {}
    for fk in _FEATURE_KEYS:
        vals = [
            math.log1p(float(c["features"][fk]))
            for c in candidates
            if c["features"].get(fk) is not None and float(c["features"][fk]) >= 0.0
        ]
        if len(vals) < 2:
            continue
        mean = sum(vals) / len(vals)
        var = sum((x - mean) ** 2 for x in vals) / len(vals)
        std = math.sqrt(var)
        if std > 0.0:
            stats[fk] = (mean, std)

    scored: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
    any_overlap = False
    for c in candidates:
        sq_sum = 0.0
        m = 0
        for fk, (mean, std) in stats.items():
            tv = target_vec.get(fk)
            cv = c["features"].get(fk)
            if tv is None or cv is None:
                continue
            zt = (math.log1p(float(tv)) - mean) / std
            zc = (math.log1p(float(cv)) - mean) / std
            sq_sum += (zt - zc) ** 2
            m += 1
        if m > 0:
            any_overlap = True
            dist = math.sqrt(sq_sum / m)
        else:
            dist = 0.0

        row = dict(c)
        row["distance"] = round(dist, 6)
        row["shared_features"] = m
        sort_key = (
            0 if m > 0 else 1,
            dist,
            -m,
            -c["merged_at_epoch"],
            c["repo_full_name"],
            c["pr_number"],
        )
        scored.append((sort_key, row))

    scored.sort(key=lambda item: item[0])
    top = [row for _, row in scored[: max(1, min(k, len(scored)))]]
    return top, (not any_overlap)


def _load_corpus(db_path: Path) -> list[dict[str, Any]]:
    conn = db.open_readonly_db(db_path)
    try:
        pr_rows = conn.execute(
            """
            SELECT repo_full_name, pr_number, title, merged_at, wall_clock_h, active_span_h, files_changed
            FROM pull_requests
            """
        ).fetchall()

        spec_rows = conn.execute(
            """
            SELECT repo_full_name, pr_number, spec_slug, fr_count, nfr_count, entity_count,
                   operation_count, task_count, parallel_task_count, ux_task_count,
                   file_touch_count, spec_words, has_triplet
            FROM spec_artifacts
            """
        ).fetchall()

        tok_rows = conn.execute(
            """
            SELECT repo_full_name, pr_number,
                   SUM(input_tokens) AS input_tokens,
                   SUM(cached_input_tokens) AS cached_input_tokens,
                   SUM(output_tokens) AS output_tokens,
                   SUM(reasoning_tokens) AS reasoning_tokens
            FROM harness_sessions
            WHERE pr_number IS NOT NULL
              AND join_confidence IN ('exact_branch', 'repo_window')
            GROUP BY repo_full_name, pr_number
            """
        ).fetchall()
    finally:
        conn.close()

    specs_by_pr: dict[tuple[str, int], list[Any]] = {}
    for s in spec_rows:
        specs_by_pr.setdefault((str(s["repo_full_name"]), int(s["pr_number"])), []).append(s)

    tokens_by_pr: dict[tuple[str, int], dict[str, int]] = {}
    for t in tok_rows:
        inp = int(t["input_tokens"] or 0)
        cached = int(t["cached_input_tokens"] or 0)
        out = int(t["output_tokens"] or 0)
        reas = int(t["reasoning_tokens"] or 0)
        tokens_by_pr[(str(t["repo_full_name"]), int(t["pr_number"]))] = {
            "input": inp,
            "cached_input": cached,
            "output": out,
            "reasoning": reas,
            "total_tokens": inp + out + reas,
        }

    corpus: list[dict[str, Any]] = []
    for pr in pr_rows:
        key = (str(pr["repo_full_name"]), int(pr["pr_number"]))
        s_list = specs_by_pr.get(key, [])
        if s_list:
            slugs = sorted(str(s["spec_slug"]) for s in s_list)
            spec_slug: str | None = slugs[0]
            fr_sum = sum(int(s["fr_count"] or 0) for s in s_list)
            nfr_sum = sum(int(s["nfr_count"] or 0) for s in s_list)
            ent_sum = sum(int(s["entity_count"] or 0) for s in s_list)
            op_sum = sum(int(s["operation_count"] or 0) for s in s_list)
            ft_sum = sum(int(s["file_touch_count"] or 0) for s in s_list)
            sw_sum = sum(int(s["spec_words"] or 0) for s in s_list)
            ht_max = max(int(s["has_triplet"] or 0) for s in s_list)

            task_rows = [s for s in s_list if s["task_count"] is not None]
            if task_rows:
                tc_sum: int | None = sum(int(s["task_count"] or 0) for s in task_rows)
                ptc_sum = sum(int(s["parallel_task_count"] or 0) for s in task_rows)
                ux_sum: int | None = sum(int(s["ux_task_count"] or 0) for s in task_rows)
                ratios = [
                    (float(s["parallel_task_count"] or 0) / float(s["task_count"]))
                    if int(s["task_count"]) > 0
                    else 0.0
                    for s in task_rows
                ]
                ptr_val: float | None = sum(ratios) / len(ratios)
            else:
                tc_sum = None
                ux_sum = None
                ptr_val = None

            features = {
                "fr_count": fr_sum,
                "nfr_count": nfr_sum,
                "entity_count": ent_sum,
                "operation_count": op_sum,
                "task_count": tc_sum,
                "parallel_task_ratio": ptr_val,
                "ux_task_count": ux_sum,
                "file_touch_count": ft_sum if ft_sum > 0 else pr["files_changed"],
                "spec_words": sw_sum,
                "has_triplet": ht_max,
            }
        else:
            spec_slug = None
            features = {
                "fr_count": None,
                "nfr_count": None,
                "entity_count": None,
                "operation_count": None,
                "task_count": None,
                "parallel_task_ratio": None,
                "ux_task_count": None,
                "file_touch_count": pr["files_changed"],
                "spec_words": None,
                "has_triplet": 0,
            }

        merged_dt = db.parse_iso_dt(str(pr["merged_at"]))
        corpus.append(
            {
                "repo_full_name": key[0],
                "pr_number": key[1],
                "title": str(pr["title"]),
                "spec_slug": spec_slug,
                "merged_at_epoch": merged_dt.timestamp(),
                "wall_clock_h": float(pr["wall_clock_h"]),
                "active_span_h": float(pr["active_span_h"]),
                "features": features,
                "tokens": tokens_by_pr.get(key),
            }
        )
    return corpus


def estimate_target(
    target_path: str | Path,
    db_path: str | Path | None = None,
    k: int = 5,
    as_of: str | None = None,
    stale_cache_days: int = 7,
) -> dict[str, Any]:
    target_vec = md_parser.extract_complexity_vector(target_path)
    resolved_db = db.resolve_cache_db_path(db_path)
    metrics = db.get_db_status_metrics(resolved_db, as_of=as_of, stale_cache_days=stale_cache_days)
    warnings = list(metrics["permission_warnings"])

    if not metrics["db_exists"] or metrics["n_timeline"] == 0:
        if not metrics["db_exists"]:
            warnings.append("costing.db missing; run `assay sync` to populate historical timelines.")
        else:
            warnings.append("costing.db has 0 pull requests; run `assay sync` to harvest history.")
        return {
            "status": "uncalibrated",
            "target_path": str(target_path),
            "n_timeline": 0,
            "n_tokens": 0,
            "cache_age_d": metrics["cache_age_d"],
            "warnings": warnings,
            "complexity_vector": target_vec,
            "analogs": {"timeline": [], "tokens": []},
            "timeline_bands_h": {"wall_clock_h": None, "active_span_h": None},
            "token_bands": None,
        }

    if metrics["stale_warning"]:
        warnings.append(
            f"Stale cache: last sync was {metrics['cache_age_d']} d ago (> {stale_cache_days} d); run `assay sync`."
        )

    corpus = _load_corpus(resolved_db)
    tl_top, tl_no_overlap = _rank_cohort(corpus, target_vec, k)
    if tl_no_overlap:
        warnings.append("low_feature_overlap")

    timeline_analogs = [
        {
            "repo_full_name": r["repo_full_name"],
            "pr_number": r["pr_number"],
            "title": r["title"],
            "spec_slug": r["spec_slug"],
            "distance": r["distance"],
            "shared_features": r["shared_features"],
            "wall_clock_h": round(r["wall_clock_h"], 4),
            "active_span_h": round(r["active_span_h"], 4),
        }
        for r in tl_top
    ]
    timeline_bands_h = {
        "wall_clock_h": _band_dict([r["wall_clock_h"] for r in tl_top]),
        "active_span_h": _band_dict([r["active_span_h"] for r in tl_top]),
    }

    tok_candidates = [c for c in corpus if c["tokens"] is not None]
    n_tokens = len(tok_candidates)
    if n_tokens < 3:
        warnings.append(
            f"Token cohort sparse (n_tokens={n_tokens} < 3); token/cost projections marked timeline-only. Run `assay sync --logs`."
        )
        return {
            "status": "timeline-only",
            "target_path": str(target_path),
            "n_timeline": len(corpus),
            "n_tokens": n_tokens,
            "cache_age_d": metrics["cache_age_d"],
            "warnings": warnings,
            "complexity_vector": target_vec,
            "analogs": {"timeline": timeline_analogs, "tokens": []},
            "timeline_bands_h": timeline_bands_h,
            "token_bands": None,
        }

    tok_top, tok_no_overlap = _rank_cohort(tok_candidates, target_vec, k)
    if tok_no_overlap and "low_feature_overlap" not in warnings:
        warnings.append("low_feature_overlap")

    token_analogs = [
        {
            "repo_full_name": r["repo_full_name"],
            "pr_number": r["pr_number"],
            "title": r["title"],
            "spec_slug": r["spec_slug"],
            "distance": r["distance"],
            "shared_features": r["shared_features"],
            "total_tokens": int(r["tokens"]["total_tokens"]),
        }
        for r in tok_top
    ]
    token_bands = {
        "input": _band_dict([float(r["tokens"]["input"]) for r in tok_top]),
        "cached_input": _band_dict([float(r["tokens"]["cached_input"]) for r in tok_top]),
        "output": _band_dict([float(r["tokens"]["output"]) for r in tok_top]),
        "reasoning": _band_dict([float(r["tokens"]["reasoning"]) for r in tok_top]),
    }

    return {
        "status": "calibrated",
        "target_path": str(target_path),
        "n_timeline": len(corpus),
        "n_tokens": n_tokens,
        "cache_age_d": metrics["cache_age_d"],
        "warnings": warnings,
        "complexity_vector": target_vec,
        "analogs": {"timeline": timeline_analogs, "tokens": token_analogs},
        "timeline_bands_h": timeline_bands_h,
        "token_bands": token_bands,
    }


_ATTRIBUTED_STAGES = ("planning", "temper", "quench", "hone")
_ALL_STAGES = ("planning", "temper", "quench", "hone", "unknown")
_TRAIL_MARKER_FILES = (
    "spec.md",
    "plan.md",
    "tasks.md",
    "review.md",
    "code-review.md",
    "quench-log.md",
    "smithy-log.md",
)


def _discover_spec_dirs(
    target: str | Path | None = None, repo_dir: str | Path | None = None
) -> tuple[Path, list[Path]]:
    if target is not None:
        t_path = Path(target)
        if not t_path.is_absolute() and repo_dir is not None and not t_path.exists():
            cand = Path(repo_dir) / t_path
            if cand.exists():
                t_path = cand
        if not t_path.exists():
            raise FileNotFoundError(f"Target path does not exist: {t_path}")
        if not t_path.is_dir():
            raise ValueError(f"Expected spec directory or repository directory, got file: {t_path}")
        if any((t_path / fn).is_file() for fn in _TRAIL_MARKER_FILES):
            return t_path, [t_path]
        specs_sub = t_path / "specs"
        if specs_sub.is_dir():
            dirs = sorted(
                p
                for p in specs_sub.iterdir()
                if p.is_dir()
                and not p.name.startswith(".")
                and any((p / fn).is_file() for fn in _TRAIL_MARKER_FILES)
            )
            return t_path, dirs
        return t_path, []

    r_path = Path(repo_dir) if repo_dir is not None else Path(".")
    if not r_path.is_dir():
        raise FileNotFoundError(f"Repository directory does not exist: {r_path}")
    specs_root = r_path / "specs"
    if not specs_root.is_dir():
        return r_path, []
    dirs = sorted(
        p
        for p in specs_root.iterdir()
        if p.is_dir()
        and not p.name.startswith(".")
        and any((p / fn).is_file() for fn in _TRAIL_MARKER_FILES)
    )
    return r_path, dirs


def _empty_stage_entry() -> dict[str, Any]:
    return {
        "sessions": 0,
        "input_tokens": None,
        "cached_input_tokens": None,
        "output_tokens": None,
        "reasoning_tokens": None,
        "total_tokens": None,
        "duration_s": None,
        "share_of_total_pct": None,
        "share_of_attributed_pct": None,
    }


def compute_churn_telemetry(
    target: str | Path | None = None,
    repo_dir: str | Path | None = None,
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """Compute offline SPDD stage token breakdown and trail-derived verification churn metrics."""
    scope_path, spec_dirs = _discover_spec_dirs(target=target, repo_dir=repo_dir)
    spec_records = [md_parser.extract_trail_churn(sd) for sd in spec_dirs]

    totals: dict[str, Any] = {
        "temper_rounds": sum(int(r["temper_rounds"] or 0) for r in spec_records),
        "temper_clean_rounds": sum(int(r["temper_clean_rounds"] or 0) for r in spec_records),
        "temper_rework_rounds": sum(int(r["temper_rework_rounds"] or 0) for r in spec_records),
        "temper_first_pass_specs": sum(1 for r in spec_records if r["temper_first_pass"] is True),
        "temper_rework_specs": sum(1 for r in spec_records if r["temper_first_pass"] is False),
        "hone_rounds": sum(int(r["hone_rounds"] or 0) for r in spec_records),
        "hone_clean_rounds": sum(int(r["hone_clean_rounds"] or 0) for r in spec_records),
        "hone_rework_rounds": sum(int(r["hone_rework_rounds"] or 0) for r in spec_records),
        "hone_first_pass_specs": sum(1 for r in spec_records if r["hone_first_pass"] is True),
        "hone_rework_specs": sum(1 for r in spec_records if r["hone_first_pass"] is False),
        "total_review_rounds": sum(int(r["total_review_rounds"]) for r in spec_records),
        "first_pass_rounds": sum(int(r["first_pass_rounds"]) for r in spec_records),
        "rework_rounds": sum(int(r["rework_rounds"]) for r in spec_records),
        "quench_task_count": sum(int(r["quench_task_count"] or 0) for r in spec_records),
        "quench_retry_count": sum(int(r["quench_retry_count"] or 0) for r in spec_records),
        "quench_waiver_count": sum(int(r["quench_waiver_count"] or 0) for r in spec_records),
        "freeze_exception_count": sum(int(r["freeze_exception_count"] or 0) for r in spec_records),
        "stall_count": sum(int(r["stall_count"] or 0) for r in spec_records),
        "bypass_count": sum(int(r["bypass_count"] or 0) for r in spec_records),
        "micro_temper_count": sum(int(r["micro_temper_count"] or 0) for r in spec_records),
    }
    tot_rev = totals["total_review_rounds"]
    totals["rework_round_share"] = (
        round(float(totals["rework_rounds"]) / float(tot_rev), 4) if tot_rev > 0 else None
    )

    resolved_db = db.resolve_cache_db_path(db_path)
    warnings: list[str] = []
    stages: dict[str, dict[str, Any]] = {s: _empty_stage_entry() for s in _ALL_STAGES}
    db_spec_summary: dict[str, Any] | None = None

    if not resolved_db.is_file():
        warnings.append("costing.db missing; run `assay sync --logs` to populate stage telemetry.")
        return {
            "status": "uncalibrated",
            "scope_path": str(scope_path),
            "warnings": warnings,
            "stage_tokens": {
                "db_exists": False,
                "db_path": str(resolved_db),
                "total_sessions": 0,
                "attributed_sessions": 0,
                "total_tokens": None,
                "attributed_tokens": None,
                "stages": stages,
            },
            "trail": {
                "specs_scanned": len(spec_records),
                "specs": spec_records,
                "totals": totals,
            },
            "db_spec_summary": None,
        }

    warnings.extend(db.check_file_permissions(resolved_db))
    conn = db.open_readonly_db(resolved_db)
    try:
        sess_cols = db.table_columns(conn, "harness_sessions")
        if "stage" in sess_cols:
            rows = conn.execute(
                """
                SELECT stage,
                       COUNT(*) AS sessions,
                       SUM(input_tokens) AS input_tokens,
                       SUM(cached_input_tokens) AS cached_input_tokens,
                       SUM(output_tokens) AS output_tokens,
                       SUM(reasoning_tokens) AS reasoning_tokens,
                       SUM(duration_s) AS duration_s
                FROM harness_sessions
                GROUP BY stage
                """
            ).fetchall()
        else:
            warnings.append(
                "costing.db uses v1 schema without stage attribution; run `assay sync` to migrate."
            )
            rows = conn.execute(
                """
                SELECT 'unknown' AS stage,
                       COUNT(*) AS sessions,
                       SUM(input_tokens) AS input_tokens,
                       SUM(cached_input_tokens) AS cached_input_tokens,
                       SUM(output_tokens) AS output_tokens,
                       SUM(reasoning_tokens) AS reasoning_tokens,
                       SUM(duration_s) AS duration_s
                FROM harness_sessions
                """
            ).fetchall()

        sa_cols = db.table_columns(conn, "spec_artifacts")
        if "hone_rounds" in sa_cols:
            sa_row = conn.execute(
                """
                SELECT COUNT(*) AS spec_count,
                       SUM(COALESCE(temper_rounds, 0)) AS temper_rounds,
                       SUM(COALESCE(hone_rounds, 0)) AS hone_rounds,
                       SUM(COALESCE(stall_count, 0)) AS stall_count,
                       SUM(COALESCE(micro_temper_count, 0)) AS micro_temper_count,
                       SUM(COALESCE(bypass_count, 0)) AS bypass_count,
                       SUM(COALESCE(quench_task_count, 0)) AS quench_task_count,
                       SUM(COALESCE(quench_retry_count, 0)) AS quench_retry_count,
                       SUM(COALESCE(quench_waiver_count, 0)) AS quench_waiver_count,
                       SUM(COALESCE(freeze_exception_count, 0)) AS freeze_exception_count
                FROM spec_artifacts
                """
            ).fetchone()
            if sa_row and int(sa_row["spec_count"] or 0) > 0:
                db_spec_summary = {k: int(sa_row[k] or 0) for k in sa_row.keys()}
    finally:
        conn.close()

    raw_by_stage: dict[str, dict[str, Any]] = {}
    for r in rows:
        cnt = int(r["sessions"] or 0)
        if cnt == 0:
            continue
        st = str(r["stage"] or "unknown")
        if st not in stages:
            st = "unknown"
        cur = raw_by_stage.setdefault(
            st,
            {
                "sessions": 0,
                "input_tokens": 0,
                "cached_input_tokens": 0,
                "output_tokens": 0,
                "reasoning_tokens": 0,
                "duration_s": 0.0,
            },
        )
        cur["sessions"] += cnt
        cur["input_tokens"] += int(r["input_tokens"] or 0)
        cur["cached_input_tokens"] += int(r["cached_input_tokens"] or 0)
        cur["output_tokens"] += int(r["output_tokens"] or 0)
        cur["reasoning_tokens"] += int(r["reasoning_tokens"] or 0)
        cur["duration_s"] += float(r["duration_s"] or 0.0)

    total_sessions = sum(v["sessions"] for v in raw_by_stage.values())
    attributed_sessions = sum(raw_by_stage.get(s, {}).get("sessions", 0) for s in _ATTRIBUTED_STAGES)

    def _stage_total(d: dict[str, Any]) -> int:
        return int(d["input_tokens"]) + int(d["output_tokens"]) + int(d["reasoning_tokens"])

    total_tokens = sum(_stage_total(v) for v in raw_by_stage.values()) if total_sessions > 0 else None
    attributed_tokens = (
        sum(_stage_total(raw_by_stage[s]) for s in _ATTRIBUTED_STAGES if s in raw_by_stage)
        if attributed_sessions > 0
        else None
    )

    if attributed_sessions == 0:
        status = "uncalibrated"
        warnings.append(
            "No stage-attributed sessions in costing.db; stage token split marked uncalibrated."
        )
        if "unknown" in raw_by_stage:
            u = raw_by_stage["unknown"]
            stages["unknown"] = {
                "sessions": u["sessions"],
                "input_tokens": u["input_tokens"],
                "cached_input_tokens": u["cached_input_tokens"],
                "output_tokens": u["output_tokens"],
                "reasoning_tokens": u["reasoning_tokens"],
                "total_tokens": _stage_total(u),
                "duration_s": round(u["duration_s"], 2),
                "share_of_total_pct": None,
                "share_of_attributed_pct": None,
            }
    else:
        status = "calibrated"
        for st in _ALL_STAGES:
            d = raw_by_stage.get(st)
            if d is None:
                stages[st] = {
                    "sessions": 0,
                    "input_tokens": 0,
                    "cached_input_tokens": 0,
                    "output_tokens": 0,
                    "reasoning_tokens": 0,
                    "total_tokens": 0,
                    "duration_s": 0.0,
                    "share_of_total_pct": 0.0 if (total_tokens or 0) > 0 else None,
                    "share_of_attributed_pct": (
                        0.0 if (st in _ATTRIBUTED_STAGES and (attributed_tokens or 0) > 0) else None
                    ),
                }
            else:
                tot = _stage_total(d)
                stages[st] = {
                    "sessions": d["sessions"],
                    "input_tokens": d["input_tokens"],
                    "cached_input_tokens": d["cached_input_tokens"],
                    "output_tokens": d["output_tokens"],
                    "reasoning_tokens": d["reasoning_tokens"],
                    "total_tokens": tot,
                    "duration_s": round(d["duration_s"], 2),
                    "share_of_total_pct": (
                        round((tot / float(total_tokens)) * 100.0, 2)
                        if (total_tokens or 0) > 0
                        else None
                    ),
                    "share_of_attributed_pct": (
                        round((tot / float(attributed_tokens)) * 100.0, 2)
                        if (st in _ATTRIBUTED_STAGES and (attributed_tokens or 0) > 0)
                        else None
                    ),
                }

    return {
        "status": status,
        "scope_path": str(scope_path),
        "warnings": warnings,
        "stage_tokens": {
            "db_exists": True,
            "db_path": str(resolved_db),
            "total_sessions": total_sessions,
            "attributed_sessions": attributed_sessions,
            "total_tokens": total_tokens,
            "attributed_tokens": attributed_tokens,
            "stages": stages,
        },
        "trail": {
            "specs_scanned": len(spec_records),
            "specs": spec_records,
            "totals": totals,
        },
        "db_spec_summary": db_spec_summary,
    }
