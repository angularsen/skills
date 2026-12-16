"""Tests for skill-usage.py: python3 -m unittest discover -s skills/skill-usage/scripts"""
import datetime as dt
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

spec = importlib.util.spec_from_file_location("su", Path(__file__).with_name("skill-usage.py"))
su = importlib.util.module_from_spec(spec)
spec.loader.exec_module(su)

TS = "2026-12-01T10:00:00Z"
SINCE = dt.datetime(2026, 11, 30, tzinfo=su.UTC)
UNTIL = dt.datetime(2026, 12, 2, tzinfo=su.UTC)


def write_jsonl(path: Path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records))


def claude_user(*texts):
    return {"type": "user", "timestamp": TS, "message": {"content": [{"type": "text", "text": t} for t in texts]}}


def claude_skill(name):
    return {"type": "assistant", "timestamp": TS,
            "message": {"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": name}}]}}


def snap_text(last="2026-12-14", machine="pc", **extra):
    until = (dt.date.fromisoformat(last) + dt.timedelta(days=1)).isoformat()
    d = {"schema": 1, "machine": machine, "since": "2026-11-01", "until": until, "timezone": "UTC",
         "sessions": {"claude": 1}, "user_messages": {"codex": 2},
         "skills": {"review": {"invocations": 1, "sessions": 1, "by": {"tool": 1}}},
         "used_together": {}, "unused_installed": ["ship"], "phrases": {"shorter": 1},
         "phrase_patterns": su.PHRASES}
    d.update(extra)
    return json.dumps(d)


def codex_user(text):
    return {"type": "response_item", "timestamp": TS,
            "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": text}]}}


def codex_call(args):
    return {"type": "response_item", "timestamp": TS, "payload": {"type": "function_call", "arguments": args}}


class ScanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.tally = su.Tally({"review", "ship"})

    def test_free_text_never_becomes_a_skill_key(self):
        write_jsonl(self.tmp / "p" / "s.jsonl", [claude_skill("call Kari about the invoice"), claude_skill("review")])
        su.scan_claude(self.tmp, SINCE, UNTIL, self.tally)
        self.assertEqual(self.tally.real_skills(), ["review"])

    def test_mention_and_read_in_one_turn_count_once(self):
        write_jsonl(self.tmp / "rollout-a.jsonl", [
            codex_user("run $review on this"),
            codex_call(json.dumps({"cmd": "cat ~/.agents/skills/review/SKILL.md"})),
            codex_user("again please, $review"),
        ])
        su.scan_codex(self.tmp, SINCE, UNTIL, self.tally)
        self.assertEqual(self.tally.invocations["review"], 2)
        self.assertEqual(self.tally.by_source["review"], {"dollar": 2, "read": 1})

    def test_windows_paths_count_as_reads(self):
        write_jsonl(self.tmp / "rollout-w.jsonl", [
            codex_call(json.dumps({"cmd": r"Get-Content C:\Users\x\.agents\skills\ship\SKILL.md"}))])
        su.scan_codex(self.tmp, SINCE, UNTIL, self.tally)
        self.assertEqual(self.tally.invocations["ship"], 1)

    def test_multi_block_message_counts_once(self):
        write_jsonl(self.tmp / "p" / "s.jsonl", [claude_user("ship it", "and babysit it")])
        su.scan_claude(self.tmp, SINCE, UNTIL, self.tally)
        self.assertEqual(self.tally.user_messages["claude"], 1)
        self.assertEqual(self.tally.phrases["ship_babysit"], 1)

    def test_slash_command_counts_in_its_own_turn(self):
        write_jsonl(self.tmp / "p" / "s.jsonl", [
            claude_skill("review"),
            claude_user("<command-message>review</command-message>\n<command-name>/review</command-name>"),
            claude_skill("review"),
        ])
        su.scan_claude(self.tmp, SINCE, UNTIL, self.tally)
        self.assertEqual(self.tally.invocations["review"], 2)

    def test_outside_window_and_wrappers_ignored(self):
        old = dict(claude_user("ship it"), timestamp="2026-11-01T00:00:00Z")
        write_jsonl(self.tmp / "p" / "s.jsonl", [old, claude_user("<system-reminder>ship it</system-reminder>")])
        su.scan_claude(self.tmp, SINCE, UNTIL, self.tally)
        self.assertEqual(self.tally.user_messages["claude"], 0)


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.out = Path(tempfile.mkdtemp())
        self.empty = Path(tempfile.mkdtemp())
        self.env = mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.empty), "CODEX_HOME": str(self.empty)})
        self.env.start()
        self.addCleanup(self.env.stop)

    def run_snap(self, **kw):
        a = SimpleNamespace(since=None, until=None, machine="pc", if_due=None)
        a.__dict__.update(kw)
        return su.snapshot(a, self.out)

    def test_windows_are_contiguous_and_machines_exact(self):
        self.run_snap(until="2026-12-01")
        (self.out / "2026-12-10-work-pc.json").write_text(json.dumps({"until": "2026-12-11"}))
        self.run_snap(until="2026-12-16", if_due=14)
        snap = json.loads((self.out / "2026-12-15-pc.json").read_text())
        self.assertEqual((snap["since"], snap["until"]), ("2026-12-01", "2026-12-16"))

    def test_invalid_files_do_not_steer_the_schedule(self):
        (self.out / "2026-12-14-pc.json").write_text('{"until": "2026-12-15", "note": "hello"}')
        self.assertIsNone(su.read_snapshot(self.out / "2026-12-14-pc.json"))
        (self.out / "2026-12-13-pc.json").write_text(snap_text("2026-12-13", note="hello"))
        self.assertIsNone(su.read_snapshot(self.out / "2026-12-13-pc.json"))
        self.run_snap(until="2026-12-16", if_due=14)
        self.assertTrue((self.out / "2026-12-15-pc.json").exists())
        self.assertIsNotNone(su.read_snapshot(self.out / "2026-12-15-pc.json"))

    def test_duplicate_keys_and_inconsistent_dates_rejected(self):
        dup = snap_text()[:-1] + ', "phrases": {"shorter": 1}}'
        (self.out / "2026-12-14-pc.json").write_text(dup.replace('"phrases": {"shorter": 1}', '"phrases": "a message"', 1))
        self.assertIsNone(su.read_snapshot(self.out / "2026-12-14-pc.json"))
        (self.out / "2026-12-13-pc.json").write_text(snap_text("2026-12-13", until="2027-01-01"))
        self.assertIsNone(su.read_snapshot(self.out / "2026-12-13-pc.json"))
        (self.out / "2026-12-14-pc.json").write_text(snap_text("2026-12-14"))
        self.assertIsNotNone(su.read_snapshot(self.out / "2026-12-14-pc.json"))

    def test_not_due_includes_same_day_snapshot(self):
        self.run_snap(until="2026-12-16")
        before = (self.out / "2026-12-15-pc.json").stat().st_mtime_ns
        self.run_snap(until="2026-12-16", if_due=14)
        self.assertEqual((self.out / "2026-12-15-pc.json").stat().st_mtime_ns, before)


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.remote = self.tmp / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.remote)], check=True)
        seed = self.tmp / "seed"
        subprocess.run(["git", "clone", "-q", str(self.remote), str(seed)], check=True, capture_output=True)
        (seed / "README.md").write_text("x")
        for c in (["add", "."], ["commit", "-q", "-m", "init"], ["push", "-q", "origin", "HEAD:main"]):
            subprocess.run(["git", "-C", str(seed), *c], check=True, capture_output=True)
        self.out = self.tmp / "metrics"
        self.out.mkdir()
        (self.out / "2026-12-01-pc.json").write_text(snap_text("2026-12-01"))
        real_run = subprocess.run

        def fake_run(cmd, *args, **kw):  # clone the local bare repo instead of GitHub
            if cmd[:2] == ["git", "clone"]:
                cmd = [*cmd[:-2], str(self.remote), cmd[-1]]
            return real_run(cmd, *args, **kw)
        patches = [mock.patch.object(su, "private_repo", return_value=True),
                   mock.patch.object(su.subprocess, "run", side_effect=fake_run)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def remote_files(self):
        r = subprocess.run(["git", "--git-dir", str(self.remote), "ls-tree", "--name-only", "main"],
                           capture_output=True, text=True, check=True)
        return r.stdout.split()

    def test_first_publish_clones_and_keeps_local_snapshots(self):
        with mock.patch.object(su, "verify_clone", return_value=True):  # the test clone's origin is a local path
            self.assertTrue(su.ensure_clone(self.out, "o/m"))
        self.assertTrue((self.out / ".git").exists())
        self.assertEqual(sorted(p.name for p in self.out.iterdir() if p.name != ".git"),
                         ["2026-12-01-pc.json", "README.md"])

    def test_publish_pushes_all_pending_snapshots(self):
        self._as_clone(self.out)
        self.assertEqual(su.publish(self.out, "o/m"), 0)
        (self.out / "2026-12-15-pc.json").write_text(snap_text("2026-12-15"))
        (self.out / "2026-12-29-pc.json").write_text(snap_text("2026-12-29"))
        (self.out / "notes.json").write_text('{"text": "a private message"}')
        (self.out / "2026-12-30-pc.json").write_text('{"text": "a private message"}')
        (self.out / "2026-12-31-pc.json").write_text(snap_text("2026-12-31", text="a private message"))
        self.assertEqual(su.publish(self.out, "o/m"), 0)
        self.assertEqual(sorted(f for f in self.remote_files() if f.endswith(".json")),
                         ["2026-12-01-pc.json", "2026-12-15-pc.json", "2026-12-29-pc.json"])

    def test_failed_commit_leaves_nothing_staged(self):
        self._as_clone(self.out)
        hook = self.out / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        self.assertEqual(su.publish(self.out, "o/m"), 1)
        hook.unlink()
        self.assertEqual(su.publish(self.out, "o/m"), 0)
        self.assertIn("2026-12-01-pc.json", self.remote_files())

    def test_clash_on_first_clone_keeps_every_local_file(self):
        subprocess.run(["git", "clone", "-q", str(self.remote), str(self.tmp / "s2")], check=True, capture_output=True)
        (self.tmp / "s2" / "2026-12-15-pc.json").write_text(snap_text("2026-12-15"))
        for c in (["add", "."], ["commit", "-q", "-m", "x"], ["push", "-q", "origin", "HEAD:main"]):
            subprocess.run(["git", "-C", str(self.tmp / "s2"), *c], check=True, capture_output=True)
        (self.out / "2026-12-15-pc.json").write_text(snap_text("2026-12-15"))
        self.assertFalse(su.ensure_clone(self.out, "o/m"))
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["2026-12-01-pc.json", "2026-12-15-pc.json"])

    def _as_clone(self, out):
        if not (out / ".git").exists():
            subprocess.run(["git", "init", "-q", "-b", "main", str(out)], check=True)
            subprocess.run(["git", "-C", str(out), "remote", "add", "origin", str(self.remote)], check=True)
            subprocess.run(["git", "-C", str(out), "fetch", "-q", "origin"], check=True)
            subprocess.run(["git", "-C", str(out), "reset", "-q", "origin/main"], check=True)
            subprocess.run(["git", "-C", str(out), "branch", "-q", "-u", "origin/main"], check=True)
        return True

    def test_wrong_origin_is_refused(self):
        self._as_clone(self.out)
        self.assertFalse(su.ensure_clone(self.out, "angularsen/agent-metrics"))
        subprocess.run(["git", "-C", str(self.out), "remote", "set-url", "origin",
                        "https://evil.example/github.com/angularsen/agent-metrics"], check=True)
        self.assertFalse(su.ensure_clone(self.out, "angularsen/agent-metrics"))
        subprocess.run(["git", "-C", str(self.out), "remote", "set-url", "origin",
                        "https://github.com/angularsen/agent-metrics.git"], check=True)
        self.assertTrue(su.ensure_clone(self.out, "angularsen/agent-metrics"))


