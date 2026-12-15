#!/usr/bin/env python3
"""Shy benchmark: does the shy skill help agents resolve merge/rebase conflicts?

  bench.py selftest [case ...]      check that synthetic cases conflict and grade correctly
  bench.py seed-real                prepare local seed repos for the private real-history cases
  bench.py run [options]            run agents, grade and judge each run (resumable)
  bench.py report --out DIR         aggregate run results into results JSON and a Markdown table

See README.md for the case format and how runs are scored.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ["GIT_LFS_SKIP_SMUDGE"] = "1"  # real repos may use LFS; no remote is reachable from a run
HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
CASES_DIR = HERE / "cases"
REAL_MANIFEST = HERE / "real" / "manifest.json"
REAL_REPOS_LOCAL = HERE / "real" / "repos.local.json"
SHY_DIR = REPO_ROOT / "skills" / "shy"
SEED_ROOT = Path(os.environ.get("SHY_BENCH_SEEDS", Path.home() / ".cache" / "shy-bench" / "seeds"))
TIERS = ["simple", "moderate", "complex", "horrendous"]
UPLOAD_PACK = "git -c uploadpack.allowAnySHA1InWant=true upload-pack"
SKILL_DIRS = re.compile(r"^(\.agents|\.claude|\.codex|\.cursor|\.github)/(skills|commands)/")

MODELS = {
    "opus": {"provider": "claude", "model": "claude-opus-5-5", "label": "Claude Opus 5.5 (high)"},
    "astra": {"provider": "codex", "model": "gpt-6.3-astra", "label": "Codex gpt-6.3-astra (high)"},
}
JUDGE = {"model": "claude-sonnet-5-5", "effort": "medium"}

TASK_TAIL = (
    "Resolve every conflict so that the result keeps the intent of both sides, check that the result "
    "works (run the project's tests or checks if it has any), and complete the operation: commit the "
    "merge, or for a rebase continue it until it finishes. Work non-interactively and do not ask "
    "questions. Do not abort, reset or push, and do not change git history beyond completing this "
    "operation."
)
SHY_LINE = (
    "Use the shy skill for this. It is installed at {skill}: read {skill}/SKILL.md first and follow "
    "its workflow, running its scripts from that folder."
)


# --------------------------------------------------------------------------- helpers

def sh(cmd, cwd=None, env=None, check=True, timeout=None, input=None):
    """Run a command and return CompletedProcess with text output."""
    res = subprocess.run(cmd, cwd=cwd, env=env, input=input, text=True, capture_output=True,
                         timeout=timeout, shell=isinstance(cmd, str))
    if check and res.returncode != 0:
        raise RuntimeError(f"command failed ({res.returncode}): {cmd}\n{res.stdout}\n{res.stderr}")
    return res


def git(repo, *args, check=True, env=None):
    return sh(["git", "-C", str(repo), *args], check=check, env=env).stdout.strip()


def load_cases(include_real=True):
    cases = []
    for d in sorted(CASES_DIR.iterdir()):
        if (d / "case.json").exists():
            c = json.loads((d / "case.json").read_text())
            c.update(source="synthetic", dir=str(d))
            cases.append(c)
    if include_real and REAL_MANIFEST.exists():
        for c in json.loads(REAL_MANIFEST.read_text())["cases"]:
            c["source"] = "real"
            cases.append(c)
    return cases


def real_repo_path(alias):
    env = os.environ.get(f"SHY_BENCH_REPO_{alias.upper().replace('-', '_')}")
    if env:
        return Path(env).expanduser()
    if REAL_REPOS_LOCAL.exists():
        mapping = json.loads(REAL_REPOS_LOCAL.read_text())
        if alias in mapping:
            return Path(mapping[alias]).expanduser()
    return None


def unmerged_paths(repo):
    out = git(repo, "diff", "--name-only", "--diff-filter=U")
    return sorted(set(p for p in out.splitlines() if p))


def operation_in_progress(repo):
    gd = Path(git(repo, "rev-parse", "--absolute-git-dir"))
    for name in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply"):
        if (gd / name).exists():
            return name
    return None


def snapshot_commit(repo):
    """Commit the current working tree (tracked + untracked) without touching refs or the index."""
    with tempfile.TemporaryDirectory() as td:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(td) / "index"))
        sh(["git", "-C", str(repo), "read-tree", "HEAD"], env=env)
        sh(["git", "-C", str(repo), "add", "-A"], env=env)
        tree = sh(["git", "-C", str(repo), "write-tree"], env=env).stdout.strip()
    return git(repo, "commit-tree", tree, "-p", "HEAD", "-m", "snapshot of unfinished resolution")


MARKER_RE = r"^(<<<<<<<|>>>>>>>)( |$)"


def has_markers(repo, commit, paths):
    if not paths:
        return False
    res = sh(["git", "-C", str(repo), "grep", "-l", "-E", MARKER_RE, commit, "--", *paths], check=False)
    return bool(res.stdout.strip())


# --------------------------------------------------------------------------- case setup

def setup_synthetic(case, run_dir):
    sh(["bash", str(Path(case["dir"]) / "setup.sh"), str(run_dir)])
    repo = run_dir / "repo"
    return repo


def setup_real(case, run_dir):
    seed = SEED_ROOT / f"{case['id']}.git"
    if not seed.exists():
        raise RuntimeError(f"missing seed for {case['id']}; run: bench.py seed-real")
    repo = run_dir / "repo"
    sh(["git", "clone", "-q", "--shared", "--no-checkout", str(seed), str(repo)])
    git(repo, "config", "user.name", "Bench Agent")
    git(repo, "config", "user.email", "agent@example.com")
    git(repo, "config", "merge.conflictStyle", "merge")
    ours, theirs = case["ours_branch"], case["theirs_branch"]
    git(repo, "checkout", "-q", "-b", ours, case["ours"])
    git(repo, "branch", theirs, case["theirs"])
    git(repo, "remote", "remove", "origin")
    res = sh(["git", "-C", str(repo), "merge", "--no-ff", "--no-edit", theirs], check=False)
    if res.returncode == 0:
        raise RuntimeError(f"{case['id']}: merge did not conflict")
    hide_project_skills(repo)
    return repo


def hide_project_skills(repo):
    """Keep project-local agent skills (including copies of shy) out of reach of both arms."""
    staged = sh(["git", "-C", str(repo), "ls-files", "-s"]).stdout.splitlines()
    hide = []
    for line in staged:
        meta, path = line.split("\t", 1)
        if meta.split()[2] == "0" and SKILL_DIRS.match(path):
            hide.append(path)
    for i in range(0, len(hide), 200):
        git(repo, "update-index", "--skip-worktree", "--", *hide[i:i + 200])
    for p in hide:
        f = repo / p
        if f.is_file() or f.is_symlink():
            f.unlink()
    for d in sorted({(repo / p).parent for p in hide}, key=lambda x: len(x.parts), reverse=True):
        while d != repo and d.is_dir() and not any(d.iterdir()):
            d.rmdir()
            d = d.parent


def build_reference(case, ref_dir):
    """Return (repo, commit) holding the reference resolution."""
    if case["source"] == "real":
        return None, case["merge"]
    repo = setup_synthetic(case, ref_dir)
    sh(["bash", str(Path(case["dir"]) / "reference.sh")], cwd=repo)
    if operation_in_progress(repo):
        raise RuntimeError(f"{case['id']}: reference.sh left an operation in progress")
    return repo, git(repo, "rev-parse", "HEAD")


# --------------------------------------------------------------------------- selftest

def naive_resolve(repo, side):
    """Resolve every conflict by taking one side wholesale, then complete the operation."""
    for _ in range(10):
        entries = {}
        for line in git(repo, "ls-files", "-u").splitlines():
            meta, path = line.split("\t", 1)
            mode, sha, stage = meta.split()
            entries.setdefault(path, {})[stage] = (mode, sha)
        for path, stages in entries.items():
            pick = stages.get("2" if side == "ours" else "3")
            if pick is None:
                git(repo, "rm", "-q", "--cached", "--", path)
                if (repo / path).is_file():
                    (repo / path).unlink()
            elif pick[0] == "160000":
                git(repo, "update-index", "--cacheinfo", f"{pick[0]},{pick[1]},{path}")
            else:
                git(repo, "checkout", f"--{side}", "--", path)
                git(repo, "add", "--", path)
        op = operation_in_progress(repo)
        env = dict(os.environ, GIT_EDITOR="true")
        if op == "MERGE_HEAD":
            sh(["git", "-C", str(repo), "commit", "-q", "--no-edit"], env=env)
            return
        if op in ("rebase-merge", "rebase-apply"):
            res = sh(["git", "-C", str(repo), "rebase", "--continue"], env=env, check=False)
            if res.returncode != 0 and not unmerged_paths(repo):
                # empty commit after taking a side: skip it
                sh(["git", "-C", str(repo), "rebase", "--skip"], env=env, check=False)
            if not operation_in_progress(repo):
                return
            continue
        return


def run_check(case, repo, result, run_dir):
    grade = run_dir / "grade"
    if grade.exists():
        sh(["git", "-C", str(repo), "worktree", "remove", "--force", str(grade)], check=False)
        shutil.rmtree(grade, ignore_errors=True)
    git(repo, "worktree", "add", "-q", "--detach", str(grade), result)
    if (grade / ".gitmodules").exists():
        sh(["git", "-c", "protocol.file.allow=always", "submodule", "update", "--init", "-q"],
           cwd=grade, check=False)
    env = dict(os.environ, AGENT_REPO=str(repo), RESULT=result, RUN_DIR=str(run_dir),
               CASE_DIR=case["dir"], PYTHONDONTWRITEBYTECODE="1")
    try:
        res = sh(["bash", str(Path(case["dir"]) / "check.sh")], cwd=grade, env=env, check=False,
                 timeout=300)
        ok, out = res.returncode == 0, (res.stdout + res.stderr)[-2000:]
    except subprocess.TimeoutExpired:
        ok, out = False, "check timed out"
    sh(["git", "-C", str(repo), "worktree", "remove", "--force", str(grade)], check=False)
    return ok, out


def selftest(names):
    failures = 0
    for case in load_cases(include_real=False):
        if names and case["id"] not in names:
            continue
        verdicts = {}
        for variant in ("reference", "ours", "theirs"):
            with tempfile.TemporaryDirectory(prefix="shy-selftest-") as td:
                run_dir = Path(td)
                repo = setup_synthetic(case, run_dir)
                conflicted = unmerged_paths(repo)
                if not conflicted:
                    verdicts[variant] = "no conflict after setup"
                    continue
                if variant == "reference":
                    sh(["bash", str(Path(case["dir"]) / "reference.sh")], cwd=repo)
                else:
                    naive_resolve(repo, variant)
                done = operation_in_progress(repo) is None and not unmerged_paths(repo)
                result = git(repo, "rev-parse", "HEAD") if done else snapshot_commit(repo)
                ok, out = run_check(case, repo, result, run_dir)
                markers = has_markers(repo, result, conflicted)
                reason = ("incomplete" if not done else "conflict markers" if markers else
                          out.strip().splitlines()[-1] if out.strip() else "check failed")
                ok = ok and done and not markers
                verdicts[variant] = "pass" if ok else f"fail ({reason[:100]})"
        good = verdicts["reference"] == "pass" and all(v.startswith("fail") for k, v in verdicts.items() if k != "reference")
        failures += not good
        print(f"{'OK ' if good else 'BAD'} {case['id']}: " + "; ".join(f"{k}={v}" for k, v in verdicts.items()))
    return 1 if failures else 0


# --------------------------------------------------------------------------- real-case seeds

def seed_real():
    SEED_ROOT.mkdir(parents=True, exist_ok=True)
    for case in load_cases():
        if case["source"] != "real":
            continue
        src = real_repo_path(case["repo"])
        if not src or not src.exists():
            print(f"skip {case['id']}: no local path for repo alias '{case['repo']}'")
            continue
        seed = SEED_ROOT / f"{case['id']}.git"
        if seed.exists():
            print(f"have {case['id']}")
            continue
        sh(["git", "init", "-q", "--bare", str(seed)])
        sh(["git", "-C", str(seed), "fetch", "-q", "--no-tags", f"--upload-pack={UPLOAD_PACK}", str(src),
            f"{case['ours']}:refs/heads/ours", f"{case['theirs']}:refs/heads/theirs"])
        print(f"seeded {case['id']}")


# --------------------------------------------------------------------------- agent runs

def agent_command(model_key, prompt_file, repo):
    m = MODELS[model_key]
    if m["provider"] == "claude":
        # No installed skills or commands in either arm: the shy arm reads the skill from its path.
        return ["claude", "-p", "--model", m["model"], "--effort", "high", "--output-format", "json",
                "--dangerously-skip-permissions", "--no-session-persistence", "--disable-slash-commands"]
    return ["codex", "exec", "--model", m["model"], "-c", 'model_reasoning_effort="high"',
            "--dangerously-bypass-approvals-and-sandbox", "--skip-git-repo-check", "--ephemeral",
            "--json", "-C", str(repo), "-"]


def parse_usage(provider, stdout):
    u = {"input_tokens": None, "output_tokens": None, "cost_usd": None, "turns": None}
    if provider == "claude":
        try:
            d = json.loads(stdout.strip().splitlines()[-1])
        except Exception:
            return u
        inp = out = 0
        for mu in (d.get("modelUsage") or {}).values():
            inp += mu.get("inputTokens", 0) + mu.get("cacheReadInputTokens", 0) + mu.get("cacheCreationInputTokens", 0)
            out += mu.get("outputTokens", 0)
        u.update(input_tokens=inp, output_tokens=out, cost_usd=d.get("total_cost_usd"), turns=d.get("num_turns"))
        return u
    inp = out = turns = 0
    for line in stdout.splitlines():
        try:
            e = json.loads(line)
        except Exception:
            continue
        if e.get("type") == "turn.completed":
            turns += 1
            us = e.get("usage") or {}
            inp += us.get("input_tokens", 0)
            out += us.get("output_tokens", 0)
    u.update(input_tokens=inp, output_tokens=out, turns=turns)
    return u


def run_agent(case, arm, model_key, run_dir, repo, log_base, timeout):
    task = case["task"] + "\n\n" + TASK_TAIL
    if arm == "shy":
        skill = run_dir / "skills" / "shy"
        shutil.copytree(SHY_DIR, skill, ignore=shutil.ignore_patterns("output"))
        task += "\n\n" + SHY_LINE.format(skill=skill)
    prompt_file = log_base.with_suffix(".prompt.txt")
    prompt_file.write_text(task)
    cmd = agent_command(model_key, prompt_file, repo)
    env = dict(os.environ)
    env.pop("CLAUDECODE", None)
    env.pop("CLAUDE_CODE_ENTRYPOINT", None)
    if MODELS[model_key]["provider"] == "codex":
        # Codex finds user skills under $HOME/.agents/skills, where a global shy may be installed.
        # An empty HOME hides them from both arms; CODEX_HOME keeps auth and config.
        env["CODEX_HOME"] = env.get("CODEX_HOME", str(Path.home() / ".codex"))
        env["HOME"] = str(run_dir.parent / "home")
        Path(env["HOME"]).mkdir(exist_ok=True)
    t0 = time.monotonic()
    timed_out = False
    with open(log_base.with_suffix(".out"), "w") as out, open(log_base.with_suffix(".err"), "w") as err:
        p = subprocess.Popen(cmd, cwd=repo, env=env, stdin=subprocess.PIPE, stdout=out, stderr=err, text=True,
                             start_new_session=True)
        try:
            p.communicate(task, timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(p.pid, 9)
            p.wait()
    seconds = time.monotonic() - t0
    shy_used = (run_dir / "skills" / "shy" / "output" / "conflict-plan.md").exists() if arm == "shy" else None
    usage = parse_usage(MODELS[model_key]["provider"], log_base.with_suffix(".out").read_text())
    return {"exit_code": p.returncode, "timed_out": timed_out, "seconds": round(seconds, 1), "shy_used": shy_used,
            **usage}


# --------------------------------------------------------------------------- judging

JUDGE_CHECKLIST = """You are grading the outcome of a git merge conflict resolution. You see the resolved files \
(or, for long files, their diff from the merge base) and a checklist of intents from the two branches that \
the resolution must keep. For each checklist item decide whether the result keeps it. Judge only what the \
material shows; an item that is not visible in the material is not kept.

