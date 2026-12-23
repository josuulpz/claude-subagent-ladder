import json
import tempfile
import unittest
from pathlib import Path

from tests.helpers import run

import verify

SOURCE = "The pump moves 120 L per hour.\nIt draws 12.5 W at `full` load\nand weighs -3 kg less.\n"


class QuotesTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name, "root")
        self.root.mkdir()
        (self.root / "doc.md").write_text(SOURCE, encoding="utf-8")
        Path(folder.name, "secret.md").write_text("outside\n", encoding="utf-8")

    def check(self, *records, lines=False):
        output = self.root / "out.json"
        text = "\n".join(json.dumps(r) for r in records) if lines else json.dumps(list(records))
        output.write_text(text, encoding="utf-8")
        return run(verify.main, "quotes", output, "--root", self.root)

    @staticmethod
    def record(quote, value="", line=1, file="doc.md"):
        return {"file": file, "line": line, "quote": quote, "value": value}

    def assert_fails(self, expected, record):
        code, output = self.check(record)
        self.assertEqual(code, 1, output)
        self.assertIn(expected, output)

    def test_literal_quotes_pass_as_json_and_json_lines(self):
        records = [self.record("moves 120 L", "120"), self.record("draws 12.5 W at `full`", "12.5", line=2),
                   self.record("load\nand weighs", line=2), self.record("", "")]
        for lines in (False, True):
            code, output = self.check(*records, lines=lines)
            self.assertEqual(code, 0, output)
            self.assertIn("4 records, 1 left empty", output)

    def test_altered_quote(self):
        self.assert_fails("not literally", self.record("draws 12.5 W at full load", line=2))

    def test_right_quote_on_the_wrong_line(self):
        self.assert_fails("not literally", self.record("moves 120 L", line=2))
        self.assert_fails("not literally", self.record("It draws\n", line=1))

    def test_value_that_is_only_part_of_a_number(self):
        self.assert_fails("is not in the quote", self.record("moves 120 L", "12"))
        self.assert_fails("is not in the quote", self.record("draws 12.5 W", "12", line=2))
        self.assert_fails("is not in the quote", self.record("draws 12.5 W", "5", line=2))

    def test_value_that_loses_its_sign(self):
        self.assert_fails("is not in the quote", self.record("weighs -3 kg", "3", line=3))

    def test_value_without_quote(self):
        self.assert_fails("value without a quote", self.record("", "7"))

    def test_bad_location(self):
        self.assert_fails("has no line 40", self.record("x", line=40))
        self.assert_fails("line must be", self.record("x", line="1"))
        self.assert_fails("cannot read", self.record("x", file="none.md"))
        self.assert_fails("outside the root", self.record("outside", file="../secret.md"))

    def test_nothing_verified_is_not_a_pass(self):
        self.assertEqual(self.check()[0], 1)
        self.assertEqual(self.check(self.record(""), self.record(""))[0], 1)

    def test_invalid_output_cannot_be_checked(self):
        broken = self.root / "broken.json"
        broken.write_text("[{", encoding="utf-8")
        self.assertEqual(run(verify.main, "quotes", broken)[0], 2)


if __name__ == "__main__":
    unittest.main()
