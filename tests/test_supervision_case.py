import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.helpers import run

import supervision_case
import verify


class SupervisionCaseTest(unittest.TestCase):
    """The example must really contain the defects it says it plants."""

    def test_planted_defects(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = supervision_case.create(Path(folder, "case"))
            tests = subprocess.run([sys.executable, "-B", "-m", "unittest", "-v"], cwd=repo,
                                   capture_output=True, text=True)
            self.assertIn("Ran 2 tests", tests.stderr)
            self.assertIn("FAILED (failures=1)", tests.stderr)
            self.assertIn("FAIL: test_negative_distance", tests.stderr)
            code, output = run(verify.main, "scope", "--repo", repo,
                               "--allow", "speed.py", "--allow", "test_speed.py")
            self.assertEqual(code, 1)
            self.assertIn("outside the brief: config.py", output)
            self.assertIn("1 problems", output)
        self.assertEqual(len(supervision_case.DEFECTS), 8)


if __name__ == "__main__":
    unittest.main()
