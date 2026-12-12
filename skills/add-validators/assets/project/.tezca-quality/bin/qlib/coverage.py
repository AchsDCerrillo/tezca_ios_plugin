"""Differential line coverage from xccov exports (IOS-TEST-001).

`xcrun xccov view --archive --json --file <abs path> <bundle.xcresult>` prints, per file, a list of
{"line", "isExecutable", "executionCount"} entries. Only lines that changed against the merge-base
and that the compiler marked executable count, so the gate measures new code, not the whole app.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .common import FAIL, NOT_APPLICABLE, PASS, UNAVAILABLE, Context, Finding, StepResult, run, which


def normalize_xccov(data, root: Path) -> Dict[str, Dict[int, int]]:
    """Map repo-relative path -> {line: executionCount} for executable lines."""
    out: Dict[str, Dict[int, int]] = {}
    if not isinstance(data, dict):
        return out
    root_s = str(root.resolve())
    for path, lines in data.items():
        rel = path
        if path.startswith(root_s + "/"):
            rel = path[len(root_s) + 1:]
        per: Dict[int, int] = {}
        for entry in lines or []:
            if not isinstance(entry, dict) or not entry.get("isExecutable"):
                continue
            per[int(entry.get("line", 0))] = int(entry.get("executionCount") or 0)
        out[rel] = per
    return out


def diff_coverage(changed: Dict[str, List[int]], coverage: Dict[str, Dict[int, int]],
                  eligible) -> Tuple[Optional[float], int, int, Dict[str, List[int]]]:
    """(percent or None when nothing executable changed, covered, executable, uncovered lines per file)."""
    covered = executable = 0
    uncovered: Dict[str, List[int]] = {}
    for path, lines in changed.items():
        if not eligible(path):
            continue
        per = coverage.get(path)
        if per is None:
            # An eligible changed file the test run never loaded counts as fully uncovered for its
            # changed lines; we can't tell which are executable, so we count every changed line.
            if lines:
                executable += len(lines)
                uncovered[path] = sorted(lines)
            continue
        for ln in lines:
            if ln in per:
                executable += 1
                if per[ln] > 0:
                    covered += 1
                else:
                    uncovered.setdefault(path, []).append(ln)
    if executable == 0:
        return None, 0, 0, {}
    return 100.0 * covered / executable, covered, executable, uncovered


def collapse(lines: List[int]) -> str:
    if not lines:
        return ""
    lines = sorted(lines)
    ranges, start, prev = [], lines[0], lines[0]
    for n in lines[1:]:
        if n == prev + 1:
            prev = n
            continue
        ranges.append((start, prev))
        start = prev = n
    ranges.append((start, prev))
    return ",".join(str(a) if a == b else "%d-%d" % (a, b) for a, b in ranges)


def export_file_coverage(ctx: Context, bundle: Path, rel_paths: List[str]) -> Tuple[Dict[str, Dict[int, int]], str]:
    if not which("xcrun"):
        return {}, "xcrun not found"
    merged: Dict[str, Dict[int, int]] = {}
    for rel in rel_paths:
        cp = run(["xcrun", "xccov", "view", "--archive", "--json", "--file", str((ctx.root / rel).resolve()), str(bundle)],
                 ctx.root, timeout=300)
        if cp.returncode != 0:
            continue  # file not in the coverage archive: treated as uncovered by diff_coverage
        try:
            merged.update(normalize_xccov(json.loads(cp.stdout), ctx.root))
        except json.JSONDecodeError:
            continue
    return merged, ""


def global_report(ctx: Context, bundle: Path) -> dict:
    cp = run(["xcrun", "xccov", "view", "--report", "--json", str(bundle)], ctx.root, timeout=300)
    if cp.returncode != 0:
        return {}
    try:
        data = json.loads(cp.stdout)
    except json.JSONDecodeError:
        return {}
    targets = {t.get("name"): round(100.0 * float(t.get("lineCoverage", 0)), 2) for t in data.get("targets", [])}
    return {"lineCoverage": round(100.0 * float(data.get("lineCoverage", 0)), 2), "targets": targets}


def run_coverage(ctx: Context, bundle: Optional[Path], changed: Dict[str, List[int]], informative_global: bool) -> StepResult:
    res = StepResult("coverage", tool="xccov", scope="changed executable lines vs %s" % (ctx.base or "working tree"))
    threshold = float(ctx.gate("diffCoverageMin", 70))
    res.metrics["threshold"] = threshold
    if bundle is None or not bundle.exists():
        res.status = UNAVAILABLE
        res.note = "no test result bundle; the test step didn't produce coverage"
        return res
    src_root = ctx.layout("sourcesRoot", "Packages/Sources") + "/"
    app_roots = [a + "/" for a in ctx.layout("appSources", []) or []]

    def eligible(p: str) -> bool:
        if not p.endswith(".swift"):
            return False
        if "/Tests/" in p or p.endswith("Tests.swift") or "/Preview" in p:
            return False
        return p.startswith(src_root) or any(p.startswith(a) for a in app_roots)

    targets = [p for p in changed if eligible(p)]
    data, err = export_file_coverage(ctx, bundle, targets)
    if err:
        res.status = UNAVAILABLE
        res.note = err
        return res
    pct, cov, exe, uncovered = diff_coverage(changed, data, eligible)
    if informative_global:
        res.metrics["global"] = global_report(ctx, bundle)
    if pct is None:
        res.status = NOT_APPLICABLE
        res.note = "no executable changed lines in app or package sources"
        return res
    res.metrics.update({"diffCoverage": round(pct, 2), "coveredLines": cov, "executableLines": exe})
    out = ctx.reports / "coverage"
    out.mkdir(parents=True, exist_ok=True)
    (out / "diff-coverage.json").write_text(json.dumps({"percent": pct, "covered": cov, "executable": exe,
                                                        "threshold": threshold, "uncovered": uncovered}, indent=2))
    res.artifacts.append(str((out / "diff-coverage.json").relative_to(ctx.root)))
    if pct + 1e-9 < threshold:
        res.status = FAIL
        for path, lines in sorted(uncovered.items()):
            res.findings.append(Finding("IOS-TEST-001", "uncovered changed lines %s" % collapse(lines), path, lines[0],
                                        "uncovered %s" % collapse(lines)))
        res.note = "differential coverage %.1f%% < %.0f%%" % (pct, threshold)
    else:
        res.status = PASS
        res.note = "differential coverage %.1f%% (gate %.0f%%)" % (pct, threshold)
    return res
