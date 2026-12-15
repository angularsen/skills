# Proposing learnings

The learnings step is a small, evidence-backed retro. It replaces the standalone `retro` skill (archived in `archive/retro`); the principles below come from it.

## What counts

- A correction the user gave the agent ("shorter", "check the PR status first", "use the design skill").
- An instruction the user had to type that a skill or rule should have supplied.
- A stall: the agent waited, ended a turn without need, or asked something it could have looked up.
- A rediscovered convention: repeated searches for something a pointer would have found.

Tie each proposal to an observed event in this session. One incident justifies a narrow fix; claim recurrence only with evidence from other sessions ([session-discovery.md](session-discovery.md) explains how to find them). Deleting an instruction that did not help, or proposing nothing, are valid outcomes.

## Pick the layer

| The learning is about | Put it in |
|---|---|
| One repo's conventions, commands, architecture | that repo's `AGENTS.md`, or its skill |
| Conventions shared by the company's repos | the wiki's `AGENTS.md` or its shared skill |
| How the user works in every repo | `global/AGENTS.md` in `angularsen/skills` |
| A repeatable workflow | a skill in `angularsen/skills`, or an existing skill's step |
| A mechanical rule | an existing linter, test, hook or CI check, before any prose |

Check whether the right pointer or rule already exists and was missed; then the fix is sharper wording, not a second copy.

## Write the change

Read [writing-for-agents.md](writing-for-agents.md) before writing. Prefer one line in an existing file to a new file. State the target behaviour, not the forbidden one. Keep transcript content out of shareable files: no customer data, secrets or quotes of private messages.
