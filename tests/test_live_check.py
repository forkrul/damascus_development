"""Unit, lifecycle, polarity, and skill-contract tests for damascus-live-check (stdlib-only)."""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "damascus-live-check"


def run_live_check(args: list[str], *, cwd: Path | None = None, timeout_s: float = 30.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(cwd or REPO_ROOT),
        text=True,
        capture_output=True,
        timeout=timeout_s,
        check=False,
    )


def free_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


class TestDamascusLiveCheck(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="damascus-live-"))
        self.cli = self.tmp / "cli.py"
        self.cli.write_text(
            "import sys\n"
            "arg = sys.argv[1] if len(sys.argv) > 1 else ''\n"
            "if arg == '--ok':\n"
            "    print('STATUS: ready')\n"
            "    raise SystemExit(0)\n"
            "if arg == '--bad':\n"
            "    print('ERR: invalid flag', file=sys.stderr)\n"
            "    raise SystemExit(2)\n"
            "print('unknown', file=sys.stderr)\n"
            "raise SystemExit(1)\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_positive_and_negative_manifest_pass_with_si_report(self) -> None:
        manifest = self.tmp / "live-checks.json"
        report = self.tmp / "live-qa-report.json"
        manifest.write_text(
            json.dumps({
                "surface": "cli",
                "probes": [
                    {
                        "id": "cli-ok",
                        "polarity": "positive",
                        "cmd": [sys.executable, "cli.py", "--ok"],
                        "expect_exit": 0,
                        "expect_stdout_regex": r"STATUS:\s+ready",
                        "forbid_stdout_regex": r"Traceback",
                    },
                    {
                        "id": "cli-bad",
                        "polarity": "negative",
                        "cmd": [sys.executable, "cli.py", "--bad"],
                        "expect_exit": 2,
                        "expect_stderr_regex": r"ERR: invalid",
                    },
                ],
            }),
            encoding="utf-8",
        )
        proc = run_live_check(["--repo", str(self.tmp), "--manifest", "live-checks.json", "--report-out", "live-qa-report.json"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(report.read_text(encoding="utf-8"))
        self.assertTrue(data["all_passed"])
        self.assertTrue(data["surface_coverage_ok"])
        self.assertEqual(data["total"], 2)
        self.assertGreaterEqual(data["duration_ms"], 0.0)
        self.assertEqual({r["polarity"] for r in data["results"]}, {"positive", "negative"})
        for r in data["results"]:
            self.assertIn("duration_ms", r)
            self.assertIn("exit_code", r)
            self.assertIn("stdout_excerpt", r)
            self.assertIn("stderr_excerpt", r)

    def test_missing_negative_probe_fails_manifest_and_cli(self) -> None:
        manifest = self.tmp / "pos-only.json"
        manifest.write_text(
            json.dumps({
                "surface": "cli",
                "probes": [{
                    "id": "only-pos",
                    "polarity": "positive",
                    "cmd": [sys.executable, "cli.py", "--ok"],
                    "expect_exit": 0,
                }],
            }),
            encoding="utf-8",
        )
        proc = run_live_check(["--repo", str(self.tmp), "--manifest", "pos-only.json"])
        self.assertEqual(proc.returncode, 1)
        self.assertIn("negative", (proc.stdout + proc.stderr).lower())

        cli_only = run_live_check([
            "--repo", str(self.tmp),
            "--id", "single-pos",
            "--cmd", f"{sys.executable} cli.py --ok",
            "--expect-exit", "0",
        ])
        self.assertEqual(cli_only.returncode, 1)
        self.assertIn("negative", (cli_only.stdout + cli_only.stderr).lower())

    def test_unconditional_200_or_exit_0_stub_fails_negative_probe(self) -> None:
        stub = self.tmp / "stub.py"
        stub.write_text("print('OK')\n", encoding="utf-8")
        manifest = self.tmp / "stub-check.json"
        manifest.write_text(
            json.dumps({
                "surface": "stub-cli",
                "probes": [
                    {"id": "p", "polarity": "positive", "cmd": [sys.executable, "stub.py"], "expect_exit": 0},
                    {"id": "n", "polarity": "negative", "cmd": [sys.executable, "stub.py"], "expect_exit": 2},
                ],
            }),
            encoding="utf-8",
        )
        proc = run_live_check(["--repo", str(self.tmp), "--manifest", "stub-check.json"])
        self.assertEqual(proc.returncode, 1)

        # Bare exit-0 negative probe with no refusal assertion is also rejected as invalid negative probe
        bare_neg = self.tmp / "bare-neg.json"
        bare_neg.write_text(
            json.dumps({
                "surface": "stub-cli",
                "probes": [
                    {"id": "p", "polarity": "positive", "cmd": [sys.executable, "stub.py"], "expect_exit": 0},
                    {"id": "n", "polarity": "negative", "cmd": [sys.executable, "stub.py"], "expect_exit": 0},
                ],
            }),
            encoding="utf-8",
        )
        proc2 = run_live_check(["--repo", str(self.tmp), "--manifest", "bare-neg.json"])
        self.assertEqual(proc2.returncode, 1)

    def test_failing_regex_or_forbid_assertion_fails(self) -> None:
        manifest = self.tmp / "regex-fail.json"
        manifest.write_text(
            json.dumps({
                "surface": "cli",
                "probes": [
                    {
                        "id": "p-forbid",
                        "polarity": "positive",
                        "cmd": [sys.executable, "cli.py", "--ok"],
                        "expect_exit": 0,
                        "forbid_stdout_regex": "STATUS",
                    },
                    {
                        "id": "n-ok",
                        "polarity": "negative",
                        "cmd": [sys.executable, "cli.py", "--bad"],
                        "expect_exit": 2,
                    },
                ],
            }),
            encoding="utf-8",
        )
        proc = run_live_check(["--repo", str(self.tmp), "--manifest", "regex-fail.json"])
        self.assertEqual(proc.returncode, 1)

    def test_lifecycle_start_readiness_teardown_zero_orphan_processes(self) -> None:
        port = free_loopback_port()
        pids_file = self.tmp / "pids.json"
        teardown_marker = self.tmp / "torn_down"
        setup_marker = self.tmp / "setup_done"
        server_py = self.tmp / "server.py"
        server_py.write_text(
            "import json, os, subprocess, sys\n"
            "from http.server import BaseHTTPRequestHandler, HTTPServer\n"
            "from pathlib import Path\n"
            "port = int(sys.argv[1])\n"
            "pids_path = Path(sys.argv[2])\n"
            "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
            "pids_path.write_text(json.dumps({'parent': os.getpid(), 'child': child.pid}))\n"
            "class H(BaseHTTPRequestHandler):\n"
            "    def log_message(self, *args): pass\n"
            "    def do_GET(self):\n"
            "        if self.path == '/health':\n"
            "            self.send_response(200); self.end_headers(); self.wfile.write(b'healthy')\n"
            "        elif self.path == '/items':\n"
            "            self.send_response(200); self.end_headers(); self.wfile.write(b'{\"ok\": true}')\n"
            "        else:\n"
            "            self.send_response(404); self.end_headers(); self.wfile.write(b'{\"error\": \"not_found\"}')\n"
            "HTTPServer(('127.0.0.1', port), H).serve_forever()\n",
            encoding="utf-8",
        )
        manifest = self.tmp / "http-live.json"
        manifest.write_text(
            json.dumps({
                "surface": "http-api",
                "setup_cmd": [sys.executable, "-c", "from pathlib import Path; Path('setup_done').write_text('1')"],
                "start_cmd": [sys.executable, "server.py", str(port), "pids.json"],
                "ready_url": f"http://127.0.0.1:{port}/health",
                "ready_timeout_s": 10.0,
                "teardown_cmd": [sys.executable, "-c", "from pathlib import Path; Path('torn_down').write_text('1')"],
                "probes": [
                    {
                        "id": "items-ok",
                        "polarity": "positive",
                        "url": f"http://127.0.0.1:{port}/items",
                        "expect_status": 200,
                        "expect_stdout_regex": r'"ok":\s*true',
                    },
                    {
                        "id": "missing-404",
                        "polarity": "negative",
                        "url": f"http://127.0.0.1:{port}/missing",
                        "expect_status": 404,
                        "expect_stdout_regex": r"not_found",
                    },
                ],
            }),
            encoding="utf-8",
        )
        report = self.tmp / "http-report.json"
        proc = run_live_check(["--repo", str(self.tmp), "--manifest", "http-live.json", "--report-out", "http-report.json"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue(setup_marker.is_file())
        self.assertTrue(teardown_marker.is_file())
        pids = json.loads(pids_file.read_text(encoding="utf-8"))
        # Give kernel a brief moment to reap killed process group
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and (pid_alive(pids["parent"]) or pid_alive(pids["child"])):
            time.sleep(0.05)
        self.assertFalse(pid_alive(pids["parent"]), "server process leaked")
        self.assertFalse(pid_alive(pids["child"]), "child process leaked")
        rep = json.loads(report.read_text(encoding="utf-8"))
        self.assertTrue(rep["all_passed"])
        self.assertEqual(rep["passed_count"], 2)

        # Also verify cleanup happens when a probe FAILS
        pids_file.unlink()
        manifest.write_text(
            json.dumps({
                "surface": "http-api",
                "start_cmd": [sys.executable, "server.py", str(port), "pids.json"],
                "ready_tcp": f"127.0.0.1:{port}",
                "probes": [
                    {"id": "items-ok", "polarity": "positive", "url": f"http://127.0.0.1:{port}/items", "expect_status": 200},
                    {"id": "wrong-status", "polarity": "negative", "url": f"http://127.0.0.1:{port}/missing", "expect_status": 500},
                ],
            }),
            encoding="utf-8",
        )
        fail_proc = run_live_check(["--repo", str(self.tmp), "--manifest", "http-live.json"])
        self.assertEqual(fail_proc.returncode, 1)
        pids2 = json.loads(pids_file.read_text(encoding="utf-8"))
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and (pid_alive(pids2["parent"]) or pid_alive(pids2["child"])):
            time.sleep(0.05)
        self.assertFalse(pid_alive(pids2["parent"]), "server leaked on failed probe")
        self.assertFalse(pid_alive(pids2["child"]), "child leaked on failed probe")

    def test_timeout_enforcement_and_bounds(self) -> None:
        manifest = self.tmp / "hang.json"
        manifest.write_text(
            json.dumps({
                "surface": "cli",
                "probes": [
                    {
                        "id": "hang",
                        "polarity": "positive",
                        "cmd": [sys.executable, "-c", "import time; time.sleep(10)"],
                        "expect_exit": 0,
                        "timeout_s": 0.4,
                    },
                    {
                        "id": "neg",
                        "polarity": "negative",
                        "cmd": [sys.executable, "cli.py", "--bad"],
                        "expect_exit": 2,
                    },
                ],
            }),
            encoding="utf-8",
        )
        start = time.monotonic()
        proc = run_live_check(["--repo", str(self.tmp), "--manifest", "hang.json"])
        elapsed = time.monotonic() - start
        self.assertEqual(proc.returncode, 1)
        self.assertLess(elapsed, 5.0)
        self.assertIn("timed out", (proc.stdout + proc.stderr).lower())

        for bad_timeout in ("0", "-1", "9999"):
            p = run_live_check(["--repo", str(self.tmp), "--manifest", "hang.json", "--timeout", bad_timeout])
            self.assertEqual(p.returncode, 1)

    def test_skill_agent_and_installer_live_contracts(self) -> None:
        anvil = (REPO_ROOT / "skills" / "anvil" / "SKILL.md").read_text(encoding="utf-8")
        quench = (REPO_ROOT / "skills" / "quench" / "SKILL.md").read_text(encoding="utf-8")
        hone = (REPO_ROOT / "skills" / "hone" / "SKILL.md").read_text(encoding="utf-8")
        hone_critic = (REPO_ROOT / "agents" / "hone-critic.md").read_text(encoding="utf-8")
        installer = (REPO_ROOT / "install.sh").read_text(encoding="utf-8")

        self.assertIn("[LIVE]", anvil)
        self.assertIn("Live QA Triggers", quench)
        self.assertIn("damascus live-check", quench)
        self.assertIn("live-qa: ok", quench)
        self.assertIn("[LIVE]", hone)
        self.assertIn("live-qa-report.json", hone)
        self.assertIn("[LIVE]", hone_critic)
        self.assertIn("live-qa-report.json", hone_critic)
        self.assertIn("live-check", installer)

        for skill_md in sorted((REPO_ROOT / "skills").glob("*/SKILL.md")):
            if skill_md.parent.is_symlink():
                continue
            self.assertLessEqual(len(skill_md.read_text(encoding="utf-8").splitlines()), 260)
        for agent_md in sorted((REPO_ROOT / "agents").glob("*.md")):
            txt = agent_md.read_text(encoding="utf-8")
            self.assertLessEqual(len(txt.splitlines()), 150)
            self.assertIn("model: inherit", txt)


if __name__ == "__main__":
    unittest.main()
