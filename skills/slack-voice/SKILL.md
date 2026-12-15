---
name: slack-voice
description: Write and post Slack messages on the user's behalf in their own voice, ending with a small italic note naming the agent and session that posted it. Use whenever an agent posts, replies or reports to Slack for the user, e.g. "reply on Slack", "notify back on Slack when deployed", "tell them in the thread", "post a status update".
license: MIT
---

# Slack voice

Post to Slack as the user: their tone, their language, and an honest footer saying an agent wrote it.

## Before posting

1. Read [references/voice.md](references/voice.md). Write the message the way the user would, not the way an assistant would.
2. Reply where the conversation is. When answering a thread, post in that thread (`thread_ts`), not as a new channel message. Mention the person who asked only when they need to act or were waiting.
3. Match the thread's language. Team channels are Norwegian bokmål with æ, ø and å; English only where the thread is English.
4. Check every fact against what you actually did: a PR merged, a deploy finished, a check passed. Link the evidence (PR, release, page). Never announce a deploy that has not finished; say what is pending instead.
5. Repository or user instructions about wording (terminology, "25%" without a space, product names) apply here too.

The user's request to notify on Slack authorizes the posts that request describes. Anything beyond it (new channels, other people's DMs, sensitive data, customer personal data) needs the user first.

## Footer

End every message with one italic line, separated by a blank line, generated at post time:

```bash
python3 <skill-dir>/scripts/slack-footer.py "Claude Opus 5.5"   # Claude: pass your model label
python3 <skill-dir>/scripts/slack-footer.py                      # Codex: label read from config.toml
python3 <skill-dir>/scripts/slack-footer.py --lang en "…"        # English thread
```

Example output:

```text
_🤖 Sendt av Claude Opus 5.5 for Andreas · T3 Code · «Kanseller med gebyr»_
```

- The session name is the T3 Code thread title when the session runs in T3 Code, else the provider's own session name. It is read at call time, so a renamed thread shows the new name. Titles often come from the first prompt: check it before posting, and when it holds anything the channel's readers should not see (customer or personal data, credentials, internal-only detail), set `AGENT_SESSION_NAME` to a short neutral description of the work.
- Italics is the quietest formatting the Slack markdown API offers. When posting through the Web API with Block Kit, put the same text in a `context` block instead, which renders small and grey.
- Never type the footer by hand or reuse an old one. If the script fails, fix the cause or set `AGENT_MODEL_LABEL`, `AGENT_HARNESS_LABEL`, `AGENT_SESSION_NAME` or `SLACK_VOICE_OWNER`.
- Set `SLACK_VOICE_OWNER` to the user's first name when the script cannot find it (it reads `git config user.name` otherwise).

## After posting

Report the message link to the user. If you promised a later follow-up ("melder fra når det er ute"), keep the promise in the same thread.
