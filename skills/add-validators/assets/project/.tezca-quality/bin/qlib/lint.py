"""SwiftFormat --lint (IOS-FMT-001) and SwiftLint --strict (IOS-LINT-001, IOS-UI-xxx)."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import List

from .common import (FAIL, NOT_APPLICABLE, PASS, UNAVAILABLE, Context, Finding, StepResult, run,
                     tool_version, which)

UI_RULE_IDS = {
    "ios_ui_001_color_literal": "IOS-UI-001",
    "ios_ui_001_fixed_font": "IOS-UI-001",
    "ios_ui_002_localized_description": "IOS-UI-002",
}


def _version_ok(ctx: Context, tool: str, found: str) -> bool:
    tc = ctx.config.get("toolchain", {})
    pinned = tc.get(tool, "")
    if not pinned or not tc.get("enforceVersions", True):
        return True
    return pinned in found


def _rel(ctx: Context, p: str) -> str:
    try:
        return str(Path(p).resolve().relative_to(ctx.root.resolve()))
    except ValueError:
        return p


def parse_swiftlint(text: str, ctx: Context) -> List[Finding]:
    out = []
    try:
        items = json.loads(text or "[]")
    except json.JSONDecodeError:
        return [Finding("IOS-LINT-001", "could not parse SwiftLint output", "", 0, text[-300:])]
    for v in items:
        rule = v.get("rule_id", "")
        rid = UI_RULE_IDS.get(rule, "IOS-LINT-001")
        out.append(Finding(rid, "%s: %s" % (rule, v.get("reason", "")), _rel(ctx, v.get("file", "")),
                           int(v.get("line") or 0), rule,
                           severity="error"))  # --strict turns warnings into errors
    return out


def parse_swiftformat(text: str, ctx: Context) -> List[Finding]:
    out = []
    try:
        items = json.loads(text or "[]")
    except json.JSONDecodeError:
        return []
    for v in items:
        out.append(Finding("IOS-FMT-001", "%s: %s" % (v.get("rule_id", "format"), v.get("reason", "")),
                           _rel(ctx, v.get("file", "")), int(v.get("line") or 0), v.get("rule_id", "")))
    return out


def run_format(ctx: Context, files: List[str], fix: bool = False) -> StepResult:
    res = StepResult("format", tool="swiftformat", scope="%d files" % len(files) if files else "repository")
    started = time.time()
    if not which("swiftformat"):
        res.status = UNAVAILABLE
        res.note = "swiftformat not installed (pinned %s)" % ctx.config.get("toolchain", {}).get("swiftformat")
        return res
    res.tool_version = tool_version(["swiftformat", "--version"], ctx.root)
    if not _version_ok(ctx, "swiftformat", res.tool_version):
        res.status = UNAVAILABLE
        res.note = "swiftformat %s found, %s pinned" % (res.tool_version, ctx.config["toolchain"]["swiftformat"])
        return res
    targets = files or ["."]
    if not targets:
        res.status = NOT_APPLICABLE
        return res
    ctx.reports.mkdir(parents=True, exist_ok=True)
    report = ctx.reports / "swiftformat.json"
    cmd = ["swiftformat"] + targets + ["--config", ".swiftformat"]
    if not fix:
        cmd += ["--lint", "--reporter", "json", "--report", str(report)]
    cp = run(cmd, ctx.root, timeout=600)
    if fix:
        res.status = PASS if cp.returncode == 0 else FAIL
        res.note = "formatted in place; review the diff"
    else:
        res.findings = parse_swiftformat(report.read_text() if report.exists() else "", ctx)
        if cp.returncode != 0 and not res.findings:
            res.findings.append(Finding("IOS-FMT-001", (cp.stderr or cp.stdout).strip()[-400:] or "swiftformat failed"))
        res.status = FAIL if res.findings else PASS
        res.artifacts = [str(report.relative_to(ctx.root))] if report.exists() else []
    res.duration = time.time() - started
    return res


def run_lint(ctx: Context, files: List[str]) -> StepResult:
    res = StepResult("lint", tool="swiftlint", scope="%d files" % len(files) if files else "repository")
    started = time.time()
    if not which("swiftlint"):
        res.status = UNAVAILABLE
        res.note = "swiftlint not installed (pinned %s)" % ctx.config.get("toolchain", {}).get("swiftlint")
        return res
    res.tool_version = tool_version(["swiftlint", "version"], ctx.root)
    if not _version_ok(ctx, "swiftlint", res.tool_version):
        res.status = UNAVAILABLE
        res.note = "swiftlint %s found, %s pinned" % (res.tool_version, ctx.config["toolchain"]["swiftlint"])
        return res
    cmd = ["swiftlint", "lint", "--strict", "--quiet", "--reporter", "json", "--config", ".swiftlint.yml"]
    if files:
        cmd += ["--force-exclude"] + files
    cp = run(cmd, ctx.root, timeout=900)
    ctx.reports.mkdir(parents=True, exist_ok=True)
    (ctx.reports / "swiftlint.json").write_text(cp.stdout or "[]")
    res.findings = parse_swiftlint(cp.stdout, ctx)
    if cp.returncode not in (0, 2) and not res.findings:
        res.findings.append(Finding("IOS-LINT-001", "swiftlint failed: " + (cp.stderr or "")[-400:]))
    res.status = FAIL if res.findings else PASS
    res.artifacts = ["quality-reports/swiftlint.json"]
    res.duration = time.time() - started
    return res


# Inline disable comments are how a linter gets silenced; new ones are reported for review.
_DISABLE = re.compile(r"swiftlint:disable|swiftformat:disable")


def new_disable_comments(ctx: Context, changed_lines: dict) -> List[Finding]:
    out = []
    for path, lines in changed_lines.items():
        if not path.endswith(".swift"):
            continue
        try:
            text = (ctx.root / path).read_text(errors="replace").splitlines()
        except OSError:
            continue
        for n in lines:
            if 0 < n <= len(text) and _DISABLE.search(text[n - 1]):
                out.append(Finding("IOS-POLICY-001", "new inline lint/format suppression needs human approval",
                                   path, n, text[n - 1].strip()))
    return out