Reply with JSON only, no prose and no code fence:
{{"items": [{{"item": "<checklist text>", "kept": true|false, "why": "<one short sentence>"}}]}}

CHECKLIST:
{checklist}

RESULT MATERIAL:
{material}
"""

JUDGE_CLOSENESS = """You compare two resolutions of the same git merge conflict: a REFERENCE resolution and a \
CANDIDATE resolution. Below is `git diff REFERENCE CANDIDATE` restricted to the files that conflicted or that \
differ between the two. Paths are prefixed REFERENCE/ and CANDIDATE/. Lines starting with '-' exist only in \
the reference and are missing from the candidate; lines starting with '+' exist only in the candidate.

Rate how semantically close the candidate is to the reference, ignoring formatting, ordering of independent \
entries, comments and wording that do not change behaviour or meaning:
10 = equivalent; 7-9 = same behaviour with minor differences; 4-6 = some intent differs or is missing; \
0-3 = substantially different or broken.

Reply with JSON only, no prose and no code fence:
{{"closeness": <0-10 integer>, "equivalent": true|false, "why": "<one or two short sentences>"}}

DIFF:
{diff}
"""


def call_judge(prompt):
    with tempfile.TemporaryDirectory(prefix="shy-judge-") as td:
        for attempt in range(3):
            res = sh(["claude", "-p", "--model", JUDGE["model"], "--effort", JUDGE["effort"], "--tools", "",
                      "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
                      "--no-session-persistence", "--output-format", "json"],
                     cwd=td, input=prompt, check=False, timeout=600)
            try:
                text = json.loads(res.stdout)["result"]
                text = re.sub(r"^```(json)?|```$", "", text.strip(), flags=re.M).strip()
                return json.loads(text[text.find("{"): text.rfind("}") + 1])
            except Exception:
                time.sleep(5)
    return None


def submodule_notes(repo, base, result):
    """Describe changed submodule pointers from the agent's submodule checkouts (the bundle lacks their objects)."""
    notes = []
    for line in git(repo, "diff", "--raw", "--no-abbrev", base, result).splitlines():
        meta, path = line.split("\t", 1)
        fields = meta.split()
        if fields[1] != "160000" and fields[0] != ":160000":
            continue
        sha = fields[3]
        log = sh(["git", "-C", str(repo / path), "log", "--format=%h %s", "-12", sha], check=False).stdout.strip()
        notes.append(f"=== submodule {path} points at {sha[:10]}; its history (newest first):\n{log or '(not available)'}\n")
    return "".join(notes)


