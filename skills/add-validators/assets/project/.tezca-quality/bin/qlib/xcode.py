"""xcodebuild test runs, xcresult parsing (JUnit, build warnings) for IOS-TEST-002 / IOS-BUILD-001.

Everything here needs a Mac with the pinned Xcode. On any other machine the steps report
UNAVAILABLE, which fails a required check instead of passing silently.
"""
from __future__ import annotations

import json
import re
import shutil
import time
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Optional, Tuple

from .common import FAIL, NOT_APPLICABLE, PASS, UNAVAILABLE, Context, Finding, StepResult, redact, run, which


def _version_key(runtime: str) -> Tuple[int, ...]:
    nums = re.findall(r"\d+", runtime.split("iOS")[-1])
    return tuple(int(n) for n in nums) or (0,)


def pick_destination(simctl_json: dict, name: str, os_version: str) -> Optional[str]:
    candidates = []
    for runtime, devices in (simctl_json.get("devices") or {}).items():
        if "iOS" not in runtime:
            continue
        if os_version and os_version != "latest" and _version_key(runtime)[: len(_version_key(os_version))] != _version_key(os_version):
            continue
        for d in devices:
            if d.get("isAvailable", True) and d.get("name") == name:
                candidates.append((_version_key(runtime), d["udid"]))
    if not candidates:
        return None
    candidates.sort()
    return "platform=iOS Simulator,id=%s" % candidates[-1][1]


def destination(ctx: Context) -> Tuple[Optional[str], str]:
    x = ctx.config.get("xcode", {})
    if x.get("destination"):
        return x["destination"], ""
    if not which("xcrun"):
        return None, "xcrun not found: iOS tests need a Mac with Xcode (the tezca-apple runner)"
    cp = run(["xcrun", "simctl", "list", "devices", "available", "-j"], ctx.root, timeout=120)
    if cp.returncode != 0:
        return None, "simctl failed: " + cp.stderr[-300:]
    dest = pick_destination(json.loads(cp.stdout), x.get("simulator", "iPhone 16"), x.get("simulatorOS", "latest"))
    if not dest:
        return None, "no available simulator named %r (iOS %s); install it or set xcode.destination" % (
            x.get("simulator"), x.get("simulatorOS", "latest"))
    return dest, ""


def test_schemes(ctx: Context, snapshot: bool) -> Tuple[List[str], str]:
    pkg = ctx.root / ctx.layout("packagesPath", "Packages")
    suffix = ctx.gate("snapshots", {}).get("testTargetSuffix", "SnapshotTests")
    dp = run(["swift", "package", "dump-package", "--package-path", str(pkg)], ctx.root, timeout=600)
    if dp.returncode != 0:
        return [], "dump-package failed: " + dp.stderr[-300:]
    targets = [t["name"] for t in json.loads(dp.stdout).get("targets", []) if t.get("type") == "test"]
    if snapshot:
        return [t for t in targets if t.endswith(suffix)], ""
    configured = ctx.config.get("xcode", {}).get("testSchemes", "auto")
    if isinstance(configured, list):
        return configured, ""
    return [t for t in targets if not t.endswith(suffix)], ""


def parse_test_results(data: dict) -> List[dict]:
    """Flatten `xcresulttool get test-results tests` into test case dicts."""
    cases: List[dict] = []

    def walk(node: dict, trail: List[str]):
        kind = node.get("nodeType", "")
        if kind == "Test Case":
            failures = [c.get("name", "") for c in node.get("children", []) if c.get("nodeType") == "Failure Message"]
            dur = node.get("durationInSeconds")
            if dur is None:
                m = re.match(r"([\d.]+)s", str(node.get("duration", "")))
                dur = float(m.group(1)) if m else 0.0
            cases.append({"classname": ".".join(t for t in trail if t), "name": node.get("name", ""),
                          "result": node.get("result", ""), "duration": float(dur), "failures": failures})
            return
        nxt = trail + ([node.get("name", "")] if kind in ("Unit test bundle", "UI test bundle", "Test Suite") else [])
        for child in node.get("children", []) or []:
            walk(child, nxt)

    for n in data.get("testNodes", []) or []:
        walk(n, [])
    return cases


