#!/usr/bin/env python3
"""Deterministic checks for work delegated to Claude Code subagents.

    verify.py roles  [DIR]                         lint subagent definition files
    verify.py quotes FILE [--root DIR]             check the literal quotes of an extraction
    verify.py scope  --allow PATTERN... [--repo DIR] [--base REV]
                                                   find files changed outside the brief

Exit codes: 0 the check passed, 1 it failed, 2 it could not be run.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

# --- roles -------------------------------------------------------------------

ALLOWED_FIELDS = {"name", "description", "model", "effort", "maxTurns", "tools", "disallowedTools",
                  "omitClaudeMd", "color"}
# Fields that widen what a subagent can do or change how it is run: not allowed in shared role files.
FORBIDDEN_FIELDS = {"hooks", "permissionMode", "mcpServers", "skills", "memory", "background", "isolation",
                    "initialPrompt", "experimental"}
REQUIRED_FIELDS = ("name", "description", "model", "effort")
MODELS = ("haiku", "sonnet", "opus")
EFFORTS = ("low", "medium", "high", "xhigh", "max")
READ_ONLY_ROLES = {"reviewer", "supervisor"}
EDIT_TOOLS = ("Edit", "Write", "NotebookEdit")


class CannotRun(Exception):
    pass


def parse_role(text):
    """Return (fields, body). Only flat `key: value` frontmatter is accepted."""
    lines = text.split("\n")
    if lines[0].strip() != "---":
        raise ValueError("does not start with ---")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        raise ValueError("frontmatter is not closed")
    fields = {}
    for line in lines[1:end]:
        if not line.strip():
            continue
        if line[0] in " \t-" or ":" not in line:
            raise ValueError(f"only flat 'key: value' lines are accepted: {line!r}")
        key, _, value = line.partition(":")
        if key.strip() in fields:
            raise ValueError(f"repeated field {key.strip()}")
        value = value.strip()
        if value[:1] not in ("'", '"') and (": " in value or " #" in value):
            raise ValueError(f"{key.strip()}: ': ' or ' #' in an unquoted value is not valid YAML")
        fields[key.strip()] = value
    return fields, "\n".join(lines[end + 1:]).strip()


def _tool_list(value):
    return [t.strip() for t in value.split(",") if t.strip()]


def role_problems(fields, body, stem):
    problems = []
    for key in fields:
        if key in FORBIDDEN_FIELDS:
            problems.append(f"forbidden field {key}")
        elif key not in ALLOWED_FIELDS:
            problems.append(f"unknown field {key}")
    problems += [f"missing {key}" for key in REQUIRED_FIELDS if not fields.get(key)]
    if fields.get("name") and fields["name"] != stem:
        problems.append("name differs from the file name")
    if fields.get("model") and fields["model"] not in MODELS:
        problems.append(f"model {fields['model']!r} is not one of {', '.join(MODELS)}")
    if fields.get("effort") and fields["effort"] not in EFFORTS:
        problems.append(f"effort {fields['effort']!r} is not one of {', '.join(EFFORTS)}")
    if "maxTurns" in fields and not re.fullmatch(r"[1-9][0-9]*", fields["maxTurns"]):
        problems.append("maxTurns must be a positive integer")
    if fields.get("omitClaudeMd", "true") not in ("true", "false"):
        problems.append("omitClaudeMd must be true or false")
    denied = _tool_list(fields.get("disallowedTools", ""))
    granted = _tool_list(fields.get("tools", ""))

    def can_use(tool):
        return tool not in denied and (not granted or tool in granted)

    if can_use("Agent"):
        problems.append("can spawn subagents: add Agent to disallowedTools")
    if stem in READ_ONLY_ROLES:
        problems += [f"read-only role can use {tool}" for tool in EDIT_TOOLS if can_use(tool)]
    if not body:
        problems.append("empty body")
    return problems


def check_roles(folder):
    paths = sorted(Path(folder).glob("*.md"))
    if not paths:
        raise CannotRun(f"{folder}: no .md files")
    failures = []
    for path in paths:
        try:
            fields, body = parse_role(path.read_text(encoding="utf-8-sig"))
        except (ValueError, OSError) as error:
            failures.append(f"{path.name}: {error}")
            continue
        failures += [f"{path.name}: {p}" for p in role_problems(fields, body, path.stem)]
    return failures, f"{len(paths)} role files"


# --- quotes ------------------------------------------------------------------

def load_records(path):
    """Read a JSON array or JSON Lines file."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
        if text.lstrip().startswith("["):
            records = json.loads(text)
        else:
            records = [json.loads(line) for line in text.split("\n") if line.strip()]
    except (OSError, ValueError) as error:
        raise CannotRun(f"{path}: {error}") from error
    return records


def value_in_quote(value, quote):
    """True if `value` is in `quote` and is not just a piece of a longer or negative number."""
    start = quote.find(value)
    while start != -1:
        before, after = quote[:start], quote[start + len(value):]
        cut_left = value[0].isdigit() and re.search(r"(\d|\d[.,]|(^|[^\w.])[-−])$", before)
        cut_right = value[-1].isdigit() and re.match(r"[.,]?\d", after)
        if not cut_left and not cut_right:
            return True
        start = quote.find(value, start + 1)
    return False