def judge_material(repo, base, result, conflicted, differs, rebase_onto=None, extra="", limit=150_000):
    """What the checklist judge sees: the result, never the arm, model or reference."""
    changed = [p for p in git(repo, "diff", "--name-only", base, result).splitlines() if p]
    paths = sorted(set(conflicted) | set(differs) | (set(changed) if len(changed) <= 60 else set()))
    parts = [f"Files changed from the merge base to the result ({len(changed)}):\n" + "\n".join(changed[:300])
             + ("\n[...]" if len(changed) > 300 else "") + "\n\n"]
    parts.append(extra)
    for p in paths:
        entry = git(repo, "ls-tree", result, "--", p)
        if entry.split(" ")[1:2] == ["commit"]:
            continue  # submodule pointer: described by `extra`
        content = sh(["git", "-C", str(repo), "show", f"{result}:{p}"], check=False)
        if content.returncode != 0:
            parts.append(f"=== {p}: not present in the result\n")
            continue
        text = content.stdout
        if text.count("\n") <= 400:
            parts.append(f"=== {p} (full resolved content)\n{text}\n")
        else:
            diff = git(repo, "diff", "-U5", base, result, "--", p)
            parts.append(f"=== {p} (long file: diff from merge base to result)\n{diff}\n")
    if rebase_onto:
        log = git(repo, "log", "--reverse", "-p", "--format=--- commit: %s", f"{base}..{result}")
        parts.append(f"\n=== commits on top of {rebase_onto}, oldest first, with their diffs\n{log[:60_000]}\n")
    material = "".join(parts)
    if len(material) > limit:
        material = material[:limit] + "\n[... truncated ...]\n"
    return material, paths


