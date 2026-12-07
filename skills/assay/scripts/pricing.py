"""3-lens pricing engine, active subscription lookup, and 5-row comparison matrix."""

from __future__ import annotations

import calendar
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import db

DEFAULT_PRICING_PATH = Path(__file__).resolve().parent / "default_pricing.json"


def resolve_pricing_path(pricing_path: str | Path | None = None) -> Path:
    if pricing_path:
        return Path(pricing_path).expanduser()
    xdg = os.environ.get("XDG_CONFIG_HOME", "").strip()
    base = Path(xdg).expanduser() if xdg else Path.home() / ".config"
    return base / "damascus" / "pricing.json"


def init_pricing_config(
    pricing_path: str | Path | None = None, force: bool = False
) -> Path:
    path = resolve_pricing_path(pricing_path)
    if path.exists() and not force:
        raise FileExistsError(f"Pricing config already exists: {path} (pass --force to overwrite)")
    db.ensure_secure_dir(path.parent)
    content = DEFAULT_PRICING_PATH.read_text(encoding="utf-8")
    fd = os.open(str(path), os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
    try:
        os.write(fd, content.encode("utf-8"))
    finally:
        os.close(fd)
    db.enforce_mode_0600(path)
    return path


def load_pricing_config(
    pricing_path: str | Path | None = None,
) -> tuple[dict[str, Any], list[str]]:
    if pricing_path is not None:
        path = Path(pricing_path).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"Pricing config not found: {path}")
        raw = path.read_text(encoding="utf-8")
        try:
            cfg = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in pricing config {path}: {exc}") from exc
        return cfg, db.check_file_permissions(path)

    default_path = resolve_pricing_path()
    if default_path.is_file():
        raw = default_path.read_text(encoding="utf-8")
        try:
            cfg = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in pricing config {default_path}: {exc}") from exc
        return cfg, db.check_file_permissions(default_path)

    return json.loads(DEFAULT_PRICING_PATH.read_text(encoding="utf-8")), []


def _ref_date(as_of: str | None = None) -> date:
    dt = db.parse_iso_dt(as_of) if as_of else datetime.now(timezone.utc)
    return dt.date()


def get_active_subscriptions(
    pricing_cfg: dict[str, Any], as_of: str | None = None
) -> list[dict[str, Any]]:
    ref_d = _ref_date(as_of)
    active: list[dict[str, Any]] = []
    for win in pricing_cfg.get("subscription_windows") or []:
        s_d = date.fromisoformat(win["start_date"])
        e_d = date.fromisoformat(win["end_date"]) if win.get("end_date") else ref_d
        if s_d <= ref_d <= e_d:
            active.append(dict(win))
    return active


def compute_lens1_api(
    tokens: dict[str, float],
    tier: dict[str, Any],
    project_thinking: bool = False,
) -> float:
    inp = float(tokens.get("input") or 0.0)
    cached = min(float(tokens.get("cached_input") or 0.0), inp)
    uncached = max(0.0, inp - cached)
    out = float(tokens.get("output") or 0.0)
    reas = float(tokens.get("reasoning") or 0.0)
    if project_thinking and reas == 0.0 and float(tier.get("thinking_multiplier", 1.0)) > 1.0:
        reas = (float(tier["thinking_multiplier"]) - 1.0) * out

    cost = (
        uncached * float(tier["input_per_1m"])
        + cached * float(tier["cached_input_per_1m"])
        + out * float(tier["output_per_1m"])
        + reas * float(tier["reasoning_per_1m"])
    ) / 1_000_000.0
    return cost


def _iter_months(start_d: date, end_d: date):
    y, m = start_d.year, start_d.month
    while (y, m) <= (end_d.year, end_d.month):
        days_in_m = calendar.monthrange(y, m)[1]
        yield date(y, m, 1), date(y, m, days_in_m), days_in_m
        if m == 12:
            y += 1
            m = 1
        else:
            m += 1


