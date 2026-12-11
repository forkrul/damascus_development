"""Local harness token-log harvester for Claude, AGY, OpenCode, and DGX Spark."""

from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import sqlite3
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import db

VALID_HARNESSES = ("claude", "agy", "opencode", "dgx")
VALID_STAGES = ("planning", "temper", "quench", "hone", "unknown")
_REMOTE_RE = re.compile(r"[:/]([^/:]+/[^/]+?)(?:\.git)?/?$")

_STAGE_EVIDENCE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "planning",
        re.compile(r"(?:^|[\s(\[\"'`])/(?:forge|prd-authoring|anvil|speckit-decomposition)(?=$|[\s.,:;)\]\"'`])"),
    ),
    (
        "planning",
        re.compile(r"(?:^|[\s(\[\"'`/\\])skills/(?:forge|prd-authoring|anvil|speckit-decomposition)/SKILL\.md\b"),
    ),
    (
        "temper",
        re.compile(r"(?:^|[\s(\[\"'`])/(?:temper|adversarial-review-loop)(?=$|[\s.,:;)\]\"'`])"),
    ),
    (
        "temper",
        re.compile(r"(?:^|[\s(\[\"'`/\\])(?:skills/(?:temper|adversarial-review-loop)/SKILL\.md|agents/temper-critic\.md)\b"),
    ),
    (
        "quench",
        re.compile(r"(?:^|[\s(\[\"'`])/(?:quench|bdd-tdd-execution)(?=$|[\s.,:;)\]\"'`])"),
    ),
    (
        "quench",
        re.compile(
            r"(?:^|[\s(\[\"'`/\\])(?:skills/(?:quench|bdd-tdd-execution)/SKILL\.md|"
            r"agents/(?:bdd-scenario-writer|tdd-test-generator|playwright-e2e-tester|fastapi-implementer|labcoat)\.md)\b"
        ),
    ),
    (
        "hone",
        re.compile(r"(?:^|[\s(\[\"'`])/(?:hone|code-review-loop)(?=$|[\s.,:;)\]\"'`])"),
    ),
    (
        "hone",
        re.compile(r"(?:^|[\s(\[\"'`/\\])(?:skills/(?:hone|code-review-loop)/SKILL\.md|agents/hone-critic\.md)\b"),
    ),
    (
        "smithy",
        re.compile(r"(?:^|[\s(\[\"'`])/(?:smithy|spdd-pipeline)(?=$|[\s.,:;)\]\"'`])"),
    ),
    (
        "smithy",
        re.compile(r"(?:^|[\s(\[\"'`/\\])skills/(?:smithy|spdd-pipeline)/SKILL\.md\b"),
    ),
)

_EXPLICIT_STAGE_MAP = {
    "planning": "planning",
    "forge": "planning",
    "anvil": "planning",
    "smithy": "planning",
    "temper": "temper",
    "quench": "quench",
    "hone": "hone",
}


def detect_spdd_stage(texts: list[str], explicit_stage: str | None = None) -> str:
    """Attribute an SPDD stage strictly from explicit commands/skill-file reads, else 'unknown'."""
    if isinstance(explicit_stage, str) and explicit_stage.strip().lower() in _EXPLICIT_STAGE_MAP:
        return _EXPLICIT_STAGE_MAP[explicit_stage.strip().lower()]

    counts = {"planning": 0, "temper": 0, "quench": 0, "hone": 0}
    smithy_hits = 0
    for txt in texts:
        if not txt:
            continue
        for bucket, pat in _STAGE_EVIDENCE_PATTERNS:
            hits = len(pat.findall(txt))
            if hits:
                if bucket == "smithy":
                    smithy_hits += hits
                else:
                    counts[bucket] += hits

    best_stage = "unknown"
    best_count = 0
    for st in ("hone", "quench", "temper", "planning"):
        if counts[st] > best_count:
            best_count = counts[st]
            best_stage = st
    if best_count > 0:
        return best_stage
    if smithy_hits > 0:
        return "planning"
    return "unknown"


def _collect_evidence_texts(obj: Any, out: list[str], depth: int = 0) -> None:
    if depth > 5 or obj is None:
        return
    if isinstance(obj, str):
        if obj:
            out.append(obj)
        return
    if isinstance(obj, list):
        for item in obj:
            _collect_evidence_texts(item, out, depth + 1)
        return
    if isinstance(obj, dict):
        for key in (
            "content",
            "prompt",
            "text",
            "file_path",
            "path",
            "input",
            "tool_input",
            "arguments",
            "command",
            "messages",
            "message",
            "step",
            "user_input",
            "title",
        ):
            if key in obj:
                _collect_evidence_texts(obj[key], out, depth + 1)