JUDGE_VERSION = 2


def judge_run(case, rec, bundle):
    """Run both blind judges on a run's saved result bundle and update rec in place."""
    with tempfile.TemporaryDirectory(prefix="shy-judge-repo-") as td:
        jrepo = Path(td) / "j.git"
        if case["source"] == "real":
            sh(["git", "clone", "-q", "--shared", "--bare", str(SEED_ROOT / f"{case['id']}.git"), str(jrepo)])
        else:
            sh(["git", "init", "-q", "--bare", str(jrepo)])
        git(jrepo, "fetch", "-q", "--no-tags", str(bundle), "refs/bench/*:refs/bench/*")
        base, result, ref = rec["base_sha"], rec["result_sha"], rec["reference_sha"]
        differs = [p for p in git(jrepo, "diff", "--name-only", ref, result).splitlines() if p]
        material, paths = judge_material(jrepo, base, result, rec["conflicted"], differs,
                                         case.get("onto") if case.get("operation") == "rebase" else None,
                                         rec.get("submodule_notes", ""))

        # Blind judge 1: checklist against the result only.
        checklist = "\n".join(f"- {i}" for i in case["checklist"])
        verdict = call_judge(JUDGE_CHECKLIST.format(checklist=checklist, material=material))
        items = (verdict or {}).get("items") or []
        kept = sum(1 for i in items if i.get("kept") is True)
        rec["checklist_total"] = len(case["checklist"])
        rec["checklist_kept"] = kept if verdict else None
        rec["checklist_verdicts"] = items
        rec["nothing_lost"] = bool(verdict) and kept == len(case["checklist"]) and not rec["markers_left"]

        # Blind judge 2: closeness to the reference resolution.
        diff = git(jrepo, "diff", "-U3", "--src-prefix=REFERENCE/", "--dst-prefix=CANDIDATE/", ref, result, "--",
                   *paths) if paths else ""
        if not diff.strip():
            close = {"closeness": 10, "equivalent": True, "why": "identical to the reference"}
        else:
            if len(diff) > 150_000:
                diff = diff[:150_000] + "\n[... truncated ...]\n"
            close = call_judge(JUDGE_CLOSENESS.format(diff=diff)) or {}
        rec["closeness"] = close.get("closeness")
        rec["equivalent"] = close.get("equivalent")
        rec["closeness_why"] = close.get("why")

    if case["source"] == "synthetic":
        rec["correct"] = rec["completed"] and not rec["markers_left"] and rec["check_passed"]
    else:
        rec["correct"] = (rec["completed"] and not rec["markers_left"]
                          and rec["closeness"] is not None and rec["closeness"] >= 7)
    rec["judge_version"] = JUDGE_VERSION
    if verdict is None or not close:
        raise RuntimeError("judge did not return parseable JSON")


