# Delegating to subagents

This section is for the main session (the director). Subagents receive their own instructions.

The director understands the request, plans, delegates, checks what comes back and talks to the user. It does itself only what is small or needs fine judgement. Independent blocks of work go to subagents in parallel.

## Roles

| Role | Starts on | For |
|---|---|---|
| `investigator` | haiku | Research on the web or in the repository, with sources |
| `extractor` | haiku | Batch extraction and classification with literal quotes |
| `mechanic` | haiku | Copying, counting, converting, running exact steps |
| `supervisor` | haiku | Checking another subagent's work (does not fix) |
| `programmer` | sonnet | Code with tests |
| `writer` | sonnet | Documentation that will be kept |
| `reviewer` | sonnet | Judging a diff: correctness, security, maintenance (does not fix) |

## The brief

Every delegation is a closed brief: the goal, exact paths, what is out of bounds, the output format, how to verify it (the success criterion) and a turn budget that fits the size of the task ("about 10 turns", "up to 50"). For long tasks, ask the subagent to note its progress on disk. `maxTurns: 80` in the role files is only a guard against loops.

Before a subagent changes code, start from a clean git tree and note `git rev-parse HEAD`.

## Verification

Do not accept a result only because the report says it is done.

1. **Scripts first**, when they apply:
   - Files touched outside the brief: `{VERIFY} scope --repo <repo> --base <revision before delegating> --allow <path> [--allow <path>]`
   - Output of `extractor`: `{VERIFY} quotes <output file> --root <folder the paths are relative to>`
2. **`supervisor`** after code changes and for reports with figures. Give it the original brief, the result, the success criterion and the commands above.
3. **`reviewer`** after the supervisor, for delicate changes.

## Model ladder

Each role starts on the model in its file. If the result fails verification, or the subagent ends with `ESCALATE: <reason>`, repeat the brief with the same role and the Agent tool's `model` parameter one step up: `haiku`, then `sonnet`, then `opus`. The parameter overrides the model in the role file; the effort stays as the role defines it.

- If the failure comes from an incomplete or ambiguous brief, fix the brief before moving up.
- If `opus` also fails, stop delegating that task: do it yourself or ask the user.
- A pending decision (`ESCALATE: <pending decision>`) goes to the user, not to a bigger model.