def map_model_to_provider(model_id: str) -> str:
    low = (model_id or "").lower()
    if "claude" in low or "anthropic/" in low:
        return "anthropic"
    if "gemini" in low or "google/" in low:
        return "google"
    if "qwen" in low or "dgx" in low or "local" in low or "llama" in low:
        return "local_dgx"
    return "other"


def hash_session_id(harness: str, raw_session_id: str, model_id: str) -> str:
    raw = f"{harness}:{raw_session_id}:{model_id}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def resolve_log_sources(
    pricing_cfg: dict[str, Any], log_dirs: list[str] | None = None
) -> dict[str, list[str]]:
    base = {
        h: list((pricing_cfg.get("log_sources") or {}).get(h) or [])
        for h in VALID_HARNESSES
    }
    if not log_dirs:
        return base

    overridden: set[str] = set()
    for item in log_dirs:
        if "=" not in item:
            raise ValueError(f"Invalid --log-dir '{item}'; expected harness=PATH.")
        harness, raw_path = item.split("=", 1)
        harness = harness.strip().lower()
        if harness not in VALID_HARNESSES:
            raise ValueError(
                f"Unknown harness '{harness}' in --log-dir; expected one of {', '.join(VALID_HARNESSES)}."
            )
        if harness not in overridden:
            base[harness] = []
            overridden.add(harness)
        base[harness].append(raw_path.strip())
    return base


def _expand_paths(harness: str, patterns: list[str]) -> tuple[list[Path], int]:
    found: list[Path] = []
    seen: set[Path] = set()
    missing = 0
    for pat in patterns:
        expanded = os.path.expandvars(os.path.expanduser(pat))
        if "$" in expanded:
            missing += 1
            continue
        p = Path(expanded)
        if any(ch in expanded for ch in ("*", "?", "[")):
            matches = sorted(Path(m) for m in glob.glob(expanded, recursive=True))
            if not matches:
                missing += 1
            for m in matches:
                if m.is_file() and m not in seen:
                    seen.add(m)
                    found.append(m)
        elif p.is_file():
            if p not in seen:
                seen.add(p)
                found.append(p)
        elif p.is_dir():
            if harness in ("claude", "dgx"):
                candidates = sorted(p.glob("*.jsonl")) + sorted(p.glob("*/*.jsonl"))
            elif harness == "agy":
                candidates = sorted(p.rglob("transcript.jsonl"))
            else:
                db_cand = p / "opencode.db"
                candidates = [db_cand] if db_cand.is_file() else []
            if not candidates:
                missing += 1
            for c in candidates:
                if c.is_file() and c not in seen:
                    seen.add(c)
                    found.append(c)
        else:
            missing += 1
    return found, missing


def _parse_ts(val: Any) -> datetime | None:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        sec = float(val) / 1000.0 if float(val) >= 1e12 else float(val)
        return datetime.fromtimestamp(sec, tz=timezone.utc)
    if isinstance(val, str) and val.strip():
        try:
            return db.parse_iso_dt(val)
        except ValueError:
            return None
    return None


def _extract_agy_conv_id(path: Path) -> str:
    parts = path.parts
    if "brain" in parts:
        idx = parts.index("brain")
        if idx + 1 < len(parts):
            return parts[idx + 1]
    if len(parts) >= 4 and path.parent.name == "logs" and path.parent.parent.name == ".system_generated":
        return path.parent.parent.parent.name
    return path.parent.name