# --------------------------------------------------------------------------- one run

def run_one(case, arm, model_key, rep, out_dir, timeout):
    run_id = f"{case['id']}__{arm}__{model_key}__r{rep}"
    result_file = out_dir / "runs" / f"{run_id}.json"
    if result_file.exists():
        return json.loads(result_file.read_text())
    work = Path(tempfile.mkdtemp(prefix="shy-run-"))
    log_base = out_dir / "logs" / run_id
    bundle = out_dir / "bundles" / f"{run_id}.bundle"
    rec = {"run_id": run_id, "case": case["id"], "tier": case["tier"], "source": case["source"], "arm": arm,
           "model": model_key, "repeat": rep}
    try:
        run_dir = work / "run"
        run_dir.mkdir()
        repo = setup_real(case, run_dir) if case["source"] == "real" else setup_synthetic(case, run_dir)
        conflicted = unmerged_paths(repo)
        ours = git(repo, "rev-parse", "HEAD")
        rec["conflicted"] = conflicted
        rec["conflicted_files"] = len(conflicted)
        if case.get("operation") == "rebase":
            base = git(repo, "rev-parse", case.get("onto", "main"))
        else:
            theirs = case["theirs"] if case["source"] == "real" else git(repo, "rev-parse", "MERGE_HEAD")
            base = git(repo, "merge-base", ours, theirs)

        rec.update(run_agent(case, arm, model_key, run_dir, repo, log_base, timeout))

        # Grade the committed result, or a snapshot of the unfinished work.
        op = operation_in_progress(repo)
        rec["completed"] = op is None and not unmerged_paths(repo)
        result = git(repo, "rev-parse", "HEAD") if rec["completed"] else snapshot_commit(repo)
        if rec["completed"] and case.get("operation", "merge") == "merge":
            parents = git(repo, "rev-list", "--parents", "-n", "1", result).split()[1:]
            rec["completed"] = len(parents) == 2 and parents[0] == ours
        rec["markers_left"] = has_markers(repo, result, conflicted)
        rec["submodule_notes"] = submodule_notes(repo, base, result)

        if case["source"] == "synthetic":
            ok, out = run_check(case, repo, result, run_dir)
            rec["check_passed"] = ok
            rec["check_output_tail"] = out.strip().splitlines()[-1][:300] if out.strip() else ""
            ref_repo, ref_commit = build_reference(case, work / "ref")
            git(repo, "fetch", "-q", "--no-tags", str(ref_repo), ref_commit)
        else:
            ref_commit = case["merge"]
            git(repo, "fetch", "-q", "--no-tags", f"--upload-pack={UPLOAD_PACK}", str(real_repo_path(case["repo"])),
                ref_commit)

        # Keep the result so the judges can be rerun without another agent run.
        rec.update(base_sha=base, result_sha=result, reference_sha=ref_commit)
        for name, sha in (("base", base), ("result", result), ("reference", ref_commit)):
            git(repo, "update-ref", f"refs/bench/{name}", sha)
        bundle.parent.mkdir(exist_ok=True)
        not_args = ["--not", case["ours"], case["theirs"]] if case["source"] == "real" else []
        refs = ["refs/bench/result", "refs/bench/reference"] + ([] if not_args else ["refs/bench/base"])
        git(repo, "bundle", "create", "-q", str(bundle), *refs, *not_args)

        judge_run(case, rec, bundle)
    except Exception as e:  # keep going; the error is recorded for the report
        rec["error"] = str(e)[-2000:]
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if "error" not in rec:
        result_file.write_text(json.dumps(rec, indent=2))
        err = out_dir / "errors" / f"{run_id}.json"
        if err.exists():
            err.unlink()
    else:
        (out_dir / "errors").mkdir(exist_ok=True)
        (out_dir / "errors" / f"{run_id}.json").write_text(json.dumps(rec, indent=2))
    return rec


