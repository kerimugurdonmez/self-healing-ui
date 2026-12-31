"""End-to-end CLI tests for self-healing-ui."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

_REPO_ROOT = Path(__file__).resolve().parent.parent


def _run_cli(*args: str, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(_REPO_ROOT / "src")
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, "-m", "self_healing_ui", *args],
        cwd=str(_REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


class TestCLI(unittest.TestCase):
    def test_version_and_benchmark_cli(self) -> None:
        self.assertIn("self-healing-ui 0.1.0", _run_cli("version").stdout)
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            rep = t / "rep_tr.md"
            patch = t / "fix.patch"
            junit = t / "ui.xml"
            gh = t / "summary.md"
            proc = _run_cli(
                "benchmark",
                "--report-out",
                str(rep),
                "--patch-out",
                str(patch),
                "--junit-out",
                str(junit),
                "--github-summary",
                "--lang",
                "tr",
                extra_env={"GITHUB_STEP_SUMMARY": str(gh)},
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            self.assertIn("13/13 healed", proc.stdout)
            self.assertIn("Self-Healing UI Locator Raporu", rep.read_text(encoding="utf-8"))
            self.assertIn("Self-Healing UI Locator Raporu", gh.read_text(encoding="utf-8"))
            self.assertIn("--- a/demo_ui/sample_locators.py", patch.read_text(encoding="utf-8"))
            self.assertIn("<testsuite", junit.read_text(encoding="utf-8"))