def _parse_claude_file(path: Path) -> tuple[list[dict[str, Any]], int]:
    malformed = 0
    by_req: dict[tuple[str, str], dict[str, Any]] = {}
    ts_by_session: dict[tuple[str, str], list[datetime]] = {}
    stage_texts_by_sid: dict[str, list[str]] = {}
    explicit_stage_by_sid: dict[str, str] = {}
    fallback_idx = 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            malformed += 1
            continue
        if not isinstance(obj, dict):
            malformed += 1
            continue
        sid = str(obj.get("sessionId") or path.stem)
        _collect_evidence_texts(obj, stage_texts_by_sid.setdefault(sid, []))
        if isinstance(obj.get("stage"), str) and sid not in explicit_stage_by_sid:
            explicit_stage_by_sid[sid] = obj["stage"]
        msg = obj.get("message")
        usage = msg.get("usage") if isinstance(msg, dict) else None
        if not isinstance(usage, dict):
            continue  # valid non-usage JSON event (user/system)
        model = str(msg.get("model") or "unknown")
        req_id = str(obj.get("requestId") or f"_line_{fallback_idx}")
        fallback_idx += 1
        uncached = int(usage.get("input_tokens") or 0)
        cache_read = int(usage.get("cache_read_input_tokens") or 0)
        cache_create = int(usage.get("cache_creation_input_tokens") or 0)
        out_tok = int(usage.get("output_tokens") or 0)
        ts = _parse_ts(obj.get("timestamp"))
        if ts is not None:
            ts_by_session.setdefault((sid, model), []).append(ts)
        key = (sid, req_id)
        prev = by_req.get(key)
        if prev is None or out_tok >= prev["output_tokens"]:
            by_req[key] = {
                "session_id": sid,
                "model_id": model,
                "cwd": obj.get("cwd"),
                "branch": obj.get("gitBranch"),
                "repo": obj.get("repo"),
                "ts": ts,
                "input_tokens": uncached + cache_read + cache_create,
                "cached_input_tokens": cache_read,
                "output_tokens": out_tok,
                "reasoning_tokens": int(usage.get("reasoning_tokens") or 0),
            }

    agg: dict[tuple[str, str], dict[str, Any]] = {}
    for ev in by_req.values():
        k = (ev["session_id"], ev["model_id"])
        rec = agg.setdefault(
            k,
            {
                "harness": "claude",
                "raw_session_id": ev["session_id"],
                "model_id": ev["model_id"],
                "cwd": ev["cwd"],
                "branch": ev["branch"],
                "repo": ev["repo"],
                "timestamps": list(ts_by_session.get(k, [])),
                "input_tokens": 0,
                "cached_input_tokens": 0,
                "output_tokens": 0,
                "reasoning_tokens": 0,
                "source_file": path.name,
                "stage": detect_spdd_stage(
                    stage_texts_by_sid.get(ev["session_id"], []),
                    explicit_stage_by_sid.get(ev["session_id"]),
                ),
            },
        )
        if ev["ts"] is not None and ev["ts"] not in rec["timestamps"]:
            rec["timestamps"].append(ev["ts"])
        rec["cwd"] = rec["cwd"] or ev["cwd"]
        rec["branch"] = rec["branch"] or ev["branch"]
        rec["repo"] = rec["repo"] or ev["repo"]
        rec["input_tokens"] += ev["input_tokens"]
        rec["cached_input_tokens"] += ev["cached_input_tokens"]
        rec["output_tokens"] += ev["output_tokens"]
        rec["reasoning_tokens"] += ev["reasoning_tokens"]

    out: list[dict[str, Any]] = []
    for rec in agg.values():
        ts_list = rec.pop("timestamps")
        started_dt = min(ts_list) if ts_list else datetime.now(timezone.utc)
        dur = (max(ts_list) - min(ts_list)).total_seconds() if len(ts_list) >= 2 else 0.0
        rec["started_at"] = started_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        rec["duration_s"] = max(0.0, dur)
        out.append(rec)
    return out, malformed