def compute_lens2_provider_metrics(
    db_path: str | Path | None,
    pricing_cfg: dict[str, Any],
    provider: str,
    as_of: str | None = None,
) -> dict[str, Any]:
    ref_d = _ref_date(as_of)
    clamped_intervals: list[tuple[date, date]] = []
    total_spend = 0.0
    active_monthly_spend = 0.0

    for win in pricing_cfg.get("subscription_windows") or []:
        if win.get("provider") != provider:
            continue
        s_d = date.fromisoformat(win["start_date"])
        if s_d > ref_d:
            continue
        raw_end = date.fromisoformat(win["end_date"]) if win.get("end_date") else ref_d
        eff_end = min(raw_end, ref_d)
        if eff_end < s_d:
            continue
        clamped_intervals.append((s_d, eff_end))

        qty = float(win.get("quantity", 1))
        m_cost = float(win.get("monthly_cost", 0.0))
        if s_d <= ref_d <= eff_end:
            active_monthly_spend += qty * m_cost

        for m_start, m_end, days_in_m in _iter_months(s_d, eff_end):
            act_start = max(m_start, s_d)
            act_end = min(m_end, eff_end)
            if act_end >= act_start:
                active_days = (act_end - act_start).days + 1
                total_spend += qty * m_cost * (active_days / float(days_in_m))

    observed_tokens = 0
    if clamped_intervals and db_path is not None and Path(db_path).is_file():
        conn = db.open_readonly_db(Path(db_path))
        try:
            rows = conn.execute(
                """
                SELECT DISTINCT session_hash, started_at, input_tokens, output_tokens, reasoning_tokens
                FROM harness_sessions
                WHERE provider = ?
                """,
                (provider,),
            ).fetchall()
        finally:
            conn.close()

        seen_hashes: set[str] = set()
        for r in rows:
            sh = str(r["session_hash"])
            if sh in seen_hashes:
                continue
            s_date = db.parse_iso_dt(str(r["started_at"])).date()
            if any(lo <= s_date <= hi for lo, hi in clamped_intervals):
                seen_hashes.add(sh)
                observed_tokens += (
                    int(r["input_tokens"] or 0)
                    + int(r["output_tokens"] or 0)
                    + int(r["reasoning_tokens"] or 0)
                )

    effective_per_1m = (
        (total_spend / (observed_tokens / 1_000_000.0)) if observed_tokens > 0 else None
    )
    return {
        "observed_tokens": observed_tokens,
        "total_spend": total_spend,
        "effective_per_1m": effective_per_1m,
        "active_monthly_spend": active_monthly_spend,
    }


def _select_model(pricing_cfg: dict[str, Any], provider: str, override: str | None) -> dict[str, Any]:
    target_id = override or (pricing_cfg.get("default_models") or {}).get(provider)
    for m in pricing_cfg.get("models") or []:
        if m.get("model_id") == target_id:
            return m
    for m in pricing_cfg.get("models") or []:
        if m.get("provider") == provider:
            return m
    raise ValueError(f"No ModelPricingTier found for provider={provider}, model={target_id}")


def _select_dgx(pricing_cfg: dict[str, Any], override: str | None) -> dict[str, Any]:
    target = override or (pricing_cfg.get("default_models") or {}).get("local_dgx")
    profiles = pricing_cfg.get("hardware_profiles") or []
    for p in profiles:
        if p.get("profile_name") == target or p.get("model_id") == target:
            return p
    if profiles:
        return profiles[0]
    raise ValueError("No HardwareProfile configured in pricing.json")


def _band_tokens(token_bands: dict[str, Any], q_key: str, scale: float = 1.0) -> dict[str, float]:
    return {
        k: float((token_bands.get(k) or {}).get(q_key) or 0.0) * scale
        for k in ("input", "cached_input", "output", "reasoning")
    }


def _dgx_metrics(
    tokens: dict[str, float],
    hw: dict[str, Any],
    use_concurrent: bool,
    fx: float,
) -> dict[str, float | None]:
    inp = float(tokens["input"])
    cached = min(float(tokens["cached_input"]), inp)
    uncached = max(0.0, inp - cached)
    out = float(tokens["output"])
    reas = float(tokens["reasoning"])

    prefill_h = (uncached / float(hw["prefill_tok_s"])) / 3600.0
    single_h = prefill_h + ((out / float(hw["decode_tok_s"])) / 3600.0)
    conc_h = prefill_h + ((out / float(hw["concurrent_tok_s"])) / 3600.0) if use_concurrent else None

    primary_rate = float(hw["concurrent_tok_s"]) if use_concurrent else float(hw["decode_tok_s"])
    primary_h = conc_h if conc_h is not None else single_h

    think_tokens = max(out + reas, round(out * float(hw["thinking_token_multiplier"])))
    think_on_h = prefill_h + ((think_tokens / primary_rate) / 3600.0)

    energy_kwh = (float(hw["power_w"]) / 1000.0) * primary_h
    energy_cost = energy_kwh * float(hw["electricity_per_kwh"]) * fx
    capex_cost = primary_h * float(hw["amortization_per_h"]) * fx

    return {
        "primary_h": primary_h,
        "single_h": single_h,
        "concurrent_h": conc_h,
        "thinking_on_h": think_on_h,
        "energy_kwh": energy_kwh,
        "energy_cost": energy_cost,
        "capex_cost": capex_cost,
    }


def _r(val: float | None, ndigits: int = 4) -> float | None:
    return round(float(val), ndigits) if val is not None else None


