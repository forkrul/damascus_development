"""Incremental batched GitHub GraphQL harvester for organization repositories."""

from __future__ import annotations

import json
import re
import sqlite3
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import db
import md_parser

_MODEL_TRAILER_RE = re.compile(r"^\s*Model:\s*(.+?)\s*$", re.I | re.M)

_ORG_REPOS_QUERY = """
query($org: String!, $cursor: String) {
  rateLimit { remaining resetAt }
  organization(login: $org) {
    repositories(privacy: PRIVATE, first: 100, after: $cursor) {
      pageInfo { hasNextPage endCursor }
      nodes {
        nameWithOwner
        defaultBranchRef { name }
        isPrivate
        pushedAt
      }
    }
  }
}
"""

_SINGLE_REPO_QUERY = """
query($owner: String!, $name: String!) {
  rateLimit { remaining resetAt }
  repository(owner: $owner, name: $name) {
    nameWithOwner
    defaultBranchRef { name }
    isPrivate
    pushedAt
  }
}
"""

_PRS_QUERY = """
query($owner: String!, $name: String!, $cursor: String) {
  rateLimit { remaining resetAt }
  repository(owner: $owner, name: $name) {
    pullRequests(states: MERGED, first: 50, orderBy: {field: UPDATED_AT, direction: DESC}, after: $cursor) {
      pageInfo { hasNextPage endCursor }
      nodes {
        number
        title
        body
        author { login }
        headRefName
        createdAt
        updatedAt
        mergedAt
        mergeCommit {
          oid
          statusCheckRollup { contexts { totalCount } }
        }
        additions
        deletions
        changedFiles
        commits(last: 100) {
          totalCount
          nodes {
            commit {
              committedDate
              message
              statusCheckRollup { contexts { totalCount } }
            }
          }
        }
        files(first: 100) {
          nodes { path }
        }
      }
    }
  }
}
"""


class GhArgError(ValueError):
    exit_code = 1


class GhAuthError(RuntimeError):
    exit_code = 2


class GhRateLimitError(RuntimeError):
    exit_code = 3

    def __init__(self, message: str, remaining: int = 0, reset_in_s: float = 0.0) -> None:
        super().__init__(message)
        self.remaining = remaining
        self.reset_in_s = reset_in_s


class _Permission403Error(RuntimeError):
    pass