def junit_from_cases(cases: List[dict], suite_name: str) -> str:
    failed = [c for c in cases if c["result"] == "Failed"]
    skipped = [c for c in cases if c["result"] == "Skipped"]
    suite = ET.Element("testsuite", name=suite_name, tests=str(len(cases)), failures=str(len(failed)),
                       skipped=str(len(skipped)), time="%.3f" % sum(c["duration"] for c in cases))
    for c in cases:
        tc = ET.SubElement(suite, "testcase", classname=c["classname"], name=c["name"], time="%.3f" % c["duration"])
        if c["result"] == "Failed":
            ET.SubElement(tc, "failure", message=redact((c["failures"] or ["failed"])[0])).text = redact("\n".join(c["failures"]))
        elif c["result"] == "Skipped":
            ET.SubElement(tc, "skipped")
    return ET.tostring(suite, encoding="unicode")


_LOC = re.compile(r"StartingLineNumber=(\d+)")


def parse_build_warnings(data: dict, root: Path, own_prefixes: List[str]) -> List[Finding]:
    out: List[Finding] = []
    root_s = str(root.resolve())
    for w in data.get("warnings", []) or []:
        url = w.get("sourceURL", "") or ""
        path = urllib.parse.unquote(urllib.parse.urlparse(url).path) if url else ""
        rel = path[len(root_s) + 1:] if path.startswith(root_s + "/") else path
        if not rel or not any(rel.startswith(p) for p in own_prefixes):
            continue  # warnings from dependencies don't count
        m = _LOC.search(url)
        line = int(m.group(1)) + 1 if m else 0
        msg = w.get("message", "warning")
        out.append(Finding("IOS-BUILD-001", msg, rel, line, msg))
    return out


