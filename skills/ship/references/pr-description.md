# PR description (fallback)

For repositories without their own `pr` skill or PR template. Adapted from tstack's [`file-pr`](https://github.com/t3dotgg/tstack/blob/b4260d887cf22bd26617cdf86847138577d46414/skills/file-pr/SKILL.md).

## Title

What changes for the user or developer, in the repository's commit-subject style. Under 65 characters on GitHub, since the squash merge appends ` (#123)`.

## Body

Short: most PRs need under 200 words of prose. Pictures and tables replace paragraphs.

1. **The problem**, first: what was wrong or missing and who saw it, in one to three sentences. A short before/after example only when it makes the problem obvious.
2. **What changed**, as a few bullets: behaviour first, then any non-obvious implementation choice. No file-by-file tour, no session narrative.
3. **Visual proof** for UI changes (see [visual-proof.md](visual-proof.md)).
4. **Verification:** what was run and what it showed. Name what was not run and why. `Tests kept: none` is fine when tests were temporary.
5. **Review:** reviewer model and rounds, and any author decisions the reviewer did not approve.
6. The `agent-footer` block, last. In a public repository, strip the account and host lines as that skill says.

Check for secrets and personal data before posting, and read the body back after creating the PR.
