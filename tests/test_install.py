import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import ROOT, run

import install


class InstallTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        environment = mock.patch.dict(os.environ, {"HOME": str(self.home)})
        environment.start()
        self.addCleanup(environment.stop)
        os.environ.pop("CLAUDE_CONFIG_DIR", None)
        self.base = self.home / ".claude"

    def installed(self):
        return sorted(p.relative_to(self.base).as_posix() for p in self.base.rglob("*") if p.is_file())

    def test_user_install_and_the_installed_verifier_runs(self):
        code, output = run(install.main)
        self.assertEqual(code, 0, output)
        self.assertIn("@subagent-ladder/director.md", output)
        self.assertEqual(len(self.installed()), 9)
        verifier = self.base / "subagent-ladder" / "verify.py"
        director = (self.base / "subagent-ladder" / "director.md").read_text("utf-8")
        self.assertIn(f'python3 "{verifier}" scope', director)
        self.assertNotIn("{VERIFY}", director)
        done = subprocess.run([sys.executable, verifier, "roles", self.base / "agents"], capture_output=True)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertFalse((self.base / "CLAUDE.md").exists())

    def test_project_install(self):
        project = self.home / "project"
        project.mkdir()
        code, output = run(install.main, "--project", project)
        self.assertEqual(code, 0, output)
        self.assertIn("@.claude/subagent-ladder/director.md", output)
        director = (project / ".claude" / "subagent-ladder" / "director.md").read_text("utf-8")
        self.assertIn("python3 .claude/subagent-ladder/verify.py quotes", director)
        self.assertFalse(self.base.exists())

    def test_claude_config_dir(self):
        os.environ["CLAUDE_CONFIG_DIR"] = str(self.home / "other")
        self.assertEqual(run(install.main)[0], 0)
        self.assertTrue((self.home / "other" / "agents" / "supervisor.md").is_file())

    def test_repeating_changes_nothing(self):
        run(install.main)
        code, output = run(install.main)
        self.assertEqual(code, 0)
        self.assertNotIn("written", output)

    def test_dry_run_writes_nothing(self):
        self.assertEqual(run(install.main, "--dry-run")[0], 0)
        self.assertFalse(self.base.exists())

    def test_own_files_are_not_overwritten(self):
        mine = self.base / "agents" / "reviewer.md"
        mine.parent.mkdir(parents=True)
        mine.write_text("mine\n", encoding="utf-8")
        code, output = run(install.main)
        self.assertEqual(code, 1, output)
        self.assertEqual(self.installed(), ["agents/reviewer.md"])
        self.assertEqual(run(install.main, "--force")[0], 0)
        self.assertEqual(mine.read_bytes(), (ROOT / "agents" / "reviewer.md").read_bytes())
        self.assertEqual(mine.with_name("reviewer.md.bak").read_text("utf-8"), "mine\n")

    def test_force_does_not_write_through_a_symlink(self):
        target = self.home / "dotfile.md"
        target.write_text("mine\n", encoding="utf-8")
        link = self.base / "agents" / "writer.md"
        link.parent.mkdir(parents=True)
        link.symlink_to(target)
        self.assertEqual(run(install.main)[0], 1)
        self.assertEqual(run(install.main, "--force")[0], 0)
        self.assertEqual(target.read_text("utf-8"), "mine\n")
        self.assertFalse(link.is_symlink())

    def test_uninstall_keeps_modified_and_foreign_files(self):
        run(install.main)
        (self.base / "agents" / "writer.md").write_text("edited\n", encoding="utf-8")
        (self.base / "agents" / "foreign.md").write_text("foreign\n", encoding="utf-8")
        code, output = run(install.main, "--uninstall")
        self.assertEqual(code, 0, output)
        self.assertEqual(self.installed(), ["agents/foreign.md", "agents/writer.md"])
        self.assertFalse((self.base / "subagent-ladder").exists())


if __name__ == "__main__":
    unittest.main()
