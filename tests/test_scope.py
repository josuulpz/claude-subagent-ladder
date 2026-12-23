import re
import tempfile
import unittest
from pathlib import Path

from tests.helpers import git, run

import verify


class ScopeTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name)
        git(self.repo, "init", "-q")
        for name in ("src/app.py", "config.py"):
            self.write(name, "one\n")
        self.commit()
        self.base = git(self.repo, "rev-parse", "HEAD")

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "change")

    def scope(self, *allow, repo=None, base=None):
        options = [x for pattern in allow for x in ("--allow", pattern)]
        return run(verify.main, "scope", "--repo", repo or self.repo, f"--base={base or self.base}", *options)

    def test_changes_inside_the_brief(self):
        self.write("src/app.py", "two\n")
        code, output = self.scope("src/app.py")
        self.assertEqual(code, 0, output)
        self.assertIn("1 changed files", output)

    def test_every_kind_of_change_outside_the_brief_is_found(self):
        self.write("config.py", "committed\n")
        self.commit()
        self.write("staged.py", "x\n")
        git(self.repo, "add", "staged.py")
        self.write("new file.txt", "untracked\n")
        code, output = self.scope("src/")
        self.assertEqual(code, 1)
        for name in ("config.py", "staged.py", "new file.txt"):
            self.assertIn(f"outside the brief: {name}", output)

    def test_staged_change_hidden_in_the_working_tree(self):
        self.write("config.py", "two\n")
        git(self.repo, "add", "config.py")
        self.write("config.py", "one\n")
        self.assertEqual(self.scope("src/")[0], 1)

    def test_deletion_and_rename_count(self):
        git(self.repo, "mv", "config.py", "src/config.py")
        code, output = self.scope("src/")
        self.assertEqual(code, 1)
        self.assertIn("outside the brief: config.py", output)

    def test_untracked_files_are_seen_from_a_subfolder(self):
        self.write("stray.txt", "x\n")
        self.assertEqual(self.scope("src/", repo=self.repo / "src")[0], 1)

    def test_unknown_base_cannot_be_checked(self):
        self.assertEqual(self.scope("src/", base="nope")[0], 2)
        self.assertEqual(self.scope("src/", base="--all")[0], 2)

    def test_patterns(self):
        cases = [("*.py", "a.py", True), ("*.py", "src/a.py", False), ("**/*.py", "a.py", True),
                 ("**/*.py", "src/x/a.py", True), ("src/", "src/x/a.py", True), ("src/", "srcx/a.py", False),
                 ("a?.py", "ab.py", True), ("a.py", "abpy", False)]
        for pattern, name, expected in cases:
            with self.subTest(pattern=pattern, name=name):
                self.assertEqual(bool(re.fullmatch(verify.pattern_regex(pattern), name)), expected)


if __name__ == "__main__":
    unittest.main()
