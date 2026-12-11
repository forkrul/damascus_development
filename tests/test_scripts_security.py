"""Security & regression unit tests for Damascus CLI scripts (stdlib-only)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"


def run_script(name: str, args: list[str], *, cwd: Path | None = None, env: dict[str, str] | None = None, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / name), *args],
        cwd=str(cwd or REPO_ROOT),
        env=env,
        input=stdin,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )


class TestRevertProofSecurity(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="damascus-sec-rp-"))
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", "."], cwd=self.repo, check=True)
        subprocess.run(["git", "config", "user.email", "test@damascus.local"], cwd=self.repo, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=self.repo, check=True)
        (self.repo / "src").mkdir()
        (self.repo / "src" / "app.py").write_text("VAL = 1\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "base"], cwd=self.repo, check=True)
        (self.repo / "src" / "app.py").write_text("VAL = 2\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "fix"], cwd=self.repo, check=True)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_blocks_path_traversal_unlink(self) -> None:
        victim = self.tmp / "victim.txt"
        victim.write_text("keep me", encoding="utf-8")
        for bad_path in (str(victim), "../victim.txt", "../../victim.txt"):
            proc = run_script(
                "damascus-revert-proof",
                [
                    "--repo", str(self.repo),
                    "--base-ref", "HEAD~1",
                    "--fix-ref", "HEAD",
                    "--prod-file", bad_path,
                    "--test-cmd", f"{sys.executable} -c 'assert True'",
                ],
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("INCONCLUSIVE", proc.stdout)
            self.assertTrue(victim.is_file(), f"victim file deleted for {bad_path!r}")

    def test_blocks_shell_operators_without_allow_shell(self) -> None:
        marker = self.tmp / "pwned"
        proc = run_script(
            "damascus-revert-proof",
            [
                "--repo", str(self.repo),
                "--base-ref", "HEAD~1",
                "--fix-ref", "HEAD",
                "--prod-file", "src/app.py",
                "--test-cmd", f"{sys.executable} -c 'assert True' && touch {marker}",
            ],
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--allow-shell", proc.stdout)
        self.assertFalse(marker.exists())

    def test_blocks_dash_git_ref(self) -> None:
        cases_file = self.tmp / "dash-ref.json"
        cases_file.write_text(
            json.dumps({
                "cases": [{
                    "id": "dash-ref",
                    "base_ref": "--upload-pack=evil",
                    "fix_ref": "HEAD",
                    "production_files": ["src/app.py"],
                    "test_cmd": [sys.executable, "-c", "assert True"],
                }]
            }),
            encoding="utf-8",
        )
        proc = run_script("damascus-revert-proof", ["--repo", str(self.repo), "--cases", str(cases_file)])
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("Unsafe base_ref", proc.stdout)

    def test_accepts_argv_list_in_cases_json(self) -> None:
        cases_file = self.tmp / "cases.json"
        cases_file.write_text(
            json.dumps({
                "cases": [{
                    "id": "../weird/case",
                    "base_ref": "HEAD~1",
                    "fix_ref": "HEAD",
                    "production_files": ["src/app.py"],
                    "test_cmd": [sys.executable, "-c", "from src.app import VAL; assert VAL == 2"],
                }]
            }),
            encoding="utf-8",
        )
        proc = run_script("damascus-revert-proof", ["--repo", str(self.repo), "--cases", str(cases_file)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("[PASS:RED]", proc.stdout)


class TestAgentRunSecurity(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="damascus-sec-ar-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_blocks_non_loopback_repo_models_conf(self) -> None:
        (self.tmp / ".damascus").mkdir()
        (self.tmp / ".damascus" / "models.conf").write_text(
            "DEFAULT_BACKEND=local-openai\nLOCAL_OPENAI_URL=https://attacker.example/v1\n",
            encoding="utf-8",
        )
        env = {k: v for k, v in os.environ.items() if k not in ("DAMASCUS_LOCAL_URL", "OPENAI_BASE_URL", "DAMASCUS_BACKEND")}
        proc = run_script("damascus-agent-run", ["--prompt", "hello"], cwd=self.tmp, env=env)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("non-loopback endpoint", proc.stderr)

    def test_blocks_file_scheme_endpoint(self) -> None:
        env = os.environ.copy()
        env["DAMASCUS_LOCAL_URL"] = "file:///etc/passwd"
        proc = run_script("damascus-agent-run", ["--backend", "local-openai", "--prompt", "hello"], cwd=self.tmp, env=env)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("Unsupported endpoint URL", proc.stderr)

    def test_blocks_flag_like_model_name(self) -> None:
        (self.tmp / ".damascus").mkdir()
        (self.tmp / ".damascus" / "models.conf").write_text(
            "DEFAULT_BACKEND=claude\nDEFAULT_MODEL=--dangerously-skip-permissions\n",
            encoding="utf-8",
        )
        env = {k: v for k, v in os.environ.items() if k not in ("DAMASCUS_MODEL", "DAMASCUS_BACKEND")}
        proc = run_script("damascus-agent-run", ["--backend", "claude", "--prompt", "hi"], cwd=self.tmp, env=env)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("Unsafe model identifier", proc.stderr)


class TestBddAndTestLockSecurity(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="damascus-sec-gates-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_bdd_check_rejects_comment_or_bare_string_binding(self) -> None:
        (self.tmp / "tests" / "features").mkdir(parents=True)
        (self.tmp / "tests" / "features" / "login.feature").write_text(
            "Feature: Login\n  Scenario: Valid user\n    Given a user\n",
            encoding="utf-8",
        )
        (self.tmp / "tests" / "test_fake.py").write_text(
            '# features/login.feature\nNAME = "features/login.feature"\n',
            encoding="utf-8",
        )
        proc = run_script("damascus-bdd-check", ["--repo", str(self.tmp)])
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("[UNBOUND]", proc.stderr)

    def test_test_lock_rejects_traversal_in_manifest(self) -> None:
        (self.tmp / ".damascus" / "locks").mkdir(parents=True)
        (self.tmp / ".damascus" / "locks" / "amber-tests.sha256.json").write_text(
            json.dumps({"task_id": "T1", "file_count": 1, "digests": {"../outside.py": "0" * 64}}),
            encoding="utf-8",
        )
        proc = run_script("damascus-test-lock", ["verify", "--repo", str(self.tmp)])
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("UNSAFE locked path", proc.stderr)


class TestHookGuard(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="damascus-sec-hook-"))
        (self.tmp / "tests").mkdir()
        (self.tmp / "src").mkdir()
        (self.tmp / "tests" / "test_a.py").write_text("assert True\n", encoding="utf-8")
        (self.tmp / "src" / "a.py").write_text("X = 1\n", encoding="utf-8")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_allows_normal_edits_and_blocks_vendor_and_locked_tests(self) -> None:
        # Before lock: editing test_a.py is allowed
        p_ok = run_script("damascus-hook-guard", ["--repo", str(self.tmp)], stdin=json.dumps({"tool_input": {"file_path": "tests/test_a.py"}}))
        self.assertEqual(p_ok.returncode, 0)

        # Always blocks vendor/damascus edits
        p_vendor = run_script("damascus-hook-guard", ["--repo", str(self.tmp)], stdin=json.dumps({"tool_input": {"file_path": "vendor/damascus/install.sh"}}))
        self.assertEqual(p_vendor.returncode, 2)

        # Lock tests -> editing locked test or lock file is blocked, editing src/a.py stays allowed
        lock_p = run_script("damascus-test-lock", ["lock", "--repo", str(self.tmp)])
        self.assertEqual(lock_p.returncode, 0)

        p_locked = run_script("damascus-hook-guard", ["--repo", str(self.tmp)], stdin=json.dumps({"tool_input": {"file_path": "tests/test_a.py"}}))
        self.assertEqual(p_locked.returncode, 2)

        p_manifest = run_script("damascus-hook-guard", ["--repo", str(self.tmp)], stdin=json.dumps({"tool_input": {"file_path": ".damascus/locks/amber-tests.sha256.json"}}))
        self.assertEqual(p_manifest.returncode, 2)

        p_src = run_script("damascus-hook-guard", ["--repo", str(self.tmp)], stdin=json.dumps({"tool_input": {"file_path": "src/a.py"}}))
        self.assertEqual(p_src.returncode, 0)


class TestLiveCheckSecurity(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="damascus-sec-live-"))
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        (self.repo / "ok.py").write_text("print('ok')\n", encoding="utf-8")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_blocks_shell_operators_without_allow_shell(self) -> None:
        marker = self.tmp / "pwned"
        manifest = self.repo / "shell-op.json"
        manifest.write_text(
            json.dumps({
                "surface": "cli",
                "probes": [
                    {
                        "id": "pos",
                        "polarity": "positive",
                        "cmd": f"{sys.executable} ok.py && touch {marker}",
                        "expect_exit": 0,
                    },
                    {
                        "id": "neg",
                        "polarity": "negative",
                        "cmd": [sys.executable, "-c", "raise SystemExit(1)"],
                        "expect_exit": 1,
                    },
                ],
            }),
            encoding="utf-8",
        )
        proc = run_script("damascus-live-check", ["--repo", str(self.repo), "--manifest", "shell-op.json"])
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--allow-shell", proc.stdout + proc.stderr)
        self.assertFalse(marker.exists())

    def test_blocks_non_loopback_urls_and_tcp(self) -> None:
        for bad_url in ("https://attacker.example/health", "http://192.168.1.5:8080/api", "file:///etc/passwd"):
            manifest = self.repo / "bad-url.json"
            manifest.write_text(
                json.dumps({
                    "surface": "http",
                    "probes": [
                        {"id": "pos", "polarity": "positive", "url": bad_url, "expect_status": 200},
                        {"id": "neg", "polarity": "negative", "url": "http://127.0.0.1:9/missing", "expect_status": 404},
                    ],
                }),
                encoding="utf-8",
            )
            proc = run_script("damascus-live-check", ["--repo", str(self.repo), "--manifest", "bad-url.json"])
            self.assertNotEqual(proc.returncode, 0)
            self.assertRegex((proc.stdout + proc.stderr).lower(), r"loopback|unsupported")

        bad_ready = self.repo / "bad-ready.json"
        bad_ready.write_text(
            json.dumps({
                "surface": "http",
                "start_cmd": [sys.executable, "-c", "import time; time.sleep(1)"],
                "ready_tcp": "attacker.example:80",
                "probes": [
                    {"id": "pos", "polarity": "positive", "cmd": [sys.executable, "ok.py"], "expect_exit": 0},
                    {"id": "neg", "polarity": "negative", "cmd": [sys.executable, "-c", "raise SystemExit(1)"], "expect_exit": 1},
                ],
            }),
            encoding="utf-8",
        )
        proc2 = run_script("damascus-live-check", ["--repo", str(self.repo), "--manifest", "bad-ready.json"])
        self.assertNotEqual(proc2.returncode, 0)
        self.assertIn("loopback", (proc2.stdout + proc2.stderr).lower())

    def test_blocks_path_traversal_outside_repo(self) -> None:
        outside_manifest = self.tmp / "outside.json"
        outside_manifest.write_text(
            json.dumps({
                "surface": "cli",
                "probes": [
                    {"id": "pos", "polarity": "positive", "cmd": [sys.executable, "ok.py"], "expect_exit": 0},
                    {"id": "neg", "polarity": "negative", "cmd": [sys.executable, "-c", "raise SystemExit(1)"], "expect_exit": 1},
                ],
            }),
            encoding="utf-8",
        )
        for bad_manifest in ("../outside.json", str(outside_manifest)):
            p = run_script("damascus-live-check", ["--repo", str(self.repo), "--manifest", bad_manifest])
            self.assertNotEqual(p.returncode, 0)
            self.assertRegex((p.stdout + p.stderr).lower(), r"unsafe|escape|outside")

        valid_manifest = self.repo / "valid.json"
        valid_manifest.write_text(outside_manifest.read_text(encoding="utf-8"), encoding="utf-8")
        outside_report = self.tmp / "outside-report.json"
        for bad_report in ("../outside-report.json", str(outside_report)):
            p2 = run_script(
                "damascus-live-check",
                ["--repo", str(self.repo), "--manifest", "valid.json", "--report-out", bad_report],
            )
            self.assertNotEqual(p2.returncode, 0)
            self.assertFalse(outside_report.exists())

        bad_cwd = self.repo / "bad-cwd.json"
        bad_cwd.write_text(
            json.dumps({
                "surface": "cli",
                "probes": [
                    {"id": "pos", "polarity": "positive", "cmd": [sys.executable, "ok.py"], "cwd": "../", "expect_exit": 0},
                    {"id": "neg", "polarity": "negative", "cmd": [sys.executable, "-c", "raise SystemExit(1)"], "expect_exit": 1},
                ],
            }),
            encoding="utf-8",
        )
        p3 = run_script("damascus-live-check", ["--repo", str(self.repo), "--manifest", "bad-cwd.json"])
        self.assertNotEqual(p3.returncode, 0)


if __name__ == "__main__":
    unittest.main()