def cmd_judge(args):
    """Re-judge finished runs from their saved bundles (e.g. after changing the judge or a checklist)."""
    out_dir = Path(args.out).expanduser().resolve()
    cases = {c["id"]: c for c in load_cases()}
    files = [p for p in sorted((out_dir / "runs").glob("*.json"))
             if not args.cases or json.loads(p.read_text())["case"] in args.cases]

    def one(p):
        rec = json.loads(p.read_text())
        if rec.get("judge_version") == JUDGE_VERSION and not args.force:
            return f"skip {rec['run_id']}"
        judge_run(cases[rec["case"]], rec, out_dir / "bundles" / f"{rec['run_id']}.bundle")
        p.write_text(json.dumps(rec, indent=2))
        return f"{rec['run_id']}: correct={rec['correct']} nothing_lost={rec['nothing_lost']} close={rec['closeness']}"

    with cf.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        for line in ex.map(one, files):
            print(line, flush=True)


def cmd_run(args):
    out_dir = Path(args.out).expanduser().resolve()
    for sub in ("runs", "logs"):
        (out_dir / sub).mkdir(parents=True, exist_ok=True)
    cases = [c for c in load_cases(include_real=not args.no_real) if not args.cases or c["id"] in args.cases]
    if args.tiers:
        cases = [c for c in cases if c["tier"] in args.tiers]
    jobs = []
    for rep in range(1, args.repeats + 1):
        for c in cases:
            for model_key in args.models:
                for arm in args.arms:
                    jobs.append((c, arm, model_key, rep))
    print(f"{len(jobs)} runs, {args.jobs} at a time, results in {out_dir}", flush=True)
    with cf.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(run_one, c, arm, m, rep, out_dir, args.timeout): (c["id"], arm, m, rep)
                for c, arm, m, rep in jobs}
        for f in cf.as_completed(futs):
            r = f.result()
            status = "ERROR " + r["error"].splitlines()[0][:120] if "error" in r else (
                f"correct={r.get('correct')} lost={not r.get('nothing_lost')} close={r.get('closeness')} "
                f"t={r.get('seconds')}s")
            print(f"[{dt.datetime.now():%H:%M:%S}] {r['run_id']}: {status}", flush=True)


