#!/usr/bin/env python3
"""Tezca iOS quality gate. Invoked through ./quality at the repository root.

Commands
  quick         format, lint, architecture and policy on changed files (pre-commit, PostToolUse-sized)
  architecture  IOS-ARCH rules over the whole module graph (new findings fail)
  test          unit tests on the pinned simulator (+ own-source warnings as errors)
  coverage      tests + differential coverage of changed executable lines
  mutation      Muter on changed eligible files (--full for everything); report-only until approved
  snapshots     snapshot suites in verify mode (--record needs TEZCA_SNAPSHOT_RECORD_APPROVED=1)
  dependencies  Package.resolved pins and Dependabot configuration
  policy        protected quality files vs the trusted base
  format        SwiftFormat --lint (--fix rewrites files; explicit only)
  check         everything a change needs before review (local, hooks, pre-push); no fixes
  ci            check as CI runs it (no cache, never fixes); --only linux|apple splits the jobs
  weekly        full suite, global coverage, full mutation, all snapshots, dependencies
  baseline      measure an existing project without failing (--write-arch-baseline to record it)
  doctor        show tool versions and what's missing
Options
  --base REF    trusted base for changed-scope checks (default: merge-base with origin/main)
  --staged      quick: only staged files
  --full        mutation/architecture: whole codebase
  --json        print the summary JSON instead of the human report

Exit codes: 0 pass (N/A and report-only steps don't block), 1 a check failed or a required tool
was UNAVAILABLE, 3 usage error.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python3 -I drops the script dir

from qlib import arch, coverage, deps, lint, mutation, policy, xcode  # noqa: E402
from qlib.common import (FAIL, NOT_APPLICABLE, PASS, REPORT_ONLY, UNAVAILABLE, Context, StepResult,  # noqa: E402
                         blocking, changed_files, changed_lines, find_root, git_state_dir, matches_any,
                         resolve_base, sha256_files, tool_version, which, write_reports, git)

COMMANDS = ["quick", "architecture", "test", "coverage", "mutation", "snapshots", "dependencies", "policy",
            "format", "check", "ci", "weekly", "baseline", "doctor", "help", "version"]


def parse(argv):
    p = argparse.ArgumentParser(prog="quality", add_help=False)
    p.add_argument("command", nargs="?", default="help")
    p.add_argument("--base")
    p.add_argument("--staged", action="store_true")
    p.add_argument("--full", action="store_true")
    p.add_argument("--fix", action="store_true")
    p.add_argument("--record", action="store_true")
    p.add_argument("--only", choices=["linux", "apple"])
    p.add_argument("--json", action="store_true")
    p.add_argument("--hook", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--no-cache", action="store_true")
    p.add_argument("--write-arch-baseline", action="store_true")
    p.add_argument("-h", "--help", action="store_true")
    return p.parse_args(argv)


def swift_only(files):
    return [f for f in files if f.endswith(".swift")]


def cache_key(ctx: Context, command: str) -> str:
    tracked = git(ctx.root, "ls-files", "-co", "--exclude-standard", check=False).splitlines()
    relevant = [f for f in tracked if matches_any(f, ctx.config.get("hooks", {}).get("relevantGlobs", ["**/*.swift"]))]
    versions = "|".join(tool_version(c, ctx.root) for c in (["swiftlint", "version"], ["swiftformat", "--version"],
                                                            ["xcodebuild", "-version"]))
    return sha256_files(ctx.root, relevant) + ":" + command + ":" + (ctx.base or "") + ":" + versions


def main(argv=None) -> int:
    a = parse(argv if argv is not None else sys.argv[1:])
    if a.help or a.command in ("help", None):
        print(__doc__)
        return 0
    if a.command not in COMMANDS:
        print("quality: unknown command %r\n" % a.command + __doc__, file=sys.stderr)
        return 3
    root = find_root()
    if a.command == "version":
        print((root / ".tezca-quality" / "VERSION").read_text().strip())
        return 0

    mode = "ci" if a.command == "ci" or os.environ.get("CI") == "true" else ("hook" if a.hook else "local")
    if a.command == "weekly":
        mode = "weekly"
    base = resolve_base(root, a.base)
    # weekly and baseline measure the whole project, never just the diff against a base.
    full = a.full or a.command in ("weekly", "baseline") or base is None
    ctx = Context(root, base, "full" if full else "changed", mode)
    started = time.time()

    if a.command == "doctor":
        return doctor(ctx)

    # Local result cache: same inputs, same verdict. CI never trusts it.
    cache_file = None
    if a.command in ("quick", "check") and mode != "ci" and not a.no_cache and ctx.config.get("cache", {}).get("enabled", True):
        import hashlib
        key = hashlib.sha256(cache_key(ctx, a.command + (" staged" if a.staged else "")).encode()).hexdigest()
        cache_file = git_state_dir(root) / "cache" / (key + ".json")
        if cache_file.exists():
            cached = json.loads(cache_file.read_text())
            print("quality %s: PASS (cached result for identical sources, config and toolchain)" % a.command)
            return 0 if cached.get("status") == PASS else 1

    include_worktree = mode != "ci"
    files = changed_files(root, base, include_worktree, staged_only=a.staged)
    lines = changed_lines(root, base, include_worktree)
    swift = swift_only(files)
    results = []
    linux_steps = a.only in (None, "linux")
    apple_steps = a.only in (None, "apple")

    def quick_steps():
        if apple_steps:
            results.append(lint.run_format(ctx, swift if not full else [], fix=False) if (swift or full) else
                           StepResult("format", status=NOT_APPLICABLE, note="no changed Swift files"))
            results.append(lint.run_lint(ctx, swift if not full else []) if (swift or full) else
                           StepResult("lint", status=NOT_APPLICABLE, note="no changed Swift files"))
            results.append(arch.run_architecture(ctx))
        if linux_steps:
            pr = policy.run_policy(ctx, files)
            pr.findings.extend(lint.new_disable_comments(ctx, lines) if os.environ.get("TEZCA_POLICY_APPROVED") != "1" else [])
            if pr.findings and pr.status == PASS:
                pr.status = FAIL
            results.append(pr)

    cmd = a.command
    if cmd == "quick":
        quick_steps()
    elif cmd == "format":
        results.append(lint.run_format(ctx, swift if not full else [], fix=a.fix))
    elif cmd == "architecture":
        results.append(arch.run_architecture(ctx))
    elif cmd == "policy":
        results.append(policy.run_policy(ctx, files))
    elif cmd == "dependencies":
        results.append(deps.run_dependencies(ctx))
    elif cmd in ("test", "coverage"):
        t, bundle = xcode.run_tests(ctx)
        results.append(t)
        if cmd == "coverage":
            results.append(coverage.run_coverage(ctx, bundle, lines, informative_global=True))
    elif cmd == "mutation":
        results.append(mutation.run_mutation(ctx, files, full=a.full))
    elif cmd == "snapshots":
        if a.record and os.environ.get("TEZCA_SNAPSHOT_RECORD_APPROVED") != "1":
            print("quality: recording snapshot references needs explicit human approval "
                  "(TEZCA_SNAPSHOT_RECORD_APPROVED=1). Agents must not re-record to hide a regression.", file=sys.stderr)
            return 3
        if not (ctx.gate("snapshots", {}) or {}).get("enabled"):
            results.append(StepResult("snapshots", status=NOT_APPLICABLE, note="snapshots disabled (gates.snapshots.enabled)"))
        else:
            results.append(xcode.run_tests(ctx, snapshot=True, record=a.record)[0])
    elif cmd in ("check", "ci", "weekly", "baseline"):
        if cmd in ("weekly", "baseline"):
            ctx.scope = "full"
        quick_steps()
        if linux_steps:
            results.append(deps.run_dependencies(ctx))
        if apple_steps:
            t, bundle = xcode.run_tests(ctx)
            results.append(t)
            results.append(coverage.run_coverage(ctx, bundle, lines, informative_global=(cmd in ("weekly", "baseline"))))
            if (ctx.gate("snapshots", {}) or {}).get("enabled"):
                results.append(xcode.run_tests(ctx, snapshot=True)[0])
            m = ctx.gate("mutation", {}) or {}
            if cmd in ("ci", "weekly", "baseline") or m.get("inCheck"):
                results.append(mutation.run_mutation(ctx, files, full=(cmd in ("weekly", "baseline"))))
        if cmd == "baseline" and a.write_arch_baseline:
            arch.run_architecture(ctx, update_baseline=True)

    summary = write_reports(ctx, cmd, results, started)
    if a.json:
        print(json.dumps(summary, indent=2))
    else:
        human(summary, results)
    if cmd == "baseline":
        print("\nBaseline measured; nothing was blocked. Review quality-reports/summary.json before enabling gates.")
        return 0
    failed = any(blocking(r) for r in results)
    if cache_file and not failed:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps({"status": PASS, "commit": ctx.head}))
    return 1 if failed else 0


def human(summary: dict, results) -> None:
    print("quality %s — %s (commit %s, base %s, scope %s)" % (summary["command"], summary["status"], summary["commit"][:10],
                                                           (summary["baseCommit"] or "-")[:10], summary["scope"]))
    for r in results:
        print("  %-13s %-15s %s" % (r.step, r.status, r.note))
        new = [f for f in r.findings if not f.baselined]
        for f in new[:40]:
            print("    " + f.one_line())
        if len(new) > 40:
            print("    ... %d more in quality-reports/summary.json" % (len(new) - 40))
    print("Reports: quality-reports/summary.json, quality-reports/quality-junit.xml")


def doctor(ctx: Context) -> int:
    tc = ctx.config.get("toolchain", {})
    rows = [
        ("python3", sys.version.split()[0], ""),
        ("git", tool_version(["git", "--version"], ctx.root), ""),
        ("xcodebuild", tool_version(["xcodebuild", "-version"], ctx.root), tc.get("xcode", "")),
        ("swift", tool_version(["swift", "--version"], ctx.root), ""),
        ("swiftlint", tool_version(["swiftlint", "version"], ctx.root), tc.get("swiftlint", "")),
        ("swiftformat", tool_version(["swiftformat", "--version"], ctx.root), tc.get("swiftformat", "")),
        ("muter", tool_version(["muter", "--version"], ctx.root), tc.get("muter", "")),
    ]
    bad = 0
    for name, found, pinned in rows:
        state = "missing" if not found else ("ok" if not pinned or pinned in found else "version mismatch")
        if name in ("xcodebuild",) and not tc.get("xcode"):
            state += " (pin toolchain.xcode)"
        if state.startswith(("missing", "version")) and name not in ("muter",):
            bad += 1
        print("%-12s %-40s pinned %-10s %s" % (name, found or "-", pinned or "-", state))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
