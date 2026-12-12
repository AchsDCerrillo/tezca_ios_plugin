"""IOS-DEP-001: dependencies are pinned in Package.resolved and covered by Dependabot.

This validates manifests and configuration; it doesn't replace Dependabot's own alerts.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import List

from .common import FAIL, PASS, Context, Finding, StepResult, git

_PKG_URL = re.compile(r"\.package\(\s*url:\s*\"([^\"]+)\"")


def _norm(url: str) -> str:
    u = url.strip().lower()
    u = re.sub(r"\.git$", "", u)
    return u.rstrip("/")


def resolved_urls(resolved: dict) -> List[str]:
    pins = resolved.get("pins") or (resolved.get("object") or {}).get("pins") or []
    return [_norm(p.get("location") or p.get("repositoryURL") or "") for p in pins]


def check_dependabot(text: str, packages_dir: str) -> List[str]:
    """Problems with .github/dependabot.yml (a plain-text check; no YAML library on stock macOS python)."""
    problems = []
    if not text.strip():
        return ["missing .github/dependabot.yml"]
    ecosystems = re.findall(r"package-ecosystem:\s*[\"']?([\w-]+)", text)
    if "swift" not in ecosystems:
        problems.append("dependabot.yml has no swift ecosystem entry for /%s" % packages_dir)
    if "github-actions" not in ecosystems:
        problems.append("dependabot.yml has no github-actions entry")
    return problems


def run_dependencies(ctx: Context) -> StepResult:
    res = StepResult("dependencies", tool="tezca-deps", scope="Package.swift / Package.resolved / dependabot.yml")
    started = time.time()
    pkg = ctx.layout("packagesPath", "Packages")
    manifest = ctx.root / pkg / "Package.swift"
    resolved = ctx.root / pkg / "Package.resolved"
    if manifest.exists():
        urls = sorted({_norm(u) for u in _PKG_URL.findall(manifest.read_text())})
        if urls and not resolved.exists():
            res.findings.append(Finding("IOS-DEP-001", "Package.resolved is missing; resolve and commit it so builds are reproducible",
                                        "%s/Package.resolved" % pkg, 0, "missing Package.resolved"))
        elif urls:
            try:
                pinned = set(resolved_urls(json.loads(resolved.read_text())))
            except json.JSONDecodeError:
                pinned = set()
                res.findings.append(Finding("IOS-DEP-001", "Package.resolved isn't valid JSON", "%s/Package.resolved" % pkg))
            for u in urls:
                if u not in pinned:
                    res.findings.append(Finding("IOS-DEP-001", "%s is declared but not pinned in Package.resolved" % u,
                                                "%s/Package.resolved" % pkg, 0, u))
        if resolved.exists():
            cp_ok = git(ctx.root, "ls-files", "--error-unmatch", str(resolved.relative_to(ctx.root)), check=False)
            if not cp_ok.strip():
                res.findings.append(Finding("IOS-DEP-001", "Package.resolved isn't committed", "%s/Package.resolved" % pkg))
        for m in re.finditer(r"\.package\(\s*url:\s*\"([^\"]+)\"\s*,\s*branch:", manifest.read_text()):
            res.findings.append(Finding("IOS-DEP-001", "%s tracks a branch; pin a version" % m.group(1),
                                        "%s/Package.swift" % pkg, 0, m.group(1)))
    dep = ctx.root / ".github" / "dependabot.yml"
    for p in check_dependabot(dep.read_text() if dep.exists() else "", pkg):
        res.findings.append(Finding("IOS-DEP-001", p, ".github/dependabot.yml", 0, p))
    res.status = FAIL if res.findings else PASS
    res.duration = time.time() - started
    return res
