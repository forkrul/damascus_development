"""SQLite persistence and 0600/0700 cache lifecycle for Damascus assay."""

from __future__ import annotations

import os
import sqlite3
import stat
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "2"
DEFAULT_LOOKBACK_D = "548"

_ALLOWED_TABLES = frozenset(
    {"sync_meta", "repositories", "pull_requests", "spec_artifacts", "harness_sessions"}
)

_SPEC_ARTIFACT_MIGRATIONS: tuple[tuple[str, str], ...] = (
    ("hone_rounds", "INTEGER"),
    ("code_review_rating", "TEXT"),
    ("stall_count", "INTEGER"),
    ("micro_temper_count", "INTEGER"),
    ("bypass_count", "INTEGER"),
    ("quench_task_count", "INTEGER"),
    ("quench_retry_count", "INTEGER"),
    ("quench_waiver_count", "INTEGER"),
    ("freeze_exception_count", "INTEGER"),
)

_HARNESS_SESSION_MIGRATIONS: tuple[tuple[str, str], ...] = (
    ("stage", "TEXT NOT NULL DEFAULT 'unknown'"),
)

_DDL_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS sync_meta (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS repositories (
        repo_full_name TEXT PRIMARY KEY,
        default_branch TEXT,
        is_private INTEGER NOT NULL DEFAULT 1,
        pushed_at TEXT,
        last_synced_at TEXT,
        synced_since TEXT,
        watermark_merged_at TEXT,
        watermark_sha TEXT
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_repos_synced ON repositories (last_synced_at)",
    """
    CREATE TABLE IF NOT EXISTS pull_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        repo_full_name TEXT NOT NULL,
        pr_number INTEGER NOT NULL,
        title TEXT NOT NULL,
        branch TEXT,
        author TEXT,
        created_at TEXT NOT NULL,
        merged_at TEXT NOT NULL,
        wall_clock_h REAL NOT NULL DEFAULT 0.0,
        active_span_h REAL NOT NULL DEFAULT 0.0,
        files_changed INTEGER NOT NULL DEFAULT 0,
        additions INTEGER NOT NULL DEFAULT 0,
        deletions INTEGER NOT NULL DEFAULT 0,
        commit_count INTEGER NOT NULL DEFAULT 0,
        model_trailers TEXT NOT NULL DEFAULT '[]',
        ci_runs INTEGER NOT NULL DEFAULT 0,
        UNIQUE(repo_full_name, pr_number)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_pr_merged ON pull_requests (merged_at)",
    "CREATE INDEX IF NOT EXISTS idx_pr_branch ON pull_requests (repo_full_name, branch)",
    """
    CREATE TABLE IF NOT EXISTS spec_artifacts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        repo_full_name TEXT NOT NULL,
        pr_number INTEGER NOT NULL,
        spec_slug TEXT NOT NULL,
        prd_path TEXT,
        fr_count INTEGER,
        nfr_count INTEGER,
        entity_count INTEGER,
        operation_count INTEGER,
        task_count INTEGER,
        parallel_task_count INTEGER,
        ux_task_count INTEGER,
        file_touch_count INTEGER,
        spec_words INTEGER,
        has_triplet INTEGER NOT NULL DEFAULT 0,
        temper_rounds INTEGER,
        review_rating TEXT,
        has_quench_log INTEGER NOT NULL DEFAULT 0,
        hone_rounds INTEGER,
        code_review_rating TEXT,
        stall_count INTEGER,
        micro_temper_count INTEGER,
        bypass_count INTEGER,
        quench_task_count INTEGER,
        quench_retry_count INTEGER,
        quench_waiver_count INTEGER,
        freeze_exception_count INTEGER,
        UNIQUE(repo_full_name, pr_number, spec_slug)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS harness_sessions (
        session_hash TEXT PRIMARY KEY,
        harness TEXT NOT NULL,
        provider TEXT NOT NULL,
        model_id TEXT NOT NULL,
        repo_full_name TEXT,
        branch TEXT,
        pr_number INTEGER,
        join_confidence TEXT NOT NULL,
        started_at TEXT NOT NULL,
        duration_s REAL NOT NULL DEFAULT 0.0,
        input_tokens INTEGER NOT NULL DEFAULT 0,
        cached_input_tokens INTEGER NOT NULL DEFAULT 0,
        output_tokens INTEGER NOT NULL DEFAULT 0,
        reasoning_tokens INTEGER NOT NULL DEFAULT 0,
        source_file TEXT NOT NULL,
        stage TEXT NOT NULL DEFAULT 'unknown'
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_sess_repo ON harness_sessions (repo_full_name, started_at)",
    "CREATE INDEX IF NOT EXISTS idx_sess_pr ON harness_sessions (repo_full_name, pr_number)",
    "CREATE INDEX IF NOT EXISTS idx_sess_prov ON harness_sessions (provider, started_at)",
]

_POST_MIGRATION_DDL = [
    "CREATE INDEX IF NOT EXISTS idx_sess_stage ON harness_sessions (stage, started_at)",
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso_dt(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def resolve_cache_db_path(db_path: str | Path | None = None) -> Path:
    if db_path:
        return Path(db_path).expanduser()
    xdg = os.environ.get("XDG_CACHE_HOME", "").strip()
    base = Path(xdg).expanduser() if xdg else Path.home() / ".cache"
    return base / "damascus" / "costing.db"


def ensure_secure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    os.chmod(path, 0o700)


def enforce_mode_0600(path: Path) -> None:
    if path.exists():
        os.chmod(path, 0o600)


def check_file_permissions(path: Path) -> list[str]:
    if not path.exists():
        return []
    mode = stat.S_IMODE(path.stat().st_mode)
    if (mode & 0o077) != 0:
        return [f"Insecure permissions {oct(mode)} on {path}; expected 0600"]
    return []


def table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    """Return existing column names for an allowlisted assay table."""
    if table not in _ALLOWED_TABLES:
        raise ValueError(f"Unsupported table name: {table}")
    return {str(row[1]) for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def _migrate_table_columns(
    conn: sqlite3.Connection, table: str, columns: tuple[tuple[str, str], ...]
) -> None:
    if table not in _ALLOWED_TABLES:
        raise ValueError(f"Unsupported table name: {table}")
    existing = table_columns(conn, table)
    for col_name, col_def in columns:
        if col_name not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")


def init_db(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = resolve_cache_db_path(db_path)
    ensure_secure_dir(path.parent)
    fd = os.open(str(path), os.O_CREAT | os.O_RDWR, 0o600)
    os.close(fd)
    enforce_mode_0600(path)

    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=DELETE")
    conn.execute("PRAGMA foreign_keys=ON")
    for stmt in _DDL_STATEMENTS:
        conn.execute(stmt)

    _migrate_table_columns(conn, "spec_artifacts", _SPEC_ARTIFACT_MIGRATIONS)
    _migrate_table_columns(conn, "harness_sessions", _HARNESS_SESSION_MIGRATIONS)
    for stmt in _POST_MIGRATION_DDL:
        conn.execute(stmt)

    now = utc_now_iso()
    set_sync_meta(conn, "schema_version", SCHEMA_VERSION, now)
    conn.execute(
        "INSERT OR IGNORE INTO sync_meta (key, value, updated_at) VALUES (?, ?, ?)",
        ("default_lookback_d", DEFAULT_LOOKBACK_D, now),
    )
    conn.commit()
    enforce_mode_0600(path)
    return conn


def open_readonly_db(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{db_path.resolve()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def get_sync_meta(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM sync_meta WHERE key = ?", (key,)).fetchone()
    return str(row[0]) if row is not None else None


def set_sync_meta(
    conn: sqlite3.Connection, key: str, value: str, updated_at: str | None = None
) -> None:
    ts = updated_at or utc_now_iso()
    conn.execute(
        """
        INSERT INTO sync_meta (key, value, updated_at)
        VALUES (?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
        """,
        (key, value, ts),
    )


def get_db_status_metrics(
    db_path: Path, as_of: str | None = None, stale_cache_days: int = 7
) -> dict[str, Any]:
    path = Path(db_path)
    if not path.is_file():
        return {
            "db_exists": False,
            "db_path": str(path),
            "db_size_kb": 0.0,
            "cache_age_d": None,
            "stale_warning": False,
            "permission_warnings": [],
            "repo_count": 0,
            "n_timeline": 0,
            "n_tokens": 0,
            "n_tokens_by_harness": {},
        }

    perm_warnings = check_file_permissions(path)
    size_kb = round(path.stat().st_size / 1000.0, 2)
    ref_dt = parse_iso_dt(as_of) if as_of else datetime.now(timezone.utc)

    conn = open_readonly_db(path)
    try:
        repo_count = int(conn.execute("SELECT COUNT(*) FROM repositories").fetchone()[0])
        n_timeline = int(conn.execute("SELECT COUNT(*) FROM pull_requests").fetchone()[0])
        n_tokens = int(
            conn.execute(
                """
                SELECT COUNT(DISTINCT repo_full_name || '#' || pr_number)
                FROM harness_sessions
                WHERE pr_number IS NOT NULL
                  AND join_confidence IN ('exact_branch', 'repo_window')
                """
            ).fetchone()[0]
        )
        harness_rows = conn.execute(
            "SELECT harness, COUNT(*) AS cnt FROM harness_sessions GROUP BY harness ORDER BY harness"
        ).fetchall()
        n_tokens_by_harness = {str(r["harness"]): int(r["cnt"]) for r in harness_rows}

        candidates: list[datetime] = []
        for meta_key in ("last_gh_sync_at", "last_logs_sync_at"):
            val = get_sync_meta(conn, meta_key)
            if val:
                candidates.append(parse_iso_dt(val))
        repo_max = conn.execute("SELECT MAX(last_synced_at) FROM repositories").fetchone()[0]
        if repo_max:
            candidates.append(parse_iso_dt(str(repo_max)))

        if candidates:
            latest_dt = max(candidates)
            cache_age_d = round(max(0.0, (ref_dt - latest_dt).total_seconds() / 86400.0), 2)
            stale_warning = cache_age_d > float(stale_cache_days)
        else:
            cache_age_d = None
            stale_warning = False
    finally:
        conn.close()

    return {
        "db_exists": True,
        "db_path": str(path),
        "db_size_kb": size_kb,
        "cache_age_d": cache_age_d,
        "stale_warning": stale_warning,
        "permission_warnings": perm_warnings,
        "repo_count": repo_count,
        "n_timeline": n_timeline,
        "n_tokens": n_tokens,
        "n_tokens_by_harness": n_tokens_by_harness,
    }