def _parse_agy_file(path: Path) -> tuple[list[dict[str, Any]], int]:
    malformed = 0
    conv_id = _extract_agy_conv_id(path)
    agg: dict[str, dict[str, Any]] = {}
    stage_texts: list[str] = []
    explicit_stage: str | None = None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            malformed += 1
            continue
        if not isinstance(obj, dict):
            malformed += 1
            continue
        _collect_evidence_texts(obj, stage_texts)
        if isinstance(obj.get("stage"), str) and explicit_stage is None:
            explicit_stage = obj["stage"]
        if not (obj.get("input_tokens") or obj.get("output_tokens")):
            continue
        model = str(obj.get("model") or "unknown")
        rec = agg.setdefault(
            model,
            {
                "harness": "agy",
                "raw_session_id": conv_id,
                "model_id": model,
                "cwd": obj.get("cwd"),
                "branch": obj.get("branch"),
                "repo": obj.get("repo"),
                "timestamps": [],
                "input_tokens": 0,
                "cached_input_tokens": 0,
                "output_tokens": 0,
                "reasoning_tokens": 0,
                "source_file": path.name,
            },
        )
        ts = _parse_ts(obj.get("created_at"))
        if ts is not None:
            rec["timestamps"].append(ts)
        rec["cwd"] = rec["cwd"] or obj.get("cwd")
        rec["branch"] = rec["branch"] or obj.get("branch")
        rec["repo"] = rec["repo"] or obj.get("repo")
        rec["input_tokens"] += int(obj.get("input_tokens") or 0)
        rec["cached_input_tokens"] += int(obj.get("cache_read_tokens") or 0)
        rec["output_tokens"] += int(obj.get("output_tokens") or 0)
        rec["reasoning_tokens"] += int(obj.get("reasoning_tokens") or obj.get("thinking_tokens") or 0)

    detected_stage = detect_spdd_stage(stage_texts, explicit_stage)
    out: list[dict[str, Any]] = []
    for rec in agg.values():
        ts_list = rec.pop("timestamps")
        started_dt = min(ts_list) if ts_list else datetime.now(timezone.utc)
        dur = (max(ts_list) - min(ts_list)).total_seconds() if len(ts_list) >= 2 else 0.0
        rec["started_at"] = started_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        rec["duration_s"] = max(0.0, dur)
        rec["stage"] = detected_stage
        out.append(rec)
    return out, malformed


def _parse_opencode_db(path: Path) -> tuple[list[dict[str, Any]], int, list[str]]:
    warnings: list[str] = []
    try:
        oc = sqlite3.connect(f"file:{path.resolve()}?mode=ro&immutable=1", uri=True)
        oc.row_factory = sqlite3.Row
    except sqlite3.Error as exc:
        return [], 1, [f"Failed to open OpenCode DB {path}: {exc}"]

    try:
        cols = {str(r[1]) for r in oc.execute("PRAGMA table_info(session)").fetchall()}
        select_cols = [
            "id",
            "directory",
            "model",
            "tokens_input",
            "tokens_output",
            "tokens_reasoning",
            "tokens_cache_read",
            "tokens_cache_write",
            "time_created",
            "time_updated",
        ]
        opt_cols = [c for c in ("prompt", "title", "stage") if c in cols]
        rows = oc.execute(f"SELECT {', '.join(select_cols + opt_cols)} FROM session").fetchall()
    except sqlite3.OperationalError as exc:
        warnings.append(f"Skipped incompatible OpenCode DB {path}: {exc}")
        return [], 1, warnings
    finally:
        oc.close()

    out: list[dict[str, Any]] = []
    for r in rows:
        t_start = _parse_ts(r["time_created"]) or datetime.now(timezone.utc)
        t_end = _parse_ts(r["time_updated"]) or t_start
        dur = max(0.0, (t_end - t_start).total_seconds())
        uncached = int(r["tokens_input"] or 0)
        cache_read = int(r["tokens_cache_read"] or 0)
        cache_write = int(r["tokens_cache_write"] or 0)
        texts = [str(r[c]) for c in ("prompt", "title") if c in opt_cols and r[c]]
        explicit = str(r["stage"]) if "stage" in opt_cols and r["stage"] else None
        out.append(
            {
                "harness": "opencode",
                "raw_session_id": str(r["id"]),
                "model_id": str(r["model"] or "unknown"),
                "cwd": r["directory"],
                "branch": None,
                "repo": None,
                "started_at": t_start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "duration_s": dur,
                "input_tokens": uncached + cache_read + cache_write,
                "cached_input_tokens": cache_read,
                "output_tokens": int(r["tokens_output"] or 0),
                "reasoning_tokens": int(r["tokens_reasoning"] or 0),
                "source_file": path.name,
                "stage": detect_spdd_stage(texts, explicit),
            }
        )
    return out, 0, warnings


