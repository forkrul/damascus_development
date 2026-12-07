"""Unit tests for skills/assay/scripts/harvester_gh.py."""

import json
import subprocess
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

try:
    import _assay_path  # noqa: F401
except ImportError:
    from tests import _assay_path  # noqa: F401

import db
import harvester_gh


def _mk_completed(stdout: str = "", stderr: str = "", returncode: int = 0):
    return subprocess.CompletedProcess(args=["gh"], returncode=returncode, stdout=stdout, stderr=stderr)


class AssayHarvesterGhTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "costing.db"
        self.conn = db.init_db(self.db_path)

    def tearDown(self) -> None:
        self.conn.close()
        self.tmp.cleanup()

    def test_auth_failure_and_arg_conflict(self) -> None:
        def fail_auth(cmd, **_kwargs):
            return _mk_completed(stderr="You are not logged into any GitHub hosts.", returncode=1)

        with self.assertRaises(harvester_gh.GhArgError):
            harvester_gh.sync_github_history(self.conn, runner=fail_auth)

        with self.assertRaises(harvester_gh.GhAuthError):
            harvester_gh.sync_github_history(self.conn, org="example-org", runner=fail_auth)

        with self.assertRaises(harvester_gh.GhArgError):
            harvester_gh.sync_github_history(
                self.conn, months=12, since="2026-01-01", runner=lambda c, **k: _mk_completed()
            )

    def test_initial_harvest_non_monotonic_pagination_and_spdd_blobs(self) -> None:
        now = datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc)

        def runner(cmd, **_kwargs):
            text = " ".join(cmd)
            if "auth status" in text:
                return _mk_completed(stdout="Logged in")
            if "organization(login:" in text:
                return _mk_completed(
                    stdout=json.dumps(
                        {
                            "data": {
                                "rateLimit": {"remaining": 4990, "resetAt": "2026-12-07T13:00:00Z"},
                                "organization": {
                                    "repositories": {
                                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                                        "nodes": [
                                            {
                                                "nameWithOwner": "example-org/alpha",
                                                "defaultBranchRef": {"name": "master"},
                                                "isPrivate": True,
                                                "pushedAt": "2026-12-06T00:00:00Z",
                                            }
                                        ],
                                    }
                                },
                            }
                        }
                    )
                )
            if "pullRequests(" in text:
                # Page 1 starts with an OLD merged PR that received a recent updatedAt comment,
                # followed by a newer merged PR; pagination MUST NOT stop early!
                if "cursor-p1" not in text:
                    return _mk_completed(
                        stdout=json.dumps(
                            {
                                "data": {
                                    "rateLimit": {"remaining": 4989, "resetAt": "2026-12-07T13:00:00Z"},
                                    "repository": {
                                        "pullRequests": {
                                            "pageInfo": {"hasNextPage": True, "endCursor": "cursor-p1"},
                                            "nodes": [
                                                {
                                                    "number": 5,
                                                    "title": "Ancient PR commented recently",
                                                    "body": "",
                                                    "author": None,
                                                    "headRefName": "old-branch",
                                                    "createdAt": "2024-01-01T00:00:00Z",
                                                    "updatedAt": "2026-12-06T12:00:00Z",
                                                    "mergedAt": "2024-02-01T00:00:00Z",
                                                    "mergeCommit": None,
                                                    "additions": 10,
                                                    "deletions": 2,
                                                    "changedFiles": 1,
                                                    "commits": {"totalCount": 1, "nodes": []},
                                                    "files": {"nodes": []},
                                                }
                                            ],
                                        }
                                    },
                                }
                            }
                        )
                    )
                return _mk_completed(
                    stdout=json.dumps(
                        {
                            "data": {
                                "rateLimit": {"remaining": 4988, "resetAt": "2026-12-07T13:00:00Z"},
                                "repository": {
                                    "pullRequests": {
                                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                                        "nodes": [
                                            {
                                                "number": 42,
                                                "title": "Add costing estimator",
                                                "body": "Implements assay.\nModel: Gemini 4 Neon (High)",
                                                "author": {"login": "alice"},
                                                "headRefName": "costing-estimate",
                                                "createdAt": "2026-11-01T00:00:00Z",
                                                "updatedAt": "2026-11-02T12:00:00Z",
                                                "mergedAt": "2026-11-02T00:00:00Z",
                                                "mergeCommit": {
                                                    "oid": "deadbeef1234",
                                                    "statusCheckRollup": {"contexts": {"totalCount": 4}},
                                                },
                                                "additions": 200,
                                                "deletions": 20,
                                                "changedFiles": 5,
                                                "commits": {
                                                    "totalCount": 1,
                                                    "nodes": [
                                                        {
                                                            "commit": {
                                                                "committedDate": "2026-11-01T12:00:00Z",
                                                                "message": "feat: add assay\n\nModel: Gemini 4 Neon (High)",
                                                                "statusCheckRollup": None,
                                                            }
                                                        }
                                                    ],
                                                },
                                                "files": {
                                                    "nodes": [
                                                        {"path": ".prd/001_demo.md"},
                                                        {"path": "specs/001-demo/tasks.md"},
                                                    ]
                                                },
                                            }
                                        ],
                                    }
                                },
                            }
                        }
                    )
                )
            if "object(expression:" in text:
                return _mk_completed(
                    stdout=json.dumps(
                        {
                            "data": {
                                "rateLimit": {"remaining": 4987, "resetAt": "2026-12-07T13:00:00Z"},
                                "repository": {
                                    "f0": {"text": "# PRD\n## Requirements\n- FR-1: a\n## Entities\n| N | D |\n|---|---|\n| E | x |\n"},
                                    "f1": {"text": "# Spec\n- **FR-001**: a\n### Key Entities\n- **E**: x\n"},
                                    "f2": {"text": "# Plan\n## Operations\n| O | I |\n|---|---|\n| run | x |\n"},
                                    "f3": {"text": "# Tasks\n- [x] T001 [P] Do `src/a.py`\n"},
                                    "f4": {"text": "# Review\n## Round 1 — 2026-11-01\n- Rating: A++\n"},
                                    "f5": {"text": "# Quench log\nGreen\n"},
                                },
                            }
                        }
                    )
                )
            raise AssertionError(f"Unexpected gh command: {text}")

        res = harvester_gh.sync_github_history(self.conn, org="example-org", months=18, runner=runner, now_dt=now)
        self.assertEqual(res["repos_synced"], 1)
        self.assertEqual(res["prs_upserted"], 1)
        pr = self.conn.execute("SELECT * FROM pull_requests WHERE pr_number = 42").fetchone()
        self.assertIsNotNone(pr)
        self.assertAlmostEqual(pr["wall_clock_h"], 24.0)
        # Single-commit PR falls back to wall_clock_h
        self.assertAlmostEqual(pr["active_span_h"], 24.0)
        self.assertEqual(pr["ci_runs"], 4)
        self.assertIn("Gemini 4 Neon (High)", json.loads(pr["model_trailers"]))

        spec_row = self.conn.execute("SELECT * FROM spec_artifacts WHERE pr_number = 42").fetchone()
        self.assertIsNotNone(spec_row)
        self.assertEqual(spec_row["spec_slug"], "demo")
        self.assertEqual(spec_row["has_triplet"], 1)
        self.assertEqual(spec_row["temper_rounds"], 1)
        self.assertEqual(spec_row["review_rating"], "A++")
        self.assertEqual(spec_row["has_quench_log"], 1)

    def test_backfill_wider_lookback_and_watermark_monotonicity(self) -> None:
        now = datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc)
        seen_cursors = []

        def mk_pr(num, updated, merged):
            return {
                "number": num,
                "title": f"PR {num}",
                "body": "",
                "author": {"login": "bob"},
                "headRefName": f"b-{num}",
                "createdAt": merged,
                "updatedAt": updated,
                "mergedAt": merged,
                "mergeCommit": {"oid": f"sha{num}", "statusCheckRollup": None},
                "additions": 5,
                "deletions": 1,
                "changedFiles": 1,
                "commits": {
                    "totalCount": 2,
                    "nodes": [
                        {"commit": {"committedDate": "2026-10-01T00:00:00Z", "message": "c1", "statusCheckRollup": None}},
                        {"commit": {"committedDate": "2026-10-01T06:00:00Z", "message": "c2", "statusCheckRollup": None}},
                    ],
                },
                "files": {"nodes": []},
            }

        def runner(cmd, **_kwargs):
            text = " ".join(cmd)
            if "auth status" in text:
                return _mk_completed()
            if "pullRequests(" in text:
                seen_cursors.append(text)
                return _mk_completed(
                    stdout=json.dumps(
                        {
                            "data": {
                                "rateLimit": {"remaining": 4899, "resetAt": "2026-12-07T13:00:00Z"},
                                "repository": {
                                    "pullRequests": {
                                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                                        "nodes": [
                                            mk_pr(10, "2026-11-15T00:00:00Z", "2026-11-15T00:00:00Z"),
                                            mk_pr(9, "2025-10-01T00:00:00Z", "2025-10-01T00:00:00Z"),
                                        ],
                                    }
                                },
                            }
                        }
                    )
                )
            if "repository(owner:" in text:
                return _mk_completed(
                    stdout=json.dumps(
                        {
                            "data": {
                                "rateLimit": {"remaining": 4900, "resetAt": "2026-12-07T13:00:00Z"},
                                "repository": {
                                    "nameWithOwner": "example-org/beta",
                                    "defaultBranchRef": {"name": "master"},
                                    "isPrivate": True,
                                    "pushedAt": "2026-12-07T00:00:00Z",
                                },
                            }
                        }
                    )
                )
            raise AssertionError(text)

        # First sync: 3 months -> only PR 10
        r1 = harvester_gh.sync_github_history(self.conn, repo="example-org/beta", months=3, runner=runner, now_dt=now)
        self.assertEqual(r1["prs_upserted"], 1)
        # Re-sync same 3 months -> strict > watermark_merged_at -> 0 upserted
        r2 = harvester_gh.sync_github_history(self.conn, repo="example-org/beta", months=3, runner=runner, now_dt=now)
        self.assertEqual(r2["prs_upserted"], 0)
        # Widen to 18 months -> backfills PR 9 without duplicating PR 10 or regressing watermark
        r3 = harvester_gh.sync_github_history(self.conn, repo="example-org/beta", months=18, runner=runner, now_dt=now)
        self.assertEqual(r3["prs_upserted"], 2)
        total_prs = self.conn.execute("SELECT COUNT(*) FROM pull_requests WHERE repo_full_name = 'example-org/beta'").fetchone()[0]
        self.assertEqual(total_prs, 2)
        wm = self.conn.execute("SELECT watermark_merged_at FROM repositories WHERE repo_full_name = 'example-org/beta'").fetchone()[0]
        self.assertEqual(wm, "2026-11-15T00:00:00Z")
        # --full forces re-upsert even inside narrow window
        r4 = harvester_gh.sync_github_history(self.conn, repo="example-org/beta", months=3, full=True, runner=runner, now_dt=now)
        self.assertEqual(r4["prs_upserted"], 1)

    def test_permission_403_skip_and_rate_limit_exit_3(self) -> None:
        now = datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc)

        def runner(cmd, **_kwargs):
            text = " ".join(cmd)
            if "auth status" in text:
                return _mk_completed()
            if "organization(login:" in text:
                return _mk_completed(
                    stdout=json.dumps(
                        {
                            "data": {
                                "rateLimit": {"remaining": 10, "resetAt": "2026-12-07T12:15:00Z"},
                                "organization": {
                                    "repositories": {
                                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                                        "nodes": [
                                            {"nameWithOwner": "example-org/ok", "defaultBranchRef": {"name": "master"}, "isPrivate": True, "pushedAt": "2026-12-06T00:00:00Z"},
                                            {"nameWithOwner": "example-org/forbidden", "defaultBranchRef": {"name": "master"}, "isPrivate": True, "pushedAt": "2026-12-06T00:00:00Z"},
                                            {"nameWithOwner": "example-org/ratelimited", "defaultBranchRef": {"name": "master"}, "isPrivate": True, "pushedAt": "2026-12-06T00:00:00Z"},
                                        ],
                                    }
                                },
                            }
                        }
                    )
                )
            if "name=ok" in text:
                return _mk_completed(
                    stdout=json.dumps(
                        {
                            "data": {
                                "rateLimit": {"remaining": 9, "resetAt": "2026-12-07T12:15:00Z"},
                                "repository": {"pullRequests": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []}},
                            }
                        }
                    )
                )
            if "name=forbidden" in text:
                return _mk_completed(stderr="HTTP 403 Forbidden: Resource not accessible by integration", returncode=1)
            if "name=ratelimited" in text:
                return _mk_completed(stderr="HTTP 403 API rate limit exceeded; X-RateLimit-Remaining: 0", returncode=1)
            return _mk_completed(stderr="unexpected", returncode=1)

        with self.assertRaises(harvester_gh.GhRateLimitError) as ctx:
            harvester_gh.sync_github_history(self.conn, org="example-org", runner=runner, now_dt=now)
        self.assertEqual(ctx.exception.exit_code, 3)
        self.assertIn("min", str(ctx.exception))
        # Completed repo 'example-org/ok' was committed before exit 3
        ok_repo = self.conn.execute("SELECT * FROM repositories WHERE repo_full_name = 'example-org/ok'").fetchone()
        self.assertIsNotNone(ok_repo)


if __name__ == "__main__":
    unittest.main()