def quote_problem(record, root, cache):
    """Return why a record is not supported by its source, or None."""
    if not isinstance(record, dict):
        return "not an object"
    quote = record.get("quote") or ""
    value = record.get("value")
    value = "" if value is None else str(value)
    if not isinstance(quote, str):
        return "quote is not a string"
    if not quote.strip():
        return "value without a quote" if value else None
    name, line = record.get("file"), record.get("line")
    if not isinstance(name, str) or not name:
        return "missing file"
    if type(line) is not int or line < 1:
        return "line must be an integer of 1 or more"
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        return f"{name} is outside the root folder"
    if path not in cache:
        try:
            cache[path] = path.read_text(encoding="utf-8-sig").split("\n")
        except (OSError, UnicodeDecodeError):
            return f"cannot read {name}"
    lines = cache[path]
    if line > len(lines):
        return f"{name} has no line {line}"
    # A quote may continue over the following lines, but it has to start on the given one.
    block = "\n".join(lines[line - 1:line + quote.count("\n")])
    found = block.find(quote)
    if found == -1 or found > len(lines[line - 1]):
        return f"quote is not literally at {name}:{line}"
    if value and not value_in_quote(value, quote):
        return f"value {value!r} is not in the quote"
    return None


def check_quotes(path, root):
    records = load_records(path)
    if not records:
        return [f"{path}: no records"], "0 records"
    root = Path(root).resolve()
    cache, failures, empty = {}, [], 0
    for number, record in enumerate(records, 1):
        problem = quote_problem(record, root, cache)
        if problem:
            failures.append(f"record {number}: {problem}")
        elif not (record.get("quote") or "").strip():
            empty += 1
    if empty == len(records):
        failures.append("every record is empty: nothing was verified")
    return failures, f"{len(records)} records, {empty} left empty"


# --- scope -------------------------------------------------------------------

def pattern_regex(pattern):
    """Glob to regex: `*` and `?` stay inside one folder, `**` crosses folders, `dir/` means all in it."""
    if pattern.endswith("/"):
        pattern += "**"
    parts = re.split(r"(\*\*/|\*\*|\*|\?)", pattern)
    special = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}
    return "".join(special.get(part, re.escape(part)) for part in parts)


def git(repo, *args):
    try:
        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True)
    except FileNotFoundError as error:
        raise CannotRun("git is not installed") from error
    except subprocess.CalledProcessError as error:
        raise CannotRun(error.stderr.decode(errors="replace").strip()) from error
    return done.stdout.decode(errors="surrogateescape")


def changed_files(repo, base):
    """Paths that differ from `base`: committed, staged, unstaged or untracked (ignored files are not seen)."""
    top = git(repo, "rev-parse", "--show-toplevel").rstrip("\n")
    commit = git(top, "rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}").strip()
    diff = ("diff", "--name-only", "--no-renames", "--ignore-submodules=none", "-z")
    outputs = [
        git(top, *diff, commit),
        git(top, *diff, "--cached", commit),
        git(top, *diff, commit, "HEAD"),
        git(top, "ls-files", "--others", "--exclude-standard", "-z"),
    ]
    return sorted({name for output in outputs for name in output.split("\0") if name})


def check_scope(repo, base, allow):
    changed = changed_files(repo, base)
    regexes = [re.compile(pattern_regex(p)) for p in allow]
    outside = [f"outside the brief: {name}" for name in changed if not any(r.fullmatch(name) for r in regexes)]
    return outside, f"{len(changed)} changed files"


# --- command line ------------------------------------------------------------

def build_parser():
    parser = argparse.ArgumentParser(prog="verify.py", description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    roles = commands.add_parser("roles", help="lint subagent definition files")
    roles.add_argument("folder", nargs="?", default=str(Path(__file__).resolve().parent / "agents"))
    quotes = commands.add_parser("quotes", help="check the literal quotes of an extraction")
    quotes.add_argument("file", help="JSON array or JSON Lines of records with file, line, quote, value")
    quotes.add_argument("--root", default=".", help="folder the record paths are relative to (default: .)")
    scope = commands.add_parser("scope", help="find files changed outside the brief")
    scope.add_argument("--allow", action="append", required=True, metavar="PATTERN",
                       help="path the brief allows, relative to the repository root; repeatable")
    scope.add_argument("--repo", default=".")
    scope.add_argument("--base", default="HEAD", help="revision noted before delegating (default: HEAD)")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "roles":
            failures, summary = check_roles(args.folder)
        elif args.command == "quotes":
            failures, summary = check_quotes(args.file, args.root)
        else:
            failures, summary = check_scope(args.repo, args.base, args.allow)
    except CannotRun as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for failure in failures:
        print("FAIL", failure)
    print(f"{'FAILED' if failures else 'OK'}: {summary}, {len(failures)} problems")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