def _parse_dgx_file(path: Path) -> tuple[list[dict[str, Any]], int]:
    malformed = 0
    path_prefix = hashlib.sha256(str(path.resolve()).encode("utf-8")).hexdigest()[:8]
    agg: dict[tuple[str, str], dict[str, Any]] = {}
    stage_texts_by_key: dict[tuple[str, str], list[str]] = {}
    explicit_stage_by_key: dict[tuple[str, str], str] = {}
    for line_no, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            malformed += 1
            continue
        if not isinstance(obj, dict):
            malformed += 1
            continue
        if "prompt_tokens" not in obj and "completion_tokens" not in obj:
            continue
        sid = str(obj.get("session_id") or f"{path_prefix}:{line_no}")
        model = str(obj.get("model") or "local-model")
        k = (sid, model)
        _collect_evidence_texts(obj, stage_texts_by_key.setdefault(k, []))
        if isinstance(obj.get("stage"), str) and k not in explicit_stage_by_key:
            explicit_stage_by_key[k] = obj["stage"]
        prompt_tok = int(obj.get("prompt_tokens") or 0)
        cached_tok = min(int(obj.get("cached_tokens") or 0), prompt_tok)
        rec = agg.setdefault(
            k,
            {
                "harness": "dgx",
                "raw_session_id": sid,
                "model_id": model,
                "cwd": obj.get("cwd"),
                "branch": obj.get("branch"),
                "repo": obj.get("repo"),
                "timestamps": [],
                "explicit_dur": 0.0,
                "input_tokens": 0,
                "cached_input_tokens": 0,
                "output_tokens": 0,
                "reasoning_tokens": 0,
                "source_file": path.name,
            },
        )
        ts = _parse_ts(obj.get("timestamp"))
        if ts is not None:
            rec["timestamps"].append(ts)
        if obj.get("duration_s") is not None:
            rec["explicit_dur"] += float(obj["duration_s"])
        rec["cwd"] = rec["cwd"] or obj.get("cwd")
        rec["branch"] = rec["branch"] or obj.get("branch")
        rec["repo"] = rec["repo"] or obj.get("repo")
        rec["input_tokens"] += prompt_tok
        rec["cached_input_tokens"] += cached_tok
        rec["output_tokens"] += int(obj.get("completion_tokens") or 0)
        rec["reasoning_tokens"] += int(obj.get("reasoning_tokens") or 0)

    out: list[dict[str, Any]] = []
    for k, rec in agg.items():
        ts_list = rec.pop("timestamps")
        exp_dur = rec.pop("explicit_dur")
        started_dt = min(ts_list) if ts_list else datetime.now(timezone.utc)
        dur = exp_dur if exp_dur > 0.0 else ((max(ts_list) - min(ts_list)).total_seconds() if len(ts_list) >= 2 else 0.0)
        rec["started_at"] = started_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        rec["duration_s"] = max(0.0, dur)
        rec["stage"] = detect_spdd_stage(
            stage_texts_by_key.get(k, []),
            explicit_stage_by_key.get(k),
        )
        out.append(rec)
    return out, malformed


def _normalize_remote_url(url: str) -> str | None:
    m = _REMOTE_RE.search(url.strip())
    return m.group(1) if m else None