def run_tests(ctx: Context, snapshot: bool = False, record: bool = False) -> Tuple[StepResult, Optional[Path]]:
    step = "snapshots" if snapshot else "test"
    res = StepResult(step, tool="xcodebuild", scope="full test targets")
    started = time.time()
    if not which("xcodebuild"):
        res.status = UNAVAILABLE
        res.note = "xcodebuild not found: run this on the Mac with Xcode (tezca-apple runner); Linux can't run iOS XCTest"
        return res, None
    pinned = ctx.config.get("toolchain", {}).get("xcode", "")
    xv = run(["xcodebuild", "-version"], ctx.root, timeout=60).stdout.splitlines()
    res.tool_version = xv[0] if xv else ""
    if pinned and pinned not in res.tool_version and ctx.config.get("toolchain", {}).get("enforceVersions", True):
        res.status = UNAVAILABLE
        res.note = "Xcode %s is pinned but %s is selected (xcode-select / DEVELOPER_DIR)" % (pinned, res.tool_version)
        return res, None
    dest, err = destination(ctx)
    if not dest:
        res.status = UNAVAILABLE
        res.note = err
        return res, None
    schemes, err = test_schemes(ctx, snapshot)
    if err:
        res.status = UNAVAILABLE
        res.note = err
        return res, None
    if not schemes:
        res.status = NOT_APPLICABLE if snapshot else FAIL
        res.note = "no snapshot test targets (suffix %s)" % ctx.gate("snapshots", {}).get("testTargetSuffix") if snapshot else \
            "no test targets found; every feature needs a test target (new-feature creates one)"
        if not snapshot:
            res.findings.append(Finding("IOS-TEST-002", res.note))
        return res, None
    out = ctx.reports / ("snapshots" if snapshot else "tests")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    pkg = ctx.root / ctx.layout("packagesPath", "Packages")
    env = {}
    if snapshot:
        artifacts = out / "artifacts"
        artifacts.mkdir()
        # TEST_RUNNER_ variables reach the test process on the simulator without the prefix.
        env["TEST_RUNNER_SNAPSHOT_TESTING_RECORD"] = "all" if record else "never"
        env["TEST_RUNNER_SNAPSHOT_ARTIFACTS"] = str(artifacts)
    bundles = []
    all_cases = []
    warnings: List[Finding] = []
    own = [ctx.layout("sourcesRoot", "Packages/Sources") + "/"] + [a + "/" for a in (ctx.layout("appSources", []) or [])]
    infra_errors = []
    for scheme in schemes:
        bundle = out / ("%s.xcresult" % scheme)
        cmd = ["xcodebuild", "test", "-scheme", scheme, "-destination", dest, "-enableCodeCoverage", "YES",
               "-resultBundlePath", str(bundle)] + list(ctx.config.get("xcode", {}).get("extraTestArgs", []))
        cp = run(cmd, pkg, timeout=int(ctx.config.get("xcode", {}).get("timeoutSeconds", 3600)), env=env)
        (out / ("%s.log" % scheme)).write_text(redact((cp.stdout or "")[-200000:] + "\n" + (cp.stderr or "")[-50000:]))
        if not bundle.exists():
            infra_errors.append("%s: xcodebuild produced no result bundle (exit %d)%s" % (
                scheme, cp.returncode, " — timeout" if cp.returncode == 124 else ""))
            continue
        bundles.append(bundle)
        tr = run(["xcrun", "xcresulttool", "get", "test-results", "tests", "--path", str(bundle)], ctx.root, timeout=300)
        if tr.returncode == 0:
            cases = parse_test_results(json.loads(tr.stdout))
            all_cases.extend(cases)
            (out / ("%s-junit.xml" % scheme)).write_text(junit_from_cases(cases, scheme))
        elif cp.returncode != 0:
            infra_errors.append("%s: build or test run failed before results were recorded (see %s.log)" % (scheme, scheme))
        br = run(["xcrun", "xcresulttool", "get", "build-results", "--path", str(bundle)], ctx.root, timeout=300)
        if br.returncode == 0:
            data = json.loads(br.stdout)
            warnings.extend(parse_build_warnings(data, ctx.root, own))
            for e in data.get("errors", []) or []:
                res.findings.append(Finding("IOS-TEST-002", "build error: " + e.get("message", ""), "", 0, e.get("message", "")))
    failed = [c for c in all_cases if c["result"] == "Failed"]
    for c in failed:
        res.findings.append(Finding("IOS-TEST-004" if snapshot else "IOS-TEST-002",
                                    "%s.%s failed: %s" % (c["classname"], c["name"], (c["failures"] or [""])[0][:300]),
                                    "", 0, "%s.%s" % (c["classname"], c["name"])))
    for e in infra_errors:
        res.findings.append(Finding("IOS-TEST-002", e))
    res.metrics = {"schemes": schemes, "tests": len(all_cases), "failed": len(failed),
                   "skipped": len([c for c in all_cases if c["result"] == "Skipped"])}
    if not snapshot and ctx.gate("warningsAsErrors", True) and warnings:
        res.findings.extend(warnings)
    res.artifacts = [str(p.relative_to(ctx.root)) for p in sorted(out.glob("*-junit.xml"))]
    if snapshot:
        res.artifacts += [str(p.relative_to(ctx.root)) for p in sorted((out / "artifacts").rglob("*.png"))]
    if res.findings:
        res.status = FAIL
    elif not all_cases:
        res.status = FAIL
        res.findings.append(Finding("IOS-TEST-002", "no tests ran"))
    else:
        res.status = PASS
    if snapshot and record:
        res.note = "recorded new references; they need human review before merge"
    merged = None
    if bundles:
        merged = bundles[0]
        if len(bundles) > 1:
            merged = out / "merged.xcresult"
            run(["xcrun", "xcresulttool", "merge"] + [str(b) for b in bundles] + ["--output-path", str(merged)], ctx.root, timeout=600)
            if not merged.exists():
                merged = bundles[0]
    res.duration = time.time() - started
    return res, merged
