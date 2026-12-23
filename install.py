#!/usr/bin/env python3
"""Install the roles, the director rules and verify.py for Claude Code.

    python3 install.py                  for every project of this user (~/.claude or $CLAUDE_CONFIG_DIR)
    python3 install.py --project DIR    for one project (DIR/.claude)

It never edits CLAUDE.md or settings files. An existing file with different content is never
overwritten unless --force is given, and then it is kept as a .bak copy.
"""
import argparse
import os
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
SUPPORT = "subagent-ladder"


def config_dir(project):
    if project:
        return Path(project).resolve() / ".claude"
    custom = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(custom).expanduser().resolve() if custom else Path.home() / ".claude"


def planned_files(project):
    """Return {destination: content} for this installation."""
    base = config_dir(project)
    if project:
        verify = f"python3 .claude/{SUPPORT}/verify.py"
    else:
        verify = f'python3 "{base / SUPPORT / "verify.py"}"'
    director = (SOURCE / "director.md").read_text(encoding="utf-8").replace("{VERIFY}", verify)
    files = {base / "agents" / p.name: p.read_bytes() for p in sorted((SOURCE / "agents").glob("*.md"))}
    files[base / SUPPORT / "director.md"] = director.encode("utf-8")
    files[base / SUPPORT / "verify.py"] = (SOURCE / "verify.py").read_bytes()
    return files


def state(path, content):
    if not path.exists() and not path.is_symlink():
        return "new"
    if path.is_file() and not path.is_symlink() and path.read_bytes() == content:
        return "same"
    return "differs"


def backup(path):
    """Rename `path` to the first free .bak name."""
    target, number = path.with_name(path.name + ".bak"), 1
    while target.exists() or target.is_symlink():
        target, number = path.with_name(f"{path.name}.bak{number}"), number + 1
    path.rename(target)
    return target


def install(files, force, dry_run):
    states = {path: state(path, content) for path, content in files.items()}
    conflicts = [path for path, s in states.items() if s == "differs"]
    if conflicts and not force:
        for path in conflicts:
            print(f"exists with other content: {path}", file=sys.stderr)
        print("Nothing was written. Use --force to replace them (a .bak copy is kept).", file=sys.stderr)
        return 1
    for path, content in files.items():
        if states[path] == "same":
            print(f"unchanged  {path}")
            continue
        if dry_run:
            print(f"would {'write' if states[path] == 'new' else 'replace'}  {path}")
            continue
        if states[path] == "differs":
            print(f"backup     {backup(path)}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        print(f"written    {path}")
    return 0


def uninstall(files, dry_run):
    """Remove only the files that still are exactly what this version installs."""
    for path, content in files.items():
        current = state(path, content)
        if current == "differs":
            print(f"kept (modified)  {path}")
        elif current == "same":
            if not dry_run:
                path.unlink()
            print(f"{'would remove' if dry_run else 'removed'}  {path}")
    support = next(p.parent for p in files if p.parent.name == SUPPORT)
    if not dry_run and support.is_dir() and not any(support.iterdir()):
        support.rmdir()
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="install.py", description=__doc__.split("\n")[0])
    parser.add_argument("--project", metavar="DIR", help="install into DIR/.claude instead of the user folder")
    parser.add_argument("--force", action="store_true", help="replace different files, keeping .bak copies")
    parser.add_argument("--dry-run", action="store_true", help="only show what would be done")
    parser.add_argument("--uninstall", action="store_true", help="remove the files that are unmodified")
    args = parser.parse_args(argv)
    if args.project and not Path(args.project).is_dir():
        parser.error(f"not a folder: {args.project}")
    files = planned_files(args.project)
    try:
        if args.uninstall:
            return uninstall(files, args.dry_run)
        code = install(files, args.force, args.dry_run)
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    if code == 0 and not args.dry_run:
        where = "the CLAUDE.md of the project" if args.project else f"{config_dir(None) / 'CLAUDE.md'}"
        line = f"@.claude/{SUPPORT}/director.md" if args.project else f"@{SUPPORT}/director.md"
        print(f"\nLast step, by hand: add this line to {where}\n\n    {line}\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
