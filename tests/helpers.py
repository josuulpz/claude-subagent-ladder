import io
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "examples")]


def run(main, *argv):
    """Call a command line entry point; return (exit code, stdout + stderr)."""
    output = io.StringIO()
    with redirect_stdout(output), redirect_stderr(output):
        code = main([str(a) for a in argv])
    return code, output.getvalue()


def git(repo, *args):
    identity = ["-c", "user.name=test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false"]
    done = subprocess.run(["git", "-C", str(repo), *identity, *args], check=True, capture_output=True, text=True)
    return done.stdout.strip()
