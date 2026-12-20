"""IOS-TEST-003: mutation score with Muter.

Score = killed / (killed + survived + noCoverage). Timeouts, build errors and incomplete runs are
counted separately and never reported as success. With nothing mutated the result is N/A, not 100%.

Muter's compatibility with Swift 6, the pinned Xcode and an iOS-only SwiftPM package must be proven
on the Mac (see references/compatibility.md in the add-validators skill). Until the thresholds are
approved (gates.mutation.enforce=true) the step is REPORT_ONLY: it measures and never blocks.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Dict, List, Optional

from .common import (FAIL, NOT_APPLICABLE, PASS, REPORT_ONLY, UNAVAILABLE, Context, Finding, StepResult,
                     join_prefix, run, tool_version, which)

KILLED = {"failed", "runtimeError", "killed"}
SURVIVED = {"passed", "survived"}
NO_COVERAGE = {"noCoverage", "no_coverage"}
TIMEOUT = {"timeout"}
BUILD_ERROR = {"buildError"}


def count_outcomes(report) -> Dict[str, int]:
    counts = {"killed": 0, "survived": 0, "noCoverage": 0, "timeout": 0, "buildError": 0, "other": 0}
    survivors: List[dict] = []

    def walk(node, path_hint=""):
        if isinstance(node, dict):
            hint = node.get("path") or node.get("fileName") or path_hint
            outcome = node.get("testSuiteOutcome")
            if isinstance(outcome, str):
                if outcome in KILLED:
                    counts["killed"] += 1
                elif outcome in SURVIVED:
                    counts["survived"] += 1
                    point = node.get("mutationPoint") or {}
                    survivors.append({"path": point.get("filePath") or hint, "line": (point.get("position") or {}).get("line", 0),
                                      "operator": point.get("mutationOperatorId", "")})
                elif outcome in NO_COVERAGE:
                    counts["noCoverage"] += 1
                elif outcome in TIMEOUT:
                    counts["timeout"] += 1
                elif outcome in BUILD_ERROR:
                    counts["buildError"] += 1
                else:
                    counts["other"] += 1
            for v in node.values():
                walk(v, hint)
        elif isinstance(node, list):
            for v in node:
                walk(v, path_hint)

    walk(report)
    counts["survivors"] = survivors  # type: ignore[assignment]
    return counts


def score(counts: Dict[str, int]) -> Optional[float]:
    denom = counts["killed"] + counts["survived"] + counts["noCoverage"]
    if denom == 0:
        return None
    return 100.0 * counts["killed"] / denom


def _eligible(ctx: Context, path: str) -> bool:
    src = join_prefix(ctx.layout("sourcesRoot", "Packages/Sources"))
    if not path.startswith(src) or not path.endswith(".swift"):
        return False
    parts = path[len(src):].split("/")
    # Views, previews, DI wiring and generated resources aren't eligible logic.
    if any(p in ("Presentation", "DI", "Resources", "Navigation") for p in parts) and not path.endswith("ViewModel.swift"):
        return False
    return not path.endswith(("Screen.swift", "View.swift"))


def run_mutation(ctx: Context, files: List[str], full: bool) -> StepResult:
    m = ctx.gate("mutation", {}) or {}
    enforce = bool(m.get("enforce"))
    threshold = float(m.get("minScore", 60))
    res = StepResult("mutation", tool="muter", scope="full eligible code" if full else "changed eligible files")
    res.metrics["threshold"] = threshold
    started = time.time()
    targets = [f for f in files if _eligible(ctx, f)] if not full else []
    if not full and not targets:
        res.status = NOT_APPLICABLE
        res.note = "no eligible changed logic files to mutate"
        return res
    if not which("muter"):
        res.status = UNAVAILABLE if enforce else REPORT_ONLY
        res.note = "muter not installed (pinned %s); mutation testing wasn't measured" % ctx.config.get("toolchain", {}).get("muter")
        return res
    res.tool_version = tool_version(["muter", "--version"], ctx.root)
    out = ctx.reports / "mutation"
    out.mkdir(parents=True, exist_ok=True)
    report = out / "muter.json"
    if report.exists():
        report.unlink()  # a stale report from an earlier run must never be read as this run's result
    pkg_prefix = join_prefix(ctx.layout("packagesPath", "Packages"))
    # Muter runs inside the package, so the files it mutates are given relative to it.
    targets = [t[len(pkg_prefix):] if pkg_prefix and t.startswith(pkg_prefix) else t for t in targets]
    template = m.get("command") or ["muter", "run", "--format", "json", "--output", "{report}"]
    cmd = []
    for part in template:
        if part == "{files}":
            if targets:
                cmd += ["--files-to-mutate", ",".join(targets)]
            continue
        cmd.append(part.replace("{report}", str(report)))
    if targets and "{files}" not in template:
        cmd += ["--files-to-mutate", ",".join(targets)]
    cp = run(cmd, ctx.root / ctx.layout("packagesPath", "Packages"), timeout=int(m.get("timeoutMinutes", 60)) * 60)
    (out / "muter.log").write_text((cp.stdout or "")[-100000:] + "\n" + (cp.stderr or "")[-20000:])
    if cp.returncode == 124 or not report.exists():
        res.status = UNAVAILABLE if enforce else REPORT_ONLY
        res.note = "muter didn't produce a report (exit %d%s); see quality-reports/mutation/muter.log" % (
            cp.returncode, ", timeout" if cp.returncode == 124 else "")
        res.duration = time.time() - started
        return res
    counts = count_outcomes(json.loads(report.read_text()))
    survivors = counts.pop("survivors")  # type: ignore[arg-type]
    s = score(counts)
    res.metrics.update(counts)
    res.artifacts = [str(report.relative_to(ctx.root))]
    if s is None:
        res.status = NOT_APPLICABLE
        res.note = "nothing was mutated (build errors: %d, timeouts: %d)" % (counts["buildError"], counts["timeout"])
        return res
    res.metrics["score"] = round(s, 2)
    for sv in survivors[:50]:
        res.findings.append(Finding("IOS-TEST-003", "surviving mutant %s" % sv.get("operator", ""), sv.get("path", ""),
                                    int(sv.get("line") or 0), sv.get("operator", ""), severity="error" if enforce else "info"))
    below = s + 1e-9 < threshold
    if not enforce:
        res.status = REPORT_ONLY
    else:
        res.status = FAIL if below else PASS
    res.note = "mutation score %.1f%% (target %.0f%%%s); timeouts %d, build errors %d reported separately" % (
        s, threshold, "" if enforce else ", report-only until approved", counts["timeout"], counts["buildError"])
    res.duration = time.time() - started
    return res
