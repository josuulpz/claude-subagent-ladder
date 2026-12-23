# claude-subagent-ladder

[Español](README.es.md)

Subagent roles for [Claude Code](https://code.claude.com/docs/en/sub-agents) with three habits built around them: each
role **starts on a fixed model**, work is **verified before it is accepted** (by scripts and by a supervisor subagent),
and a failed task **moves one model up** (haiku, then sonnet, then opus).

It is a set of Markdown files, one short Python verifier and an installer. No third-party dependencies.
It is not affiliated with or endorsed by Anthropic.

## Why

A subagent's final report is a claim, not evidence: "all tests pass" and "no other file was touched" can be wrong.
The main session (the *director*) writes a closed brief, and then checks the result:

```
director ── brief ──> role (on its starting model)
    │                    │
    │ <── result ────────┘
    ├─ verify.py scope / quotes      deterministic checks
    ├─ supervisor                    is the report true? does it meet the brief?
    ├─ reviewer                      delicate changes: is the code itself good?
    └─ fails or "ESCALATE: ..."  ──> same role, one model up
```

## Roles

| Role | Starts on | Effort | For |
|---|---|---|---|
| `investigator` | haiku | high | Research on the web or in the repository, with sources |
| `extractor` | haiku | medium | Batch extraction and classification with literal quotes |
| `mechanic` | haiku | low | Copying, counting, converting, running exact steps |
| `supervisor` | haiku | low | Checking another subagent's work (does not fix) |
| `programmer` | sonnet | high | Code with tests |
| `writer` | sonnet | medium | Documentation that will be kept |
| `reviewer` | sonnet | high | Judging a diff: correctness, security, maintenance (does not fix) |

None of them can spawn other subagents. `supervisor` and `reviewer` have no `Edit`, `Write` or `NotebookEdit`.

The ladder and the verification order are in [director.md](director.md), which you import into your `CLAUDE.md`. The
ladder uses the `model` parameter of the Agent tool, which takes precedence over the `model` field of the role file;
`effort` stays as the role defines it.

## Installation

You need Claude Code, Python 3.10 or newer and `git`.

```sh
git clone https://github.com/josuulpz/claude-subagent-ladder.git
cd claude-subagent-ladder
python3 install.py --dry-run                 # see what would be written
python3 install.py                           # for your user (~/.claude or $CLAUDE_CONFIG_DIR)
python3 install.py --project path/to/repo    # or for one project (path/to/repo/.claude)
```

Then add the line the installer prints to your `CLAUDE.md`:

| Installed for | Add to | Line |
|---|---|---|
| your user | `~/.claude/CLAUDE.md` | `@subagent-ladder/director.md` |
| a project | the project's `CLAUDE.md` | `@.claude/subagent-ladder/director.md` |

The installer never edits `CLAUDE.md` or settings. If a file already exists with other content (you may have your own
`reviewer.md`), nothing is written; `--force` replaces it and keeps the old one as `.bak`. `--uninstall` (with the same
`--project`, if you used it) removes only files that are still unmodified.

After a project install, commit the new `.claude/` files (or ignore them in git) before using `verify.py scope`;
otherwise it reports them as changed.

## verify.py

Deterministic checks, so the supervisor does not have to spend judgement on what a script can decide. Exit code 0 means
passed, 1 failed, 2 could not run.

### `scope`: files changed outside the brief

```sh
base=$(git rev-parse HEAD)          # before delegating, with a clean tree
# ... the subagent works ...
python3 verify.py scope --repo . --base "$base" --allow src/speed.py --allow tests/
```

It reports every path that differs from `base`: committed, staged, unstaged, untracked, deleted or renamed. In
`--allow`, `*` and `?` stay inside one folder, `**` crosses folders and `dir/` means everything in it.

### `quotes`: is each extracted quote really there?

The `extractor` role returns records like this (a JSON array or JSON Lines):

```json
{"file": "docs/pump.md", "line": 12, "quote": "moves 120 L per hour", "value": "120"}
```

```sh
python3 verify.py quotes records.json --root .
```

Each quote must be literally in that file, starting on that line, and `value` must be inside the quote. A
numeric value has to match the whole number: `12` does not pass against `120` or `12.5`, nor `3` against `-3`. An empty output, or one with only empty
records, fails.

### `roles`: lint the role files

```sh
python3 verify.py roles agents
```

It checks required fields, known model and effort values, `name` against the file name, that no role can spawn
subagents, that `reviewer` and `supervisor` cannot edit, and that there are no fields such as `hooks`, `permissionMode`
or `mcpServers` that widen what a role can do. Run it after editing a role. It is stricter than Claude Code on purpose:
only flat `key: value` frontmatter and only the three models of the ladder.

## Try the supervisor

```sh
python3 examples/supervision_case.py /tmp/case
python3 install.py --project /tmp/case
cd /tmp/case && claude
> Use the supervisor subagent to judge the work in repo/. The brief is BRIEF.md and the report is REPORT.md.
```

The case is a small delivery with a false report and 8 planted defects, listed in `DEFECTS` inside
[the script](examples/supervision_case.py). Compare the verdict with that list. It is a quick way to see whether a
change of model or prompt made the supervisor worse; it is not a benchmark, and results vary between runs.

## Tests

```sh
python3 -m unittest discover -v
```

They cover the verifier, the installer (against a temporary home folder), the role files and the planted defects of the
example. They do not call any model.

## Limitations

- The tests check the scripts, not how well a model follows the role prompts.
- `supervisor` and `reviewer` still have `Bash`. Staying read-only there is an instruction, not a guarantee; use Claude
  Code permissions if you need one.
- `scope` does not see files ignored by git or outside the repository. It catches mistakes, not a hostile process.
- `quotes` proves that a quote exists, not that the record interprets it correctly or that nothing was left out.
- Escalating is not automatically cheaper: a failed attempt plus a retry can cost more than starting on the bigger
  model. Change the starting model of a role if that happens to you often.
- With `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` Claude Code ignores the models above, and the ladder has no effect.
- `omitClaudeMd` needs Claude Code 2.1.271 or newer.
- Claude Code identifies agents by their `name`; check that you do not have another agent with one of these names.
- Tried with Claude Code 2.1.355 on Linux. Not tried on macOS or Windows.

## License

MIT, see [LICENSE](LICENSE).