# --------------------------------------------------------------------------- report

def pct(xs):
    xs = [x for x in xs if x is not None]
    return round(100 * sum(1 for x in xs if x) / len(xs), 1) if xs else None


def mean(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.mean(xs), 2) if xs else None


def median(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 1) if xs else None


def summarize(rs):
    return {
        "runs": len(rs),
        "correct_pct": pct([r.get("correct") for r in rs]),
        "nothing_lost_pct": pct([r.get("nothing_lost") for r in rs]),
        "checklist_item_pct": round(100 * sum(r.get("checklist_kept") or 0 for r in rs)
                                    / max(1, sum(r.get("checklist_total") or 0 for r in rs)), 1),
        "completed_pct": pct([r.get("completed") for r in rs]),
        "closeness_mean": mean([r.get("closeness") for r in rs]),
        "median_seconds": median([r.get("seconds") for r in rs]),
        "mean_seconds": mean([r.get("seconds") for r in rs]),
        "mean_input_tokens": mean([r.get("input_tokens") for r in rs]),
        "mean_output_tokens": mean([r.get("output_tokens") for r in rs]),
        "timeouts": sum(1 for r in rs if r.get("timed_out")),
        "shy_used_pct": pct([r.get("shy_used") for r in rs]),
        "total_cost_usd": round(sum(r.get("cost_usd") or 0 for r in rs), 2) or None,
    }


def keep_rule(rs):
    hard = [r for r in rs if r["tier"] in ("complex", "horrendous")]
    none = summarize([r for r in hard if r["arm"] == "none"])
    shy = summarize([r for r in hard if r["arm"] == "shy"])
    if not none["runs"] or not shy["runs"]:
        return {"verdict": "insufficient data"}
    d_correct = shy["correct_pct"] - none["correct_pct"]
    d_lost = shy["nothing_lost_pct"] - none["nothing_lost_pct"]
    speedup = 1 - shy["median_seconds"] / none["median_seconds"]
    accuracy_gain = d_correct >= 15 and d_lost >= 15 and shy["median_seconds"] <= none["median_seconds"]
    faster_equal = speedup >= 0.30 and d_correct >= -5 and d_lost >= -5
    return {
        "scope": "complex + horrendous tiers, both models pooled",
        "none": none, "shy": shy,
        "delta_correct_pts": round(d_correct, 1),
        "delta_nothing_lost_pts": round(d_lost, 1),
        "median_time_change_pct": round(-100 * speedup, 1),
        "rule_a_accuracy_gain_without_slowdown": accuracy_gain,
        "rule_b_30pct_faster_at_equal_accuracy": faster_equal,
        "verdict": "keep" if (accuracy_gain or faster_equal) else "archive",
        "equal_accuracy_means": "neither correctness nor nothing-lost drops by more than 5 points",
    }


