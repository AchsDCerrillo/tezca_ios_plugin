#!/usr/bin/env python3
"""Agent hooks for Claude Code and Codex: SessionStart context and a Stop quality gate.

  agent_hook.py session-start --agent claude|codex   (stdin: hook JSON)
  agent_hook.py stop          --agent claude|codex   (stdin: hook JSON)

Stop runs `./quality check --hook` only when relevant files changed since the session started or
since the last passing check, so answering a question never triggers a build. A failing check
blocks the stop with the findings as the reason, at most `hooks.maxAutoFixRounds` times per
session; after that the agent may stop and the failure stays visible (the hook never claims success).
One run at a time per worktree (lock in the worktree's git dir). Local hooks are a convenience:
CI is the gate that counts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

LOCK_STALE_SECONDS = 3600


def sh(args, cwd, timeout=60):
    try:
        cp = subprocess.run(args, cwd=str(cwd), text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
        return cp.returncode, cp.stdout, cp.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"
    except FileNotFoundError:
        return 127, "", "not found"


def find_root(cwd: Path):
    for d in [cwd] + list(cwd.parents):
        if (d / ".tezca-quality" / "config.json").is_file():
            return d
    return None


def state_dir(root: Path) -> Path:
    code, out, _ = sh(["git", "rev-parse", "--git-dir"], root)
    gd = Path(out.strip()) if code == 0 and out.strip() else root / ".git"
    if not gd.is_absolute():
        gd = root / gd
    d = gd / "tezca-quality" / "hooks"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _match(path: str, globs) -> bool:
    import fnmatch
    for g in globs:
        if fnmatch.fnmatch(path, g) or (g.startswith("**/") and fnmatch.fnmatch(path, g[3:])):
            return True
    return False


def fingerprint(root: Path, globs) -> str:
    """Hash of HEAD plus the content of every relevant file that differs from HEAD (incl. untracked)."""
    h = hashlib.sha256()
    _, head, _ = sh(["git", "rev-parse", "HEAD"], root)
    h.update(head.strip().encode())
    _, out, _ = sh(["git", "status", "--porcelain=v1", "-z", "--untracked-files=all"], root)
    entries = [e for e in out.split("\0") if e]
    paths = sorted({e[3:] for e in entries if len(e) > 3})
    for p in paths:
        if not _match(p, globs):
            continue
        h.update(p.encode())
        try:
            h.update((root / p).read_bytes())
        except (FileNotFoundError, IsADirectoryError, PermissionError):
            h.update(b"<deleted>")
    return h.hexdigest()


def load_state(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def emit(obj) -> None:
    sys.stdout.write(json.dumps(obj))
    sys.stdout.flush()


def session_start(root: Path, payload: dict, agent: str, cfg: dict) -> int:
    sd = state_dir(root)
    sid = payload.get("session_id", "default")
    st = load_state(sd / "state.json")
    st.setdefault("sessions", {})[sid] = {"start": fingerprint(root, cfg.get("hooks", {}).get("relevantGlobs", [])),
                                          "rounds": 0, "at": time.time()}
    (sd / "state.json").write_text(json.dumps(st))
    context = (
        "This repository enforces Tezca iOS quality gates. `./quality check` runs format, lint, architecture "
        "(IOS-ARCH rules in .tezca-quality/rules.json), unit tests and differential coverage; `./quality quick` "
        "runs the fast subset. A Stop hook runs `./quality check` when Swift sources, tests or quality config changed. "
        "Files under .tezca-quality/, .swiftlint.yml, .swiftformat, .github/workflows and __Snapshots__ are protected "
        "quality policy; changing them requires human approval (IOS-POLICY-001). The validate-quality and validate-tests "
        "skills describe how to read quality-reports/summary.json and fix findings.")
    emit({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}})
    return 0


def acquire(lock: Path) -> bool:
    try:
        lock.mkdir()
        (lock / "pid").write_text(str(os.getpid()))
        return True
    except FileExistsError:
        try:
            if time.time() - lock.stat().st_mtime > LOCK_STALE_SECONDS:
                for f in lock.iterdir():
                    f.unlink()
                lock.rmdir()
                return acquire(lock)
        except OSError:
            pass
        return False


def release(lock: Path) -> None:
    try:
        for f in lock.iterdir():
            f.unlink()
        lock.rmdir()
    except OSError:
        pass


def summarize(root: Path, limit: int = 40) -> str:
    try:
        s = json.loads((root / "quality-reports" / "summary.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return "quality check failed; run ./quality check to see why."
    lines = []
    for step in s.get("steps", []):
        if step.get("status") not in ("FAIL", "UNAVAILABLE"):
            continue
        lines.append("[%s] %s %s" % (step["step"], step["status"], step.get("note", "")))
        for f in step.get("findings", []):
            if f.get("baselined"):
                continue
            loc = f.get("path", "") + (":%d" % f["line"] if f.get("line") else "")
            lines.append("  %s %s %s" % (f.get("ruleId"), loc or "-", f.get("message", "")))
    if len(lines) > limit:
        lines = lines[:limit] + ["  ... more in quality-reports/summary.json"]
    return "\n".join(lines)


def only_unavailable(root: Path) -> bool:
    """True when the check failed only because tools were missing, with no FAIL step."""
    try:
        s = json.loads((root / "quality-reports" / "summary.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return False
    statuses = [step.get("status") for step in s.get("steps", [])]
    return "UNAVAILABLE" in statuses and "FAIL" not in statuses


def stop(root: Path, payload: dict, agent: str, cfg: dict) -> int:
    hooks_cfg = cfg.get("hooks", {})
    globs = hooks_cfg.get("relevantGlobs", [])
    max_rounds = int(hooks_cfg.get("maxAutoFixRounds", 2))
    sd = state_dir(root)
    sid = payload.get("session_id", "default")
    st = load_state(sd / "state.json")
    sess = st.setdefault("sessions", {}).setdefault(sid, {"start": None, "rounds": 0})
    fp = fingerprint(root, globs)
    if fp == sess.get("start") or fp == st.get("lastPass"):
        return 0  # nothing relevant changed: no check while answering questions
    if fp == sess.get("gaveUp"):
        return 0  # already reported as blocked for exactly these sources; a new edit re-arms the gate
    lock = sd / "lock"
    if not acquire(lock):
        if agent == "claude":
            emit({"systemMessage": "quality check skipped: another check is running in this worktree"})
        return 0
    try:
        timeout = int(hooks_cfg.get("stopTimeoutSeconds", 1500))
        code, _, err = sh([str(root / "quality"), "check", "--hook"], root, timeout=timeout)
    finally:
        release(lock)
    st = load_state(sd / "state.json")
    sess = st.setdefault("sessions", {}).setdefault(sid, {"start": None, "rounds": 0})
    if code == 0:
        st["lastPass"] = fingerprint(root, globs)
        sess["rounds"] = 0
        (sd / "state.json").write_text(json.dumps(st))
        return 0
    details = summarize(root) if code != 124 else "quality check timed out after %ss" % timeout
    fp_now = fingerprint(root, globs)
    if code != 124 and only_unavailable(root):
        # Missing tools (no Xcode here, SwiftLint not installed...) can't be fixed by editing code, so
        # no fix round is spent and the agent isn't blocked; it must still say the gate didn't run.
        sess["gaveUp"] = fp_now
        (sd / "state.json").write_text(json.dumps(st))
        msg = ("Quality gate could not run here (tools unavailable); nothing was verified. Tell the user which "
               "checks are UNAVAILABLE and that they still have to pass on a Mac or in CI:\n%s" % details)
        if agent == "claude":
            emit({"systemMessage": msg})
        else:
            sys.stderr.write(msg + "\n")
        return 0
    if sess.get("rounds", 0) >= max_rounds:
        # Remember the sources we gave up on instead of resetting the counter: otherwise the very next
        # Stop would run the check again and block again, forever.
        sess["rounds"] = 0
        sess["gaveUp"] = fp_now
        (sd / "state.json").write_text(json.dumps(st))
        msg = ("Quality gate still failing after %d automatic fix rounds. Stopping without claiming success; "
               "report these blockers to the user:\n%s" % (max_rounds, details))
        if agent == "claude":
            emit({"systemMessage": msg})
        else:
            sys.stderr.write(msg + "\n")
        return 0
    sess["rounds"] = sess.get("rounds", 0) + 1
    (sd / "state.json").write_text(json.dumps(st))
    reason = ("Tezca quality check failed (round %d of %d). Fix the implementation or the tests, then finish. "
              "Don't edit protected quality files, delete or skip tests, or re-record snapshots to get green.\n%s"
              % (sess["rounds"], max_rounds, details))
    emit({"decision": "block", "reason": reason})
    return 0


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("event", choices=["session-start", "stop"])
    p.add_argument("--agent", choices=["claude", "codex"], default="claude")
    a = p.parse_args()
    raw = sys.stdin.read() if not sys.stdin.isatty() else ""
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        payload = {}
    cwd = Path(payload.get("cwd") or os.getcwd()).resolve()
    root = find_root(cwd)
    if root is None or not (root / "quality").exists():
        return 0
    try:
        cfg = json.loads((root / ".tezca-quality" / "config.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return 0
    if a.event == "session-start":
        return session_start(root, payload, a.agent, cfg)
    return stop(root, payload, a.agent, cfg)


if __name__ == "__main__":
    sys.exit(main())
