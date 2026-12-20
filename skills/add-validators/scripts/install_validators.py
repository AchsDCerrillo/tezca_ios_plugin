#!/usr/bin/env python3
"""Installs (or updates) the Tezca iOS quality validators in a project. Idempotent.

    python3 install_validators.py --root <project> [--dry-run] [--json]
        [--agent-hooks claude,codex|none] [--git-hooks]
        [--codeowner @user] [--linux-runner '[self-hosted, linux, x64, tezca-quality]']
        [--apple-runner '[self-hosted, macOS, tezca-apple]'] [--confirm-mapping]

What it does, file by file:
  managed tools   `quality`, .tezca-quality/bin, hooks, arch-extract, VERSION. Updated to this
                  plugin's version only when the project copy is unmodified since the last install
                  (hash in .tezca-quality/manifest.json); a locally edited copy is a conflict.
  policy files    config.json, rules.json, exceptions.json, arch-baseline.json, .swiftlint.yml,
                  .swiftformat, workflows, dependabot.yml, CODEOWNERS: created when missing,
                  never overwritten. config.json/rules.json only gain keys or rules that are new.
  merges          .gitignore lines, .claude/settings.json and .codex/hooks.json hook entries,
                  the AGENTS.md block (and CLAUDE.md's when that file exists).
A second run with the same plugin version changes nothing. Nothing here builds, tests or
regenerates the app; nothing touches secrets. --dry-run prints the plan without writing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SKILL = Path(__file__).resolve().parent.parent
ASSETS = SKILL / "assets" / "project"
AGENT_ASSETS = SKILL / "assets" / "agent"
VERSION = (ASSETS / ".tezca-quality" / "VERSION").read_text().strip()
MANAGED_PREFIXES = (".tezca-quality/bin/", ".tezca-quality/hooks/", ".tezca-quality/arch-extract/")
MANAGED_FILES = ("quality", ".tezca-quality/VERSION")
POLICY_TEMPLATES = (
    ".tezca-quality/config.json", ".tezca-quality/rules.json", ".tezca-quality/exceptions.json",
    ".tezca-quality/arch-baseline.json", ".swiftlint.yml", ".swiftformat",
    ".github/workflows/quality.yml", ".github/workflows/quality-weekly.yml", ".github/workflows/release-gate.yml",
    ".github/dependabot.yml",
)
GITIGNORE_LINES = ["quality-reports/", ".tezca-quality/arch-extract/.build/", "xcuserdata/"]
OUR_MARKER = "managed by the add-validators skill"


class Plan:
    def __init__(self):
        self.actions: List[Tuple[str, str, str]] = []  # (kind, path, detail)
        self.writes: Dict[str, Tuple[bytes, bool]] = {}  # path -> (content, executable)
        self.manual: List[str] = []

    def add(self, kind: str, path: str, detail: str = ""):
        self.actions.append((kind, path, detail))

    def write(self, path: str, content: bytes, executable: bool = False, kind: str = "create", detail: str = ""):
        self.writes[path] = (content, executable)
        self.add(kind, path, detail)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def read(p: Path) -> Optional[bytes]:
    try:
        return p.read_bytes()
    except FileNotFoundError:
        return None


# ---------------------------------------------------------------- detection

def detect(root: Path, confirm_mapping: bool) -> dict:
    info = {"tezca": False, "packagesPath": "Packages", "appDir": "", "xcodeproj": "", "mode": "native",
            "database": "none", "kmpModule": "", "kmpExposes": "usecases", "mappingConfirmed": False,
            "notes": [], "isGit": (root / ".git").exists()}
    cfg_path = root / ".tezca-ios.json"
    if cfg_path.exists():
        cfg = json.loads(cfg_path.read_text())
        info["tezca"] = True
        info["packagesPath"] = cfg.get("packagesPath", "Packages")
        app = cfg.get("appName", "")
        info["appDir"] = app if app and (root / app).is_dir() else ""
        info["xcodeproj"] = "%s.xcodeproj" % app if app and (root / ("%s.xcodeproj" % app)).exists() else ""
        info["mode"] = cfg.get("mode", "native")
        info["database"] = cfg.get("database", "none")
        kmp = cfg.get("kmp") or {}
        info["kmpModule"] = kmp.get("module") or kmp.get("product") or ""
        info["kmpExposes"] = kmp.get("exposes", "usecases")
        info["mappingConfirmed"] = True
    else:
        projects = sorted(p.name for p in root.glob("*.xcodeproj"))
        info["xcodeproj"] = projects[0] if projects else ""
        pkgs = [p.parent for p in root.glob("*/Package.swift")] + ([root] if (root / "Package.swift").exists() else [])
        if pkgs:
            info["packagesPath"] = pkgs[0].relative_to(root).as_posix() if pkgs[0] != root else "."
        if info["xcodeproj"]:
            cand = root / info["xcodeproj"][: -len(".xcodeproj")]
            info["appDir"] = cand.name if cand.is_dir() else ""
        info["mappingConfirmed"] = confirm_mapping
        info["notes"].append("No .tezca-ios.json: module layout was inferred (packages at %r, app sources at %r). "
                             "Architecture rules stay off until the mapping is confirmed (--confirm-mapping)."
                             % (info["packagesPath"], info["appDir"] or "-"))
    return info


def repo_slug(root: Path) -> str:
    try:
        url = subprocess.run(["git", "remote", "get-url", "origin"], cwd=str(root), text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.strip()
    except FileNotFoundError:
        url = ""
    return url.rstrip("/").split("/")[-1].replace(".git", "") or root.name


def weekly_cron(root: Path) -> str:
    """Sunday between 07:00 and 08:59 UTC (01:00–02:59 in CDMX), staggered by repository name."""
    n = int(hashlib.sha256(repo_slug(root).encode()).hexdigest(), 16) % 120
    return "%d %d * * 0" % (n % 60, 7 + n // 60)


# ---------------------------------------------------------------- rendering

def substitutions(info: dict, args, root: Path) -> Dict[str, str]:
    pkg = info["packagesPath"]
    included = ["  - %s/Sources" % pkg, "  - %s/Tests" % pkg]
    if info["appDir"]:
        included.append("  - %s" % info["appDir"])
    return {
        "__MAPPING_CONFIRMED__": "true" if info["mappingConfirmed"] else "false",
        "__PACKAGES_PATH__": pkg,
        "__APP_DIR__": info["appDir"],
        "__MODE__": info["mode"],
        "__DATABASE__": info["database"],
        "__KMP_MODULE__": info["kmpModule"],
        "__KMP_EXPOSES__": info["kmpExposes"],
        "__XCODE_PROJECT__": info["xcodeproj"],
        "__LINUX_RUNNER__": args.linux_runner,
        "__APPLE_RUNNER__": args.apple_runner,
        "__WEEKLY_CRON__": weekly_cron(root),
        "__SWIFTLINT_INCLUDED__": "\n".join(included),
    }


def render(rel: str, subs: Dict[str, str]) -> bytes:
    text = (ASSETS / rel).read_text()
    for k, v in subs.items():
        text = text.replace(k, v)
    if rel == ".tezca-quality/config.json":
        data = json.loads(text)
        data["layout"]["appSources"] = [a for a in data["layout"]["appSources"] if a]
        text = json.dumps(data, indent=2) + "\n"
    return text.encode()


def default_exceptions(info: dict) -> bytes:
    data = json.loads((ASSETS / ".tezca-quality/exceptions.json").read_text())
    if info["database"] == "coredata":
        data["exceptions"].append({
            "rule": "IOS-ARCH-008", "path": "%s/Sources/Database/CoreDataStack.swift" % info["packagesPath"],
            "symbol": "CoreDataStack",
            "reason": "Template type that serializes all access to NSPersistentContainer internally.",
            "approvedBy": "tezca-ios-development start-ios template (review on adoption)"})
    return (json.dumps(data, indent=2) + "\n").encode()


# ---------------------------------------------------------------- planning

def plan_managed(root: Path, plan: Plan, manifest: dict) -> Dict[str, str]:
    new_manifest = {}
    candidates = []
    for p in sorted(ASSETS.rglob("*")):
        if p.is_dir() or "__pycache__" in p.parts or p.name == ".DS_Store":
            continue
        rel = p.relative_to(ASSETS).as_posix()
        if rel in MANAGED_FILES or rel.startswith(MANAGED_PREFIXES):
            candidates.append(rel)
    for rel in candidates:
        src = (ASSETS / rel).read_bytes()
        executable = os.access(ASSETS / rel, os.X_OK)
        cur = read(root / rel)
        new_manifest[rel] = sha(src)
        if cur is None:
            plan.write(rel, src, executable, "create")
        elif cur == src:
            if executable and not os.access(root / rel, os.X_OK):
                plan.write(rel, src, executable, "update", "restore executable bit")
            continue
        elif manifest.get(rel) == sha(cur):
            plan.write(rel, src, executable, "update", "to %s" % VERSION)
        else:
            plan.add("conflict", rel, "edited locally since install; kept. Compare with the plugin copy and merge by hand")
            # Keep the hash we installed, never the local one: recording the local hash would make the
            # next run treat the user's file as ours and overwrite it.
            if rel in manifest:
                new_manifest[rel] = manifest[rel]
            else:
                new_manifest.pop(rel, None)
    return new_manifest


def plan_policy(root: Path, plan: Plan, info: dict, subs: Dict[str, str], args) -> None:
    for rel in POLICY_TEMPLATES:
        cur = read(root / rel)
        if rel == ".tezca-quality/exceptions.json":
            content = default_exceptions(info)
        else:
            content = render(rel, subs)
        if cur is None:
            plan.write(rel, content, False, "create")
            continue
        if rel == ".tezca-quality/config.json":
            have = json.loads(cur)
            merged = merge_missing_keys(have, json.loads(content))
            details = []
            if merged != have:
                details.append("added new keys; existing values kept")
            # New protected paths only ever strengthen the policy, so they are added to existing installs.
            want = json.loads(content).get("protectedPaths", [])
            extra = [x for x in want if x not in merged.get("protectedPaths", [])]
            if extra:
                merged["protectedPaths"] = list(merged.get("protectedPaths", [])) + extra
                details.append("protected %s" % ", ".join(extra))
            # The user confirmed the inferred layout in this run: turn the architecture rules on.
            if args.confirm_mapping and not merged.get("layout", {}).get("mappingConfirmed"):
                merged.setdefault("layout", {})["mappingConfirmed"] = True
                details.append("layout.mappingConfirmed set to true (--confirm-mapping)")
            if merged != have:
                plan.write(rel, (json.dumps(merged, indent=2) + "\n").encode(), False, "merge", "; ".join(details))
            continue
        if rel == ".tezca-quality/rules.json":
            have = json.loads(cur)
            ids = {r["id"] for r in have.get("rules", [])}
            new = [r for r in json.loads(content)["rules"] if r["id"] not in ids]
            if new:
                have.setdefault("rules", []).extend(new)
                plan.write(rel, (json.dumps(have, indent=2) + "\n").encode(), False, "merge",
                           "added rules %s" % ", ".join(r["id"] for r in new))
            continue
        if rel == ".github/dependabot.yml":
            text = cur.decode(errors="replace")
            missing = [e for e in ("swift", "github-actions") if not re.search(r"package-ecosystem:\s*[\"']?%s\b" % e, text)]
            if missing:
                plan.manual.append("Add %s to .github/dependabot.yml (kept as is). Template: %s" % (
                    " and ".join(missing), (ASSETS / ".github/dependabot.yml").as_posix()))
            continue
        if cur != content and OUR_MARKER not in cur.decode(errors="replace"):
            plan.add("keep", rel, "exists and isn't ours; left untouched")
            if rel == ".github/workflows/quality.yml":
                plan.manual.append(".github/workflows/quality.yml already exists and wasn't created by add-validators; "
                                   "merge the template by hand so the quality-gate check exists.")
    # CODEOWNERS for protected paths
    co = root / ".github" / "CODEOWNERS"
    owner = args.codeowner
    lines = ["# Tezca quality policy (managed by the add-validators skill): changes need review by an owner."] + [
        "/%s %s" % (p, owner or "@OWNER") for p in (
            ".tezca-quality/", ".swiftlint.yml", ".swiftformat", ".github/workflows/", ".github/dependabot.yml",
            ".github/CODEOWNERS", "quality")] + ["**/__Snapshots__/ %s" % (owner or "@OWNER")]
    block = ("\n".join(lines) + "\n").encode()
    cur = read(co)
    if cur is None and owner:
        plan.write(".github/CODEOWNERS", block, False, "create")
    elif cur is None:
        plan.manual.append("Create .github/CODEOWNERS for the protected quality paths (rerun with --codeowner @you):\n" +
                           block.decode())
    elif b".tezca-quality/" not in cur:
        if owner:
            plan.write(".github/CODEOWNERS", cur.rstrip(b"\n") + b"\n\n" + block, False, "merge", "appended protected paths")
        else:
            plan.manual.append("Append the protected quality paths to .github/CODEOWNERS:\n" + block.decode())
    # Existing release/dev workflows: wire the release gate by hand (they hold signing config).
    wf_dir = root / ".github" / "workflows"
    if wf_dir.is_dir():
        for wf in sorted(wf_dir.glob("*.y*ml")):
            name = wf.name
            if name in ("quality.yml", "quality-weekly.yml", "release-gate.yml"):
                continue
            text = wf.read_text(errors="replace")
            if re.search(r"archive|testflight|fastlane|exportArchive|app-store|altool|notarytool", text, re.I):
                if "release-gate.yml" not in text:
                    plan.manual.append("%s builds or publishes: add a `verify-quality` job that calls "
                                       "./.github/workflows/release-gate.yml with the exact SHA, make the build job need it, "
                                       "and drop any test runs it duplicates from CI. Keep its signing as is." % wf.relative_to(root))
            if re.search(r"xcodebuild[^\n]*\btest\b|swift test", text) and "release" not in name.lower():
                plan.manual.append("%s also runs tests; once quality.yml is required, consider removing the duplicate run." % wf.relative_to(root))


def merge_missing_keys(have, new):
    if isinstance(have, dict) and isinstance(new, dict):
        out = dict(have)
        for k, v in new.items():
            out[k] = merge_missing_keys(have[k], v) if k in have else v
        return out
    return have


def plan_gitignore(root: Path, plan: Plan) -> None:
    gi = root / ".gitignore"
    cur = read(gi) or b""
    text = cur.decode(errors="replace")
    missing = [l for l in GITIGNORE_LINES if l not in text.splitlines()]
    if missing:
        add = ("" if not text or text.endswith("\n") else "\n") + "# Tezca quality\n" + "\n".join(missing) + "\n"
        plan.write(".gitignore", (text + add).encode(), False, "merge" if cur else "create", "ignore %s" % ", ".join(missing))


def merge_hooks(cur: dict, ours: dict) -> Tuple[dict, bool]:
    changed = False
    out = json.loads(json.dumps(cur))
    hooks = out.setdefault("hooks", {})
    for event, groups in ours["hooks"].items():
        existing = hooks.setdefault(event, [])
        present = any("agent_hook.py" in h.get("command", "") for g in existing for h in g.get("hooks", []))
        if not present:
            existing.extend(groups)
            changed = True
    return out, changed


def plan_agent_hooks(root: Path, plan: Plan, agents: List[str]) -> None:
    targets = {"claude": (".claude/settings.json", "claude-settings-hooks.json"),
               "codex": (".codex/hooks.json", "codex-hooks.json")}
    for agent in agents:
        rel, tmpl = targets[agent]
        ours = json.loads((AGENT_ASSETS / tmpl).read_text())
        cur_b = read(root / rel)
        if cur_b is None:
            plan.write(rel, (json.dumps(ours, indent=2) + "\n").encode(), False, "create", "%s hooks" % agent)
            continue
        try:
            cur = json.loads(cur_b)
        except json.JSONDecodeError:
            plan.add("conflict", rel, "not valid JSON; add the hooks from %s by hand" % (AGENT_ASSETS / tmpl))
            continue
        merged, changed = merge_hooks(cur, ours)
        if changed:
            plan.write(rel, (json.dumps(merged, indent=2) + "\n").encode(), False, "merge", "%s SessionStart/Stop hooks" % agent)
    if "codex" in agents:
        plan.manual.append("Codex runs project hooks only after you trust them: open Codex in the repo and approve them with /hooks.")


BLOCK_RE = re.compile(r"<!-- tezca-quality:start.*?<!-- tezca-quality:end -->\n?", re.S)


def plan_agents_md(root: Path, plan: Plan, agents: List[str]) -> None:
    block = (AGENT_ASSETS / "agents-block.md").read_text()
    # Claude Code loads CLAUDE.md, not AGENTS.md: give it a one-line import when there's no CLAUDE.md yet.
    if "claude" in agents and read(root / "CLAUDE.md") is None:
        plan.write("CLAUDE.md", b"@AGENTS.md\n", False, "create", "imports AGENTS.md for Claude Code")
    for rel, create in (("AGENTS.md", True), ("CLAUDE.md", False)):
        if rel in plan.writes:
            continue
        cur_b = read(root / rel)
        if cur_b is None:
            if create:
                plan.write(rel, ("# Agent instructions\n\n" + block).encode(), False, "create")
            continue
        cur = cur_b.decode(errors="replace")
        if rel == "CLAUDE.md" and re.search(r"^@AGENTS\.md\s*$", cur, re.M) and not BLOCK_RE.search(cur):
            continue  # it imports AGENTS.md, which carries the block
        if BLOCK_RE.search(cur):
            new = BLOCK_RE.sub(block, cur, count=1)
        else:
            new = cur.rstrip("\n") + "\n\n" + block
        if new != cur:
            plan.write(rel, new.encode(), False, "merge", "quality block")


# ---------------------------------------------------------------- apply

def apply(root: Path, plan: Plan, manifest: Dict[str, str]) -> None:
    for rel, (content, executable) in plan.writes.items():
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".tezca-tmp")
        tmp.write_bytes(content)
        if executable:
            tmp.chmod(tmp.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        os.replace(tmp, dest)
    mf = root / ".tezca-quality" / "manifest.json"
    data = {"version": VERSION, "files": manifest}
    new = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()
    if read(mf) != new:
        mf.parent.mkdir(parents=True, exist_ok=True)
        mf.write_bytes(new)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", required=True)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--agent-hooks", default="claude,codex", help="comma list of claude,codex, or none")
    p.add_argument("--git-hooks", action="store_true", help="install pre-commit/pre-push now (opt-in)")
    p.add_argument("--codeowner", default="", help="GitHub user or team that owns the quality policy, e.g. @AchsDCerrillo")
    p.add_argument("--linux-runner", default="[self-hosted, linux, x64, tezca-quality]")
    p.add_argument("--apple-runner", default="[self-hosted, macOS, tezca-apple]")
    p.add_argument("--confirm-mapping", action="store_true", help="the inferred module layout was confirmed by the user")
    args = p.parse_args(argv)

    root = Path(args.root).expanduser().resolve()
    if not root.is_dir():
        print("install_validators: %s is not a directory" % root, file=sys.stderr)
        return 3
    if root == SKILL.parent.parent:
        print("install_validators: pick the app project, not the plugin itself", file=sys.stderr)
        return 3
    agents = [a.strip() for a in args.agent_hooks.split(",") if a.strip() and a.strip() != "none"]
    bad = [a for a in agents if a not in ("claude", "codex")]
    if bad:
        print("install_validators: unknown agent(s) %s" % bad, file=sys.stderr)
        return 3

    info = detect(root, args.confirm_mapping)
    manifest = (json.loads(read(root / ".tezca-quality/manifest.json") or b"{}") or {}).get("files", {})
    plan = Plan()
    subs = substitutions(info, args, root)
    new_manifest = plan_managed(root, plan, manifest)
    plan_policy(root, plan, info, subs, args)
    plan_gitignore(root, plan)
    plan_agent_hooks(root, plan, agents)
    plan_agents_md(root, plan, agents)
    if not info["isGit"]:
        plan.manual.append("This folder isn't a git repository yet: changed-scope checks, hooks and CI need git.")
    if args.git_hooks:
        plan.manual.append("Git hooks: run .tezca-quality/hooks/install-git-hooks.sh after this install (shown below).")
    tc = json.loads(render(".tezca-quality/config.json", subs))["toolchain"]
    plan.manual.append("Install the pinned tools on every Mac that runs checks: SwiftLint %s, SwiftFormat %s, "
                       "and pin toolchain.xcode in .tezca-quality/config.json to the runner's Xcode. Then run "
                       "`./quality doctor` and `./quality baseline` to measure before enforcing."
                       % (tc["swiftlint"], tc["swiftformat"]))
    plan.manual.append("GitHub: make `quality-gate` a required check on main with a ruleset (no bypass for agents), "
                       "restrict who can add the quality-policy-approved label, and register the runners "
                       "(tezca-quality on Linux, tezca-apple on the Mac) for this private repository only.")

    changes = [a for a in plan.actions if a[0] in ("create", "update", "merge")]
    report = {
        "version": VERSION, "root": str(root), "dryRun": args.dry_run, "detected": info,
        "actions": [{"action": k, "path": pth, "detail": d} for k, pth, d in plan.actions],
        "manualSteps": plan.manual, "changes": len(changes),
    }
    if not args.dry_run:
        apply(root, plan, new_manifest)
        if args.git_hooks:
            cp = subprocess.run([str(root / ".tezca-quality/hooks/install-git-hooks.sh")], cwd=str(root), text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            report["gitHooks"] = cp.stdout.strip()
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("Tezca iOS validators %s -> %s%s" % (VERSION, root, " (dry run, nothing written)" if args.dry_run else ""))
        for n in info["notes"]:
            print("note: " + n)
        if not plan.actions:
            print("No changes: the project already has this version of the validators.")
        for k, pth, d in plan.actions:
            print("  %-9s %s%s" % (k, pth, ("  — " + d) if d else ""))
        if report.get("gitHooks"):
            print(report["gitHooks"])
        if plan.manual:
            print("\nManual steps:")
            for m in plan.manual:
                print("  - " + m)
    conflicts = [a for a in plan.actions if a[0] == "conflict"]
    return 2 if conflicts else 0


if __name__ == "__main__":
    sys.exit(main())