class MetricsRepoTest(unittest.TestCase):
    def run_with(self, env, login="someone", rc=0, gh=True):
        result = SimpleNamespace(returncode=rc, stdout=login + "\n", stderr="")
        with mock.patch.dict(os.environ, env, clear=False), \
                mock.patch.object(su.shutil, "which", return_value="/bin/gh" if gh else None), \
                mock.patch.object(su.subprocess, "run", return_value=result) as run:
            if "SKILLS_METRICS_REPO" not in env:
                os.environ.pop("SKILLS_METRICS_REPO", None)
            return su.metrics_repo(), run

    def test_override_wins_without_calling_gh(self):
        repo, run = self.run_with({"SKILLS_METRICS_REPO": "org/metrics"})
        self.assertEqual(repo, "org/metrics")
        run.assert_not_called()

    def test_default_is_the_signed_in_users_repo(self):
        repo, run = self.run_with({"GH_HOST": "ghe.example.com"}, login="someone")
        self.assertEqual(repo, "someone/agent-metrics")
        self.assertEqual(run.call_args.kwargs["env"]["GH_HOST"], "github.com")

    def test_no_repo_when_gh_is_missing_or_signed_out(self):
        self.assertIsNone(self.run_with({}, gh=False)[0])
        self.assertIsNone(self.run_with({}, rc=1, login="")[0])
        self.assertIsNone(self.run_with({}, login="bad/login")[0])


class PrivateRepoTest(unittest.TestCase):
    def check(self, stdout, rc=0, repo="me/agent-metrics"):
        result = SimpleNamespace(returncode=rc, stdout=stdout, stderr="")
        with mock.patch.dict(os.environ, {"GH_HOST": "ghe.example.com"}), \
                mock.patch.object(su.shutil, "which", return_value="/bin/gh"), \
                mock.patch.object(su.subprocess, "run", return_value=result) as run:
            ok = su.private_repo(repo)
        self.assertEqual(run.call_args.kwargs["env"]["GH_HOST"], "github.com")  # never the enterprise host
        return ok

    def test_private_repo_with_the_requested_name_passes(self):
        self.assertTrue(self.check("Me/Agent-Metrics PRIVATE\n"))

    def test_public_missing_or_redirected_repos_fail(self):
        self.assertFalse(self.check("me/agent-metrics PUBLIC\n"))
        self.assertFalse(self.check("", rc=1))
        self.assertFalse(self.check("someone-else/agent-metrics PRIVATE\n"))


if __name__ == "__main__":
    unittest.main()