def _resolve_repo_name(
    explicit_repo: str | None,
    cwd: str | None,
    basename_map: dict[str, str],
    git_cache: dict[str, str | None],
    git_runner: Callable[..., subprocess.CompletedProcess],
) -> str | None:
    if explicit_repo and "/" in explicit_repo:
        return explicit_repo.strip()
    if cwd:
        if cwd not in git_cache:
            cwd_path = Path(cwd)
            resolved: str | None = None
            if cwd_path.is_dir():
                proc = git_runner(
                    ["git", "-C", str(cwd_path), "remote", "get-url", "origin"],
                    capture_output=True,
                    text=True,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    resolved = _normalize_remote_url(proc.stdout)
            git_cache[cwd] = resolved
        if git_cache[cwd]:
            return git_cache[cwd]
        base = Path(cwd).name
        if base in basename_map:
            return basename_map[base]
    return None


def _join_pr(
    prs_by_repo: dict[str, list[dict[str, Any]]],
    repo_full_name: str | None,
    branch: str | None,
    started_at: str,
) -> tuple[str, int | None]:
    if not repo_full_name or repo_full_name not in prs_by_repo:
        return "unmatched", None
    started_dt = db.parse_iso_dt(started_at)
    in_window = [
        pr
        for pr in prs_by_repo[repo_full_name]
        if (pr["created_dt"] - timedelta(hours=24)) <= started_dt <= (pr["merged_dt"] + timedelta(hours=1))
    ]
    if branch:
        branch_matches = [pr for pr in in_window if pr["branch"] == branch]
        if len(branch_matches) == 1:
            return "exact_branch", int(branch_matches[0]["pr_number"])
    if len(in_window) == 1:
        return "repo_window", int(in_window[0]["pr_number"])
    return "repo_only", None


def sync_local_logs(
    conn: sqlite3.Connection,
    pricing_cfg: dict[str, Any],
    log_dirs: list[str] | None = None,
    git_runner: Callable[..., subprocess.CompletedProcess] | None = None,
) -> dict[str, Any]:
    sources = resolve_log_sources(pricing_cfg, log_dirs)
    exec_git = git_runner or (lambda c, **kw: subprocess.run(c, check=False, **kw))

    # Build unique basename -> repo_full_name map from known repositories
    base_counts: dict[str, list[str]] = {}
    for row in conn.execute("SELECT repo_full_name FROM repositories").fetchall():
        full = str(row["repo_full_name"])
        base_counts.setdefault(full.split("/", 1)[-1], []).append(full)
    basename_map = {b: names[0] for b, names in base_counts.items() if len(names) == 1}

    prs_by_repo: dict[str, list[dict[str, Any]]] = {}
    for row in conn.execute(
        "SELECT repo_full_name, pr_number, branch, created_at, merged_at FROM pull_requests"
    ).fetchall():
        prs_by_repo.setdefault(str(row["repo_full_name"]), []).append(
            {
                "pr_number": int(row["pr_number"]),
                "branch": row["branch"],
                "created_dt": db.parse_iso_dt(str(row["created_at"])),
                "merged_dt": db.parse_iso_dt(str(row["merged_at"])),
            }
        )

    git_cache: dict[str, str | None] = {}
    sessions_upserted = 0
    malformed_skipped = 0
    missing_paths_skipped = 0
    warnings: list[str] = []

    for harness in VALID_HARNESSES:
        files, missing = _expand_paths(harness, sources.get(harness) or [])
        missing_paths_skipped += missing
        for path in files:
            if harness == "claude":
                parsed, bad = _parse_claude_file(path)
            elif harness == "agy":
                parsed, bad = _parse_agy_file(path)
            elif harness == "opencode":
                parsed, bad, w = _parse_opencode_db(path)
                warnings.extend(w)
            else:
                parsed, bad = _parse_dgx_file(path)
            malformed_skipped += bad

            for sess in parsed:
                repo_name = _resolve_repo_name(
                    sess.get("repo"), sess.get("cwd"), basename_map, git_cache, exec_git
                )
                join_conf, pr_num = _join_pr(
                    prs_by_repo, repo_name, sess.get("branch"), sess["started_at"]
                )
                s_hash = hash_session_id(harness, sess["raw_session_id"], sess["model_id"])
                provider = map_model_to_provider(sess["model_id"])
                stage = sess.get("stage") if sess.get("stage") in VALID_STAGES else "unknown"
                conn.execute(
                    """
                    INSERT INTO harness_sessions (
                        session_hash, harness, provider, model_id, repo_full_name, branch,
                        pr_number, join_confidence, started_at, duration_s,
                        input_tokens, cached_input_tokens, output_tokens, reasoning_tokens, source_file, stage
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(session_hash) DO UPDATE SET
                        provider = excluded.provider,
                        repo_full_name = excluded.repo_full_name,
                        branch = excluded.branch,
                        pr_number = excluded.pr_number,
                        join_confidence = excluded.join_confidence,
                        started_at = excluded.started_at,
                        duration_s = excluded.duration_s,
                        input_tokens = excluded.input_tokens,
                        cached_input_tokens = excluded.cached_input_tokens,
                        output_tokens = excluded.output_tokens,
                        reasoning_tokens = excluded.reasoning_tokens,
                        source_file = excluded.source_file,
                        stage = excluded.stage
                    """,
                    (
                        s_hash,
                        harness,
                        provider,
                        sess["model_id"],
                        repo_name,
                        sess.get("branch"),
                        pr_num,
                        join_conf,
                        sess["started_at"],
                        float(sess["duration_s"]),
                        int(sess["input_tokens"]),
                        int(sess["cached_input_tokens"]),
                        int(sess["output_tokens"]),
                        int(sess["reasoning_tokens"]),
                        sess["source_file"],
                        stage,
                    ),
                )
                sessions_upserted += 1

    db.set_sync_meta(conn, "last_logs_sync_at", db.utc_now_iso())
    conn.commit()
    return {
        "sessions_upserted": sessions_upserted,
        "malformed_skipped": malformed_skipped,
        "missing_paths_skipped": missing_paths_skipped,
        "warnings": warnings,
    }