def build_comparison_matrix(
    estimate_res: dict[str, Any],
    pricing_cfg: dict[str, Any],
    db_path: str | Path | None = None,
    gemini_model: str | None = None,
    claude_model: str | None = None,
    dgx_profile: str | None = None,
    as_of: str | None = None,
) -> list[dict[str, Any]]:
    status = estimate_res.get("status")
    if status == "uncalibrated":
        return []

    fx = float(pricing_cfg.get("fx_rate_from_usd", 1.0))
    split = pricing_cfg.get("stage_split") or {"planning_temper_share": 0.25, "quench_share": 0.75}
    cloud_share = float(split["planning_temper_share"])
    quench_share = float(split["quench_share"])

    gem_tier = _select_model(pricing_cfg, "google", gemini_model)
    cld_tier = _select_model(pricing_cfg, "anthropic", claude_model)
    hw = _select_dgx(pricing_cfg, dgx_profile)

    tl_wc = (estimate_res.get("timeline_bands_h") or {}).get("wall_clock_h") or {}
    analog_p25 = float(tl_wc["p25"]) if tl_wc.get("p25") is not None else None
    analog_p50 = float(tl_wc["p50"]) if tl_wc.get("p50") is not None else None
    analog_p80 = float(tl_wc["p80"]) if tl_wc.get("p80") is not None else None

    if status == "timeline-only" or not estimate_res.get("token_bands"):
        strategies = [
            ("Full Gemini", gem_tier["model_id"], True),
            ("Full Claude", cld_tier["model_id"], True),
            ("Mixed Gemini + DGX", f"{gem_tier['model_id']} + {hw['model_id']}", False),
            ("Mixed Claude + DGX", f"{cld_tier['model_id']} + {hw['model_id']}", False),
            ("Full Local DGX", hw["model_id"], False),
        ]
        return [
            {
                "strategy": name,
                "provider_models": pmods,
                "api_cost": None,
                "api_cost_p25": None,
                "api_cost_p80": None,
                "sub_effective_per_1m": None,
                "sub_projected_cost": None,
                "sub_burn_share_pct": None,
                "active_monthly_spend": None,
                "wall_clock_h": _r(analog_p50) if is_full_cloud else None,
                "wall_clock_p25_h": _r(analog_p25) if is_full_cloud else None,
                "wall_clock_p80_h": _r(analog_p80) if is_full_cloud else None,
                "dgx_single_stream_h": None,
                "dgx_concurrent_h": None,
                "dgx_thinking_on_h": None,
                "energy_kwh": None,
                "energy_cost": None,
                "capex_cost": None,
            }
            for name, pmods, is_full_cloud in strategies
        ]

    tok_bands = estimate_res["token_bands"]
    ptr = (estimate_res.get("complexity_vector") or {}).get("parallel_task_ratio")
    use_concurrent = float(ptr or 0.0) > 0.0

    l2_google = compute_lens2_provider_metrics(db_path, pricing_cfg, "google", as_of=as_of)
    l2_anth = compute_lens2_provider_metrics(db_path, pricing_cfg, "anthropic", as_of=as_of)

    def _cloud_row(name: str, tier: dict[str, Any], l2: dict[str, Any]) -> dict[str, Any]:
        t25 = _band_tokens(tok_bands, "p25")
        t50 = _band_tokens(tok_bands, "p50")
        t80 = _band_tokens(tok_bands, "p80")
        eff = l2["effective_per_1m"]
        act_spend = l2["active_monthly_spend"]
        tot50 = t50["input"] + t50["output"] + t50["reasoning"]
        if eff is not None and act_spend > 0.0:
            sub_proj = (tot50 / 1_000_000.0) * eff
            burn_pct = (sub_proj / act_spend) * 100.0
        else:
            sub_proj = None
            burn_pct = None
        return {
            "strategy": name,
            "provider_models": tier["model_id"],
            "api_cost": _r(compute_lens1_api(t50, tier) * fx),
            "api_cost_p25": _r(compute_lens1_api(t25, tier) * fx),
            "api_cost_p80": _r(compute_lens1_api(t80, tier) * fx),
            "sub_effective_per_1m": _r(eff * fx) if eff is not None else None,
            "sub_projected_cost": _r(sub_proj * fx) if sub_proj is not None else None,
            "sub_burn_share_pct": _r(burn_pct, 2),
            "active_monthly_spend": _r(act_spend * fx) if act_spend > 0.0 else 0.0,
            "wall_clock_h": _r(analog_p50),
            "wall_clock_p25_h": _r(analog_p25),
            "wall_clock_p80_h": _r(analog_p80),
            "dgx_single_stream_h": None,
            "dgx_concurrent_h": None,
            "dgx_thinking_on_h": None,
            "energy_kwh": None,
            "energy_cost": None,
            "capex_cost": None,
        }

    def _mixed_row(name: str, tier: dict[str, Any], l2: dict[str, Any]) -> dict[str, Any]:
        c25 = _band_tokens(tok_bands, "p25", cloud_share)
        c50 = _band_tokens(tok_bands, "p50", cloud_share)
        c80 = _band_tokens(tok_bands, "p80", cloud_share)
        q25 = _band_tokens(tok_bands, "p25", quench_share)
        q50 = _band_tokens(tok_bands, "p50", quench_share)
        q80 = _band_tokens(tok_bands, "p80", quench_share)

        d25 = _dgx_metrics(q25, hw, use_concurrent, fx)
        d50 = _dgx_metrics(q50, hw, use_concurrent, fx)
        d80 = _dgx_metrics(q80, hw, use_concurrent, fx)

        eff = l2["effective_per_1m"]
        act_spend = l2["active_monthly_spend"]
        tot50 = c50["input"] + c50["output"] + c50["reasoning"]
        if eff is not None and act_spend > 0.0:
            sub_proj = (tot50 / 1_000_000.0) * eff
            burn_pct = (sub_proj / act_spend) * 100.0
        else:
            sub_proj = None
            burn_pct = None

        wc25 = ((cloud_share * analog_p25) if analog_p25 is not None else 0.0) + float(d25["primary_h"])
        wc50 = ((cloud_share * analog_p50) if analog_p50 is not None else 0.0) + float(d50["primary_h"])
        wc80 = ((cloud_share * analog_p80) if analog_p80 is not None else 0.0) + float(d80["primary_h"])

        return {
            "strategy": name,
            "provider_models": f"{tier['model_id']} + {hw['model_id']}",
            "api_cost": _r(compute_lens1_api(c50, tier) * fx),
            "api_cost_p25": _r(compute_lens1_api(c25, tier) * fx),
            "api_cost_p80": _r(compute_lens1_api(c80, tier) * fx),
            "sub_effective_per_1m": _r(eff * fx) if eff is not None else None,
            "sub_projected_cost": _r(sub_proj * fx) if sub_proj is not None else None,
            "sub_burn_share_pct": _r(burn_pct, 2),
            "active_monthly_spend": _r(act_spend * fx) if act_spend > 0.0 else 0.0,
            "wall_clock_h": _r(wc50),
            "wall_clock_p25_h": _r(wc25),
            "wall_clock_p80_h": _r(wc80),
            "dgx_single_stream_h": _r(d50["single_h"]),
            "dgx_concurrent_h": _r(d50["concurrent_h"]),
            "dgx_thinking_on_h": _r(d50["thinking_on_h"]),
            "energy_kwh": _r(d50["energy_kwh"]),
            "energy_cost": _r(d50["energy_cost"]),
            "capex_cost": _r(d50["capex_cost"]),
        }

    d_full_25 = _dgx_metrics(_band_tokens(tok_bands, "p25"), hw, use_concurrent, fx)
    d_full_50 = _dgx_metrics(_band_tokens(tok_bands, "p50"), hw, use_concurrent, fx)
    d_full_80 = _dgx_metrics(_band_tokens(tok_bands, "p80"), hw, use_concurrent, fx)
    full_dgx_row = {
        "strategy": "Full Local DGX",
        "provider_models": hw["model_id"],
        "api_cost": 0.0,
        "api_cost_p25": 0.0,
        "api_cost_p80": 0.0,
        "sub_effective_per_1m": None,
        "sub_projected_cost": None,
        "sub_burn_share_pct": None,
        "active_monthly_spend": None,
        "wall_clock_h": _r(d_full_50["primary_h"]),
        "wall_clock_p25_h": _r(d_full_25["primary_h"]),
        "wall_clock_p80_h": _r(d_full_80["primary_h"]),
        "dgx_single_stream_h": _r(d_full_50["single_h"]),
        "dgx_concurrent_h": _r(d_full_50["concurrent_h"]),
        "dgx_thinking_on_h": _r(d_full_50["thinking_on_h"]),
        "energy_kwh": _r(d_full_50["energy_kwh"]),
        "energy_cost": _r(d_full_50["energy_cost"]),
        "capex_cost": _r(d_full_50["capex_cost"]),
    }

    return [
        _cloud_row("Full Gemini", gem_tier, l2_google),
        _cloud_row("Full Claude", cld_tier, l2_anth),
        _mixed_row("Mixed Gemini + DGX", gem_tier, l2_google),
        _mixed_row("Mixed Claude + DGX", cld_tier, l2_anth),
        full_dgx_row,
    ]
