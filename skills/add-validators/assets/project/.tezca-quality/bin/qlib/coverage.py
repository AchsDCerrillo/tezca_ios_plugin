"""Differential line coverage from xccov exports (IOS-TEST-001).

`xcrun xccov view --archive --json --file <abs path> <bundle.xcresult>` prints, per file, a list of
{"line", "isExecutable", "executionCount"} entries. Only lines that changed against the merge-base
and that the compiler marked executable count, so the gate measures new code, not the whole app.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .common import FAIL, NOT_APPLICABLE, PASS, UNAVAILABLE, Context, Finding, StepResult, join_prefix, run, which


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


def archived_files(ctx: Context, bundle: Path) -> Tuple[Optional[set], str]:
    """Repo-relative paths that the coverage archive instrumented, or (None, error)."""
    cp = run(["xcrun", "xccov", "view", "--archive", "--file-list", str(bundle)], ctx.root, timeout=300)
    if cp.returncode != 0:
        return None, "xccov --file-list failed: " + (cp.stderr or "")[-300:]
    root_s = str(ctx.root.resolve())
    out = set()
    for line in cp.stdout.splitlines():
        line = line.strip()
        if line.startswith(root_s + "/"):
            out.add(line[len(root_s) + 1:])
    return out, ""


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


def report_targets(ctx: Context, bundle: Path) -> set:
    """Target names in the coverage report, without extensions ("Core.framework" -> "Core")."""
    cp = run(["xcrun", "xccov", "view", "--report", "--json", str(bundle)], ctx.root, timeout=300)
    if cp.returncode != 0:
        return set()
    try:
        data = json.loads(cp.stdout)
    except json.JSONDecodeError:
        return set()
    return {str(t.get("name", "")).split(".")[0] for t in data.get("targets", []) if t.get("name")}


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
    src_root = join_prefix(ctx.layout("sourcesRoot", "Packages/Sources"))
    app_roots = [join_prefix(a) for a in ctx.layout("appSources", []) or []]
    tests_root = join_prefix(ctx.layout("testsRoot", "Packages/Tests"))

    def eligible(p: str) -> bool:
        if not p.endswith(".swift"):
            return False
        if (tests_root and p.startswith(tests_root)) or "/Tests/" in p or p.endswith("Tests.swift") or "/Preview" in p:
            return False
        return p.startswith(src_root) or any(p.startswith(a) for a in app_roots)

    targets = [p for p in changed if eligible(p)]
    if not targets:
        res.status = NOT_APPLICABLE
        res.note = "no changed app or package sources"
        return res
    archived, err = archived_files(ctx, bundle)
    if err:
        res.status = UNAVAILABLE
        res.note = err
        return res
    def module_of(p: str) -> str:
        if src_root and p.startswith(src_root) or not src_root:
            return "pkg:" + p[len(src_root):].split("/", 1)[0]
        return "app:" + next((a for a in app_roots if p.startswith(a)), "")

    instrumented = {module_of(f) for f in archived if eligible(f)}
    instrumented |= {"pkg:" + t for t in report_targets(ctx, bundle)}
    missing = [p for p in targets if p not in archived]
    not_instrumented = [p for p in missing if module_of(p) not in instrumented]
    # A file missing from an instrumented module has no executable code (a protocol, a type with only
    # stored properties): nothing to cover, so it doesn't count at all.
    targets = [p for p in targets if p in archived]
    if not_instrumented:
        # A module with no coverage data at all is a setup problem (target outside the test scheme,
        # coverage off), not "no executable lines": it can't be measured, so it fails as UNAVAILABLE.
        res.status = UNAVAILABLE
        res.note = "%d changed source file(s) in modules without coverage data (target not instrumented or not loaded by any test)" % len(not_instrumented)
        for p in not_instrumented:
            res.findings.append(Finding("IOS-TEST-001", "not instrumented: module %s has no coverage data" % module_of(p).split(":", 1)[1],
                                        p, 0, "not instrumented " + p))
        return res
    if not targets:
        res.status = NOT_APPLICABLE
        res.note = "changed sources have no executable code"
        return res
    data, err = export_file_coverage(ctx, bundle, targets)
    if err:
        res.status = UNAVAILABLE
        res.note = err
        return res
    measured = set(targets)
    pct, cov, exe, uncovered = diff_coverage(changed, data, lambda p: p in measured)
    if informative_global:
        res.metrics["global"] = global_report(ctx, bundle)
    if pct is None:
        res.status = NOT_APPLICABLE
        res.note = "changed sources are instrumented but no changed line is executable"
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