def _default_runner(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess:
    kwargs.setdefault("capture_output", True)
    kwargs.setdefault("text", True)
    kwargs.setdefault("check", False)
    return subprocess.run(cmd, **kwargs)


def _format_reset_delta(reset_at: str | None, now_dt: datetime) -> tuple[float, str]:
    if not reset_at:
        return 0.0, "0 s"
    delta_s = max(0.0, (db.parse_iso_dt(reset_at) - now_dt).total_seconds())
    if delta_s >= 120.0:
        return delta_s, f"{delta_s / 60.0:.1f} min"
    return delta_s, f"{int(round(delta_s))} s"


def _run_graphql(
    runner: Callable[..., subprocess.CompletedProcess],
    query: str,
    variables: dict[str, Any],
    now_dt: datetime,
    completed_repos: int,
    remaining_repos: int,
) -> dict[str, Any]:
    cmd = ["gh", "api", "graphql", "-f", f"query={query}"]
    for k, v in variables.items():
        if v is None:
            continue
        cmd.extend(["-f" if isinstance(v, str) else "-F", f"{k}={v}"])
    try:
        proc = runner(cmd, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise GhAuthError("gh CLI not found on PATH; install and authenticate with `gh auth login`.") from exc

    combined = f"{proc.stderr or ''}\n{proc.stdout or ''}".lower()
    if proc.returncode != 0:
        if "429" in combined or "rate limit" in combined or "x-ratelimit-remaining: 0" in combined:
            raise GhRateLimitError(
                f"GitHub API rate limit exhausted (remaining=0, reset unknown, reset in 60 min; "
                f"completed={completed_repos}, remaining_repos={remaining_repos}).",
                remaining=0,
                reset_in_s=3600.0,
            )
        if "403" in combined or "forbidden" in combined or "not accessible" in combined:
            raise _Permission403Error(proc.stderr or proc.stdout or "HTTP 403 Forbidden")
        raise GhAuthError(f"gh api graphql failed: {(proc.stderr or proc.stdout).strip()}")

    payload = json.loads(proc.stdout or "{}")
    data = payload.get("data") or {}
    rl = data.get("rateLimit") or {}
    if payload.get("errors"):
        err_msg = json.dumps(payload["errors"]).lower()
        if "rate limit" in err_msg or rl.get("remaining") == 0:
            sec, label = _format_reset_delta(rl.get("resetAt"), now_dt)
            raise GhRateLimitError(
                f"GitHub API rate limit exhausted (remaining={rl.get('remaining', 0)}, reset in {label}; "
                f"completed={completed_repos}, remaining_repos={remaining_repos}).",
                remaining=int(rl.get("remaining") or 0),
                reset_in_s=sec,
            )
    if rl.get("remaining") == 0:
        sec, label = _format_reset_delta(rl.get("resetAt"), now_dt)
        raise GhRateLimitError(
            f"GitHub API rate limit exhausted (remaining=0, reset in {label}; "
            f"completed={completed_repos}, remaining_repos={remaining_repos}).",
            remaining=0,
            reset_in_s=sec,
        )
    return data


def _fetch_blobs(
    runner: Callable[..., subprocess.CompletedProcess],
    owner: str,
    name: str,
    ref: str,
    paths: list[str],
    now_dt: datetime,
    completed_repos: int,
    remaining_repos: int,
) -> dict[str, str]:
    if not paths:
        return {}
    aliases = {f"f{i}": p for i, p in enumerate(paths)}
    fields = "\n".join(
        f'    {alias}: object(expression: "{ref}:{p}") {{ ... on Blob {{ text }} }}'
        for alias, p in aliases.items()
    )
    query = f"""
query($owner: String!, $name: String!) {{
  rateLimit {{ remaining resetAt }}
  repository(owner: $owner, name: $name) {{
{fields}
  }}
}}
"""
    data = _run_graphql(
        runner, query, {"owner": owner, "name": name}, now_dt, completed_repos, remaining_repos
    )
    repo_obj = data.get("repository") or {}
    out: dict[str, str] = {}
    for alias, p in aliases.items():
        blob = repo_obj.get(alias)
        if isinstance(blob, dict) and isinstance(blob.get("text"), str):
            out[p] = blob["text"]
    return out


def _extract_spdd_for_pr(
    runner: Callable[..., subprocess.CompletedProcess],
    owner: str,
    name: str,
    ref: str,
    file_paths: list[str],
    now_dt: datetime,
    completed_repos: int,
    remaining_repos: int,
) -> list[dict[str, Any]]:
    prd_paths = [p for p in file_paths if p.startswith(".prd/") and p.endswith(".md")]
    spec_dirs: dict[str, str] = {}
    for p in file_paths:
        if p.startswith("specs/"):
            parts = p.split("/")
            if len(parts) >= 3:
                spec_dir = f"specs/{parts[1]}"
                spec_dirs[md_parser.normalize_spec_slug(parts[1])] = spec_dir

    if not prd_paths and not spec_dirs:
        return []

    to_fetch: list[str] = list(prd_paths)
    for spec_dir in spec_dirs.values():
        for fn in (
            "spec.md",
            "plan.md",
            "tasks.md",
            "review.md",
            "quench-log.md",
            "code-review.md",
            "smithy-log.md",
        ):
            cand = f"{spec_dir}/{fn}"
            if cand not in to_fetch:
                to_fetch.append(cand)

    blobs = _fetch_blobs(runner, owner, name, ref, to_fetch, now_dt, completed_repos, remaining_repos)

    # Group PRD paths by normalized slug so PRD + triplet on the same PR merge cleanly
    grouped: dict[str, dict[str, Any]] = {}
    for prd_p in prd_paths:
        slug = md_parser.normalize_spec_slug(prd_p)
        grouped.setdefault(slug, {})["prd_path"] = prd_p
        grouped[slug]["prd_text"] = blobs.get(prd_p)
    for slug, spec_dir in spec_dirs.items():
        entry = grouped.setdefault(slug, {})
        entry["spec_dir"] = spec_dir
        entry["spec_text"] = blobs.get(f"{spec_dir}/spec.md")
        entry["plan_text"] = blobs.get(f"{spec_dir}/plan.md")
        entry["tasks_text"] = blobs.get(f"{spec_dir}/tasks.md")
        entry["review_text"] = blobs.get(f"{spec_dir}/review.md")
        entry["quench_log_text"] = blobs.get(f"{spec_dir}/quench-log.md")
        entry["code_review_text"] = blobs.get(f"{spec_dir}/code-review.md")
        entry["smithy_log_text"] = blobs.get(f"{spec_dir}/smithy-log.md")
        entry["has_quench_log"] = int(f"{spec_dir}/quench-log.md" in blobs or f"{spec_dir}/quench-log.md" in file_paths)

    snapshots: list[dict[str, Any]] = []
    for slug, entry in sorted(grouped.items()):
        has_any_text = any(
            isinstance(entry.get(k), str) and entry[k].strip()
            for k in ("prd_text", "spec_text", "plan_text", "tasks_text")
        )
        if not has_any_text:
            continue
        vec = md_parser.extract_complexity_from_texts(
            prd_text=entry.get("prd_text"),
            spec_text=entry.get("spec_text"),
            plan_text=entry.get("plan_text"),
            tasks_text=entry.get("tasks_text"),
        )
        churn = md_parser.extract_trail_churn_from_texts(
            spec_text=entry.get("spec_text"),
            review_text=entry.get("review_text"),
            code_review_text=entry.get("code_review_text"),
            quench_log_text=entry.get("quench_log_text"),
            smithy_log_text=entry.get("smithy_log_text"),
        )
        snapshots.append(
            {
                "spec_slug": slug or "prd",
                "prd_path": entry.get("prd_path"),
                "fr_count": vec["fr_count"],
                "nfr_count": vec["nfr_count"],
                "entity_count": vec["entity_count"],
                "operation_count": vec["operation_count"],
                "task_count": vec["task_count"],
                "parallel_task_count": vec["parallel_task_count"],
                "ux_task_count": vec["ux_task_count"],
                "file_touch_count": vec["file_touch_count"],
                "spec_words": vec["spec_words"],
                "has_triplet": vec["has_triplet"],
                "temper_rounds": churn["temper_rounds"],
                "review_rating": churn["review_rating"],
                "has_quench_log": int(entry.get("has_quench_log", 0)),
                "hone_rounds": churn["hone_rounds"],
                "code_review_rating": churn["code_review_rating"],
                "stall_count": churn["stall_count"],
                "micro_temper_count": churn["micro_temper_count"],
                "bypass_count": churn["bypass_count"],
                "quench_task_count": churn["quench_task_count"],
                "quench_retry_count": churn["quench_retry_count"],
                "quench_waiver_count": churn["quench_waiver_count"],
                "freeze_exception_count": churn["freeze_exception_count"],
            }
        )
    return snapshots


def sync_github_history(
    conn: sqlite3.Connection,
    org: str | None = None,
    months: int | None = None,
    since: str | None = None,
    repo: str | None = None,
    full: bool = False,
    runner: Callable[..., subprocess.CompletedProcess] | None = None,
    now_dt: datetime | None = None,
) -> dict[str, Any]:
    if not org and not repo:
        raise GhArgError("Pass --org <org>, --repo <owner/name>, or set default_org in pricing.json.")
    if months is not None and since is not None:
        raise GhArgError("Cannot pass both --months and --since.")

    ref_now = now_dt or datetime.now(timezone.utc)
    if since is not None:
        since_dt = db.parse_iso_dt(since if "T" in since else f"{since}T00:00:00Z")
    else:
        m = 18 if months is None else int(months)
        if m <= 0:
            raise GhArgError("--months must be positive.")
        since_dt = ref_now - timedelta(days=round(m * 30.44))
    req_since_iso = since_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    exec_fn = runner or _default_runner
    try:
        auth = exec_fn(["gh", "auth", "status"], capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise GhAuthError("gh CLI not installed; cannot verify authentication.") from exc
    if auth.returncode != 0:
        raise GhAuthError(
            f"gh auth status failed ({(auth.stderr or auth.stdout).strip()}). Run `gh auth login` first."
        )

    repos: list[dict[str, Any]] = []
    if repo:
        if "/" not in repo:
            raise GhArgError(f"Expected --repo in owner/name format, got: {repo}")
        owner, name = repo.split("/", 1)
        data = _run_graphql(exec_fn, _SINGLE_REPO_QUERY, {"owner": owner, "name": name}, ref_now, 0, 1)
        if data.get("repository"):
            repos.append(data["repository"])
    else:
        cursor = None
        while True:
            data = _run_graphql(exec_fn, _ORG_REPOS_QUERY, {"org": org, "cursor": cursor}, ref_now, 0, len(repos))
            conn_obj = (data.get("organization") or {}).get("repositories") or {}
            repos.extend(conn_obj.get("nodes") or [])
            page = conn_obj.get("pageInfo") or {}
            if not page.get("hasNextPage"):
                break
            cursor = page.get("endCursor")

    repos_synced = 0
    prs_upserted = 0
    repos_skipped_403 = 0
    warnings: list[str] = []

    for idx, rnode in enumerate(repos):
        full_name = rnode["nameWithOwner"]
        owner, name = full_name.split("/", 1)
        default_branch = (rnode.get("defaultBranchRef") or {}).get("name") or "master"
        is_private = 1 if rnode.get("isPrivate", True) else 0
        pushed_at = rnode.get("pushedAt")

        existing = conn.execute(
            "SELECT synced_since, watermark_merged_at, watermark_sha FROM repositories WHERE repo_full_name = ?",
            (full_name,),
        ).fetchone()
        existing_synced_since = existing["synced_since"] if existing else None
        existing_wm = existing["watermark_merged_at"] if existing else None
        existing_sha = existing["watermark_sha"] if existing else None

        is_backfill = bool(existing_synced_since and req_since_iso < existing_synced_since)
        if full or existing_synced_since is None or is_backfill:
            effective_since = req_since_iso
        else:
            effective_since = existing_wm or req_since_iso

        max_seen_merged: str | None = existing_wm
        max_seen_sha: str | None = existing_sha

        try:
            cursor = None
            stop_repo = False
            while not stop_repo:
                remaining_repos = max(0, len(repos) - idx)
                data = _run_graphql(
                    exec_fn,
                    _PRS_QUERY,
                    {"owner": owner, "name": name, "cursor": cursor},
                    ref_now,
                    repos_synced,
                    remaining_repos,
                )
                pr_conn = (data.get("repository") or {}).get("pullRequests") or {}
                nodes = pr_conn.get("nodes") or []
                for node in nodes:
                    updated_at = node.get("updatedAt") or ""
                    if updated_at and updated_at < effective_since:
                        stop_repo = True
                        break
                    merged_at = node.get("mergedAt")
                    if not merged_at:
                        continue
                    if not is_backfill and not full and existing_wm:
                        if merged_at <= existing_wm:
                            continue
                    if merged_at < req_since_iso:
                        continue

                    created_dt = db.parse_iso_dt(node["createdAt"])
                    merged_dt = db.parse_iso_dt(merged_at)
                    wall_clock_h = max(0.0, (merged_dt - created_dt).total_seconds() / 3600.0)

                    commits_obj = node.get("commits") or {}
                    commit_total = int(commits_obj.get("totalCount") or 0)
                    commit_nodes = [
                        (c or {}).get("commit") or {} for c in (commits_obj.get("nodes") or [])
                    ]
                    commit_dates = [
                        db.parse_iso_dt(c["committedDate"])
                        for c in commit_nodes
                        if c.get("committedDate")
                    ]
                    if commit_total > 1 and len(commit_dates) >= 2:
                        active_span_h = max(
                            0.0, (max(commit_dates) - min(commit_dates)).total_seconds() / 3600.0
                        )
                    else:
                        active_span_h = wall_clock_h

                    trailers: list[str] = []
                    seen_trailers: set[str] = set()
                    for txt in [*(c.get("message") or "" for c in commit_nodes), node.get("body") or ""]:
                        for match in _MODEL_TRAILER_RE.findall(txt):
                            val = match.strip()
                            if val and val not in seen_trailers:
                                seen_trailers.add(val)
                                trailers.append(val)

                    merge_commit = node.get("mergeCommit") or {}
                    merge_oid = merge_commit.get("oid")
                    rollup = merge_commit.get("statusCheckRollup")
                    if rollup is None and commit_nodes:
                        rollup = commit_nodes[-1].get("statusCheckRollup")
                    ci_runs = int(((rollup or {}).get("contexts") or {}).get("totalCount") or 0)

                    author = ((node.get("author") or {}).get("login")) or "unknown"
                    pr_num = int(node["number"])
                    conn.execute(
                        """
                        INSERT INTO pull_requests (
                            repo_full_name, pr_number, title, branch, author, created_at, merged_at,
                            wall_clock_h, active_span_h, files_changed, additions, deletions,
                            commit_count, model_trailers, ci_runs
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(repo_full_name, pr_number) DO UPDATE SET
                            title = excluded.title,
                            branch = excluded.branch,
                            author = excluded.author,
                            merged_at = excluded.merged_at,
                            wall_clock_h = excluded.wall_clock_h,
                            active_span_h = excluded.active_span_h,
                            files_changed = excluded.files_changed,
                            additions = excluded.additions,
                            deletions = excluded.deletions,
                            commit_count = excluded.commit_count,
                            model_trailers = excluded.model_trailers,
                            ci_runs = excluded.ci_runs
                        """,
                        (
                            full_name,
                            pr_num,
                            node.get("title") or f"PR #{pr_num}",
                            node.get("headRefName"),
                            author,
                            node["createdAt"],
                            merged_at,
                            wall_clock_h,
                            active_span_h,
                            int(node.get("changedFiles") or 0),
                            int(node.get("additions") or 0),
                            int(node.get("deletions") or 0),
                            commit_total,
                            json.dumps(trailers),
                            ci_runs,
                        ),
                    )
                    prs_upserted += 1

                    file_paths = [
                        (f or {}).get("path") or ""
                        for f in ((node.get("files") or {}).get("nodes") or [])
                    ]
                    ref = merge_oid or default_branch
                    for snap in _extract_spdd_for_pr(
                        exec_fn, owner, name, ref, file_paths, ref_now, repos_synced, remaining_repos
                    ):
                        conn.execute(
                            """
                            INSERT INTO spec_artifacts (
                                repo_full_name, pr_number, spec_slug, prd_path, fr_count, nfr_count,
                                entity_count, operation_count, task_count, parallel_task_count,
                                ux_task_count, file_touch_count, spec_words, has_triplet,
                                temper_rounds, review_rating, has_quench_log,
                                hone_rounds, code_review_rating, stall_count, micro_temper_count,
                                bypass_count, quench_task_count, quench_retry_count,
                                quench_waiver_count, freeze_exception_count
                            )
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            ON CONFLICT(repo_full_name, pr_number, spec_slug) DO UPDATE SET
                                prd_path = COALESCE(excluded.prd_path, spec_artifacts.prd_path),
                                fr_count = excluded.fr_count,
                                nfr_count = excluded.nfr_count,
                                entity_count = excluded.entity_count,
                                operation_count = excluded.operation_count,
                                task_count = excluded.task_count,
                                parallel_task_count = excluded.parallel_task_count,
                                ux_task_count = excluded.ux_task_count,
                                file_touch_count = excluded.file_touch_count,
                                spec_words = excluded.spec_words,
                                has_triplet = excluded.has_triplet,
                                temper_rounds = excluded.temper_rounds,
                                review_rating = excluded.review_rating,
                                has_quench_log = excluded.has_quench_log,
                                hone_rounds = excluded.hone_rounds,
                                code_review_rating = excluded.code_review_rating,
                                stall_count = excluded.stall_count,
                                micro_temper_count = excluded.micro_temper_count,
                                bypass_count = excluded.bypass_count,
                                quench_task_count = excluded.quench_task_count,
                                quench_retry_count = excluded.quench_retry_count,
                                quench_waiver_count = excluded.quench_waiver_count,
                                freeze_exception_count = excluded.freeze_exception_count
                            """,
                            (
                                full_name,
                                pr_num,
                                snap["spec_slug"],
                                snap["prd_path"],
                                snap["fr_count"],
                                snap["nfr_count"],
                                snap["entity_count"],
                                snap["operation_count"],
                                snap["task_count"],
                                snap["parallel_task_count"],
                                snap["ux_task_count"],
                                snap["file_touch_count"],
                                snap["spec_words"],
                                snap["has_triplet"],
                                snap["temper_rounds"],
                                snap["review_rating"],
                                snap["has_quench_log"],
                                snap["hone_rounds"],
                                snap["code_review_rating"],
                                snap["stall_count"],
                                snap["micro_temper_count"],
                                snap["bypass_count"],
                                snap["quench_task_count"],
                                snap["quench_retry_count"],
                                snap["quench_waiver_count"],
                                snap["freeze_exception_count"],
                            ),
                        )

                    if max_seen_merged is None or merged_at >= max_seen_merged:
                        max_seen_merged = merged_at
                        if merge_oid:
                            max_seen_sha = merge_oid

                page = pr_conn.get("pageInfo") or {}
                if not page.get("hasNextPage"):
                    break
                cursor = page.get("endCursor")

            new_synced_since = (
                min(existing_synced_since, req_since_iso) if existing_synced_since else req_since_iso
            )
            now_iso = ref_now.strftime("%Y-%m-%dT%H:%M:%SZ")
            conn.execute(
                """
                INSERT INTO repositories (
                    repo_full_name, default_branch, is_private, pushed_at,
                    last_synced_at, synced_since, watermark_merged_at, watermark_sha
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(repo_full_name) DO UPDATE SET
                    default_branch = excluded.default_branch,
                    is_private = excluded.is_private,
                    pushed_at = excluded.pushed_at,
                    last_synced_at = excluded.last_synced_at,
                    synced_since = excluded.synced_since,
                    watermark_merged_at = excluded.watermark_merged_at,
                    watermark_sha = excluded.watermark_sha
                """,
                (
                    full_name,
                    default_branch,
                    is_private,
                    pushed_at,
                    now_iso,
                    new_synced_since,
                    max_seen_merged,
                    max_seen_sha,
                ),
            )
            conn.commit()
            repos_synced += 1
        except _Permission403Error as exc:
            conn.rollback()
            repos_skipped_403 += 1
            warnings.append(f"Skipped {full_name} due to HTTP 403 permission error: {exc}")

    db.set_sync_meta(conn, "last_gh_sync_at", ref_now.strftime("%Y-%m-%dT%H:%M:%SZ"))
    conn.commit()
    return {
        "repos_synced": repos_synced,
        "prs_upserted": prs_upserted,
        "repos_skipped_403": repos_skipped_403,
        "warnings": warnings,
    }
