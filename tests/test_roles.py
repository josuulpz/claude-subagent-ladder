import re
import tempfile
import unittest
from pathlib import Path

from tests.helpers import ROOT, run

import verify

GOOD = """---
name: sample
description: A role.
model: haiku
effort: low
maxTurns: 80
disallowedTools: Agent
---

Body.
"""


class ShippedRolesTest(unittest.TestCase):
    def test_shipped_roles_pass_the_linter(self):
        code, output = run(verify.main, "roles", ROOT / "agents")
        self.assertEqual(code, 0, output)
        self.assertIn("7 role files", output)

    def test_director_table_matches_the_role_files(self):
        table = dict(re.findall(r"^\| `(\w+)` \| (\w+) \|", (ROOT / "director.md").read_text("utf-8"), re.M))
        roles = {p.stem: verify.parse_role(p.read_text("utf-8"))[0]["model"] for p in (ROOT / "agents").glob("*.md")}
        self.assertEqual(table, roles)


class RoleLinterTest(unittest.TestCase):
    def lint(self, text, name="sample"):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, f"{name}.md").write_text(text, encoding="utf-8")
            return run(verify.main, "roles", folder)

    def test_good_role(self):
        self.assertEqual(self.lint(GOOD)[0], 0)

    def test_each_defect_is_reported(self):
        cases = {
            "forbidden field permissionMode": GOOD.replace("effort: low", "effort: low\npermissionMode: bypassPermissions"),
            "unknown field efort": GOOD.replace("effort: low", "effort: low\nefort: low"),
            "missing effort": GOOD.replace("effort: low\n", ""),
            "name differs": GOOD.replace("name: sample", "name: other"),
            "model 'haiku-9'": GOOD.replace("model: haiku", "model: haiku-9"),
            "effort 'huge'": GOOD.replace("effort: low", "effort: huge"),
            "maxTurns must": GOOD.replace("maxTurns: 80", "maxTurns: 0"),
            "can spawn subagents": GOOD.replace("disallowedTools: Agent", "disallowedTools: Edit"),
            "empty body": GOOD.replace("Body.\n", ""),
            "not valid YAML": GOOD.replace("A role.", "A role: with a colon."),
            "not closed": "---\nname: sample\n",
            "flat 'key: value'": GOOD.replace("disallowedTools: Agent", "disallowedTools:\n  - Agent"),
            "repeated field model": GOOD.replace("model: haiku", "model: haiku\nmodel: opus"),
        }
        for expected, text in cases.items():
            with self.subTest(expected):
                code, output = self.lint(text)
                self.assertEqual(code, 1, output)
                self.assertIn(expected, output)

    def test_read_only_role_must_not_edit(self):
        text = GOOD.replace("name: sample", "name: supervisor")
        code, output = self.lint(text, "supervisor")
        self.assertEqual(code, 1)
        self.assertIn("read-only role can use Write", output)

    def test_allow_list_without_agent_is_enough(self):
        self.assertEqual(self.lint(GOOD.replace("disallowedTools: Agent", "tools: Read, Grep"))[0], 0)

    def test_empty_folder_cannot_be_checked(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(run(verify.main, "roles", folder)[0], 2)


if __name__ == "__main__":
    unittest.main()