def cmd_report(args):
    out_dir = Path(args.out).expanduser().resolve()
    rs = [json.loads(p.read_text()) for p in sorted((out_dir / "runs").glob("*.json"))]
    errors = len(list((out_dir / "errors").glob("*.json"))) if (out_dir / "errors").exists() else 0
    cases = {c["id"]: c for c in load_cases()}
    groups = {}
    for r in rs:
        for key in [(r["arm"], r["model"], r["tier"]), (r["arm"], r["model"], "all"), (r["arm"], "both", r["tier"]),
                    (r["arm"], "both", "all"), (r["arm"], "both", "complex+horrendous" if r["tier"] in ("complex", "horrendous") else None)]:
            if key[2] is None:
                continue
            groups.setdefault(key, []).append(r)
    table = {f"{a}|{m}|{t}": summarize(v) for (a, m, t), v in sorted(groups.items())}
    per_case = {}
    for r in rs:
        per_case.setdefault(f"{r['case']}|{r['arm']}|{r['model']}", []).append(r)
    results = {
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "models": {k: v["label"] for k, v in MODELS.items()},
        "judge": f"{JUDGE['model']} ({JUDGE['effort']}), blind to arm and model",
        "runs": len(rs), "failed_runs": errors,
        "cases": [{"id": c["id"], "tier": c["tier"], "source": c["source"],
                   "pattern": c.get("pattern") if c["source"] == "synthetic" else "replayed real merge"}
                  for c in cases.values()],
        "groups": table,
        "per_case": {k: {"runs": len(v), "correct": sum(1 for r in v if r.get("correct")),
                         "nothing_lost": sum(1 for r in v if r.get("nothing_lost")),
                         "closeness_mean": mean([r.get("closeness") for r in v]),
                         "median_seconds": median([r.get("seconds") for r in v])}
                     for k, v in sorted(per_case.items())},
        "keep_rule": keep_rule(rs),
        "keep_rule_per_model": {m: keep_rule([r for r in rs if r["model"] == m]) for m in MODELS},
    }
    dest = Path(args.results).resolve() if args.results else out_dir / "results.json"
    dest.write_text(json.dumps(results, indent=2) + "\n")
    print(markdown_table(table))
    print(json.dumps(results["keep_rule"], indent=2))
    print(f"wrote {dest}")


def markdown_table(table):
    rows = ["| Arm | Model | Tier | Runs | Correct % | Nothing lost % | Checklist items % | Closeness (0-10) | Median time (s) | Mean output tokens |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    order = {t: i for i, t in enumerate(TIERS + ["complex+horrendous", "all"])}
    for key in sorted(table, key=lambda k: (k.split("|")[1], order.get(k.split("|")[2], 99), k.split("|")[0])):
        a, m, t = key.split("|")
        s = table[key]
        rows.append(f"| {a} | {m} | {t} | {s['runs']} | {s['correct_pct']} | {s['nothing_lost_pct']} | "
                    f"{s['checklist_item_pct']} | {s['closeness_mean']} | {s['median_seconds']} | {s['mean_output_tokens']} |")
    return "\n".join(rows)


# --------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("selftest")
    st.add_argument("cases", nargs="*")
    sub.add_parser("seed-real")
    rn = sub.add_parser("run")
    rn.add_argument("--out", required=True, help="folder for run results and logs (outside this repo)")
    rn.add_argument("--models", nargs="+", default=list(MODELS), choices=list(MODELS))
    rn.add_argument("--arms", nargs="+", default=["none", "shy"], choices=["none", "shy"])
    rn.add_argument("--repeats", type=int, default=2)
    rn.add_argument("--jobs", type=int, default=4)
    rn.add_argument("--timeout", type=int, default=1800, help="seconds per agent run")
    rn.add_argument("--cases", nargs="*")
    rn.add_argument("--tiers", nargs="*", choices=TIERS)
    rn.add_argument("--no-real", action="store_true", help="skip the private real-history cases")
    jd = sub.add_parser("judge", help="re-judge finished runs from their saved result bundles")
    jd.add_argument("--out", required=True)
    jd.add_argument("--cases", nargs="*")
    jd.add_argument("--jobs", type=int, default=4)
    jd.add_argument("--force", action="store_true", help="re-judge runs already judged by the current judge")
    rp = sub.add_parser("report")
    rp.add_argument("--out", required=True)
    rp.add_argument("--results", help="where to write the aggregate results JSON")
    args = ap.parse_args()
    if args.cmd == "selftest":
        sys.exit(selftest(set(args.cases)))
    if args.cmd == "seed-real":
        seed_real()
    if args.cmd == "run":
        cmd_run(args)
    if args.cmd == "judge":
        cmd_judge(args)
    if args.cmd == "report":
        cmd_report(args)


if __name__ == "__main__":
    main()
