"""Shared helpers for the Tezca iOS quality wrapper.

Runs on the python3 that ships with Xcode's command line tools (3.9), so it uses only the
standard library and avoids 3.10+ syntax.
"""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Iterable, List, Optional

REPORT_SCHEMA_VERSION = "1.0"
PASS, FAIL, NOT_APPLICABLE, UNAVAILABLE = "PASS", "FAIL", "NOT_APPLICABLE", "UNAVAILABLE"
REPORT_ONLY = "REPORT_ONLY"  # a measured step that doesn't block yet (mutation before approval)

# Values that look like credentials are replaced before anything reaches a report or a log.
_SECRET_PATTERNS = [
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"sq[apu]_[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"(?i)(token|secret|password|passwd|api[_-]?key)(\s*[=:]\s*)([^\s'\"]{6,})"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
]


def redact(text: str) -> str:
    if not text:
        return text
    out = text
    for pat in _SECRET_PATTERNS:
        if pat.groups >= 3:
            out = pat.sub(lambda m: m.group(1) + m.group(2) + "[REDACTED]", out)
        else:
            out = pat.sub("[REDACTED]", out)
    return out


class Finding:
    def __init__(self, rule_id: str, message: str, path: str = "", line: int = 0,
                 evidence: str = "", severity: str = "error", baselined: bool = False):
        self.rule_id = rule_id
        self.message = message
        self.path = path
        self.line = line
        self.evidence = evidence
        self.severity = severity
        self.baselined = baselined

    def fingerprint(self) -> str:
        # Line numbers move with every edit, so the baseline matches on rule + path + evidence.
        return "|".join([self.rule_id, self.path, self.evidence or self.message])

    def to_dict(self) -> dict:
        return {
            "ruleId": self.rule_id,
            "path": self.path,
            "line": self.line,
            "message": redact(self.message),
            "evidence": redact(self.evidence),
            "severity": self.severity,
            "baselined": self.baselined,
        }

    def one_line(self) -> str:
        loc = self.path + (":%d" % self.line if self.line else "")
        return "%s %s %s" % (self.rule_id, loc or "-", redact(self.message))


class StepResult:
    def __init__(self, step: str, tool: str = "", tool_version: str = "", scope: str = "",
                 status: str = PASS, findings: Optional[List[Finding]] = None,
                 metrics: Optional[dict] = None, artifacts: Optional[List[str]] = None,
                 note: str = "", duration: float = 0.0):
        self.step = step
        self.tool = tool
        self.tool_version = tool_version
        self.scope = scope
        self.status = status
        self.findings = findings or []
        self.metrics = metrics or {}
        self.artifacts = artifacts or []
        self.note = note
        self.duration = duration

    def to_dict(self) -> dict:
        return {
            "step": self.step,
            "tool": self.tool,
            "toolVersion": self.tool_version,
            "scope": self.scope,
            "status": self.status,
            "durationSeconds": round(self.duration, 2),
            "metrics": self.metrics,
            "findings": [f.to_dict() for f in self.findings],
            "artifacts": self.artifacts,
            "note": redact(self.note),
        }


def blocking(result: StepResult) -> bool:
    """UNAVAILABLE in a required step fails, like FAIL. N/A and REPORT_ONLY don't."""
    return result.status in (FAIL, UNAVAILABLE)


# ---------------------------------------------------------------- project / config

def find_root(start: Optional[Path] = None) -> Path:
    here = (start or Path.cwd()).resolve()
    for d in [here] + list(here.parents):
        if (d / ".tezca-quality" / "config.json").is_file():
            return d
    raise SystemExit("quality: no .tezca-quality/config.json found above %s. Run the add-validators skill first." % here)


def load_json(path: Path, default=None):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as exc:
        raise SystemExit("quality: %s is not valid JSON (%s)" % (path, exc))


class Context:
    def __init__(self, root: Path, base: Optional[str], scope: str, mode: str):
        self.root = root
        self.config = load_json(root / ".tezca-quality" / "config.json", {})
        self.rules = load_json(root / ".tezca-quality" / "rules.json", {"rules": []})
        self.exceptions = load_json(root / ".tezca-quality" / "exceptions.json", {"exceptions": [], "publicFacades": []})
        self.baseline = load_json(root / ".tezca-quality" / "arch-baseline.json", {"findings": []})
        self.tezca = load_json(root / ".tezca-ios.json", {}) or {}
        self.reports = root / "quality-reports"
        self.base = base
        self.scope = scope  # "changed" or "full"
        self.mode = mode    # "local", "hook", "ci", "weekly"
        self.head = git(root, "rev-parse", "HEAD", check=False).strip() or "unknown"

    def layout(self, key: str, default=None):
        value = (self.config.get("layout") or {}).get(key, default)
        if key in ("packagesPath", "sourcesRoot", "testsRoot") and isinstance(value, str):
            return norm_path(value) or "."
        if key == "appSources" and isinstance(value, list):
            return [norm_path(v) for v in value if norm_path(v)]
        return value

    def gate(self, key: str, default=None):
        return (self.config.get("gates") or {}).get(key, default)

    def rule_enabled(self, rule_id: str) -> bool:
        for r in self.rules.get("rules", []):
            if r.get("id") == rule_id:
                return bool(r.get("enabled", True))
        return True


# ---------------------------------------------------------------- processes

def norm_path(p: str) -> str:
    """Repo-relative POSIX path without "./" or trailing slashes; "" for the repository root."""
    import posixpath
    if not p:
        return ""
    n = posixpath.normpath(p.replace("\\", "/"))
    return "" if n == "." else n.rstrip("/")


def join_prefix(prefix: str) -> str:
    """Prefix for startswith() checks: "" for the root, otherwise "dir/"."""
    n = norm_path(prefix)
    return n + "/" if n else ""


def which(tool: str) -> Optional[str]:
    return shutil.which(tool)


def run(cmd: List[str], cwd: Path, timeout: Optional[int] = None, env: Optional[dict] = None,
        capture: bool = True) -> subprocess.CompletedProcess:
    full_env = os.environ.copy()
    if env:
        full_env.update(env)
    try:
        return subprocess.run(cmd, cwd=str(cwd), timeout=timeout, env=full_env, text=True,
                              stdout=subprocess.PIPE if capture else None,
                              stderr=subprocess.PIPE if capture else None)
    except subprocess.TimeoutExpired as exc:
        # TimeoutExpired carries bytes even with text=True; decode so callers can keep concatenating str.
        partial = exc.stdout or ""
        if isinstance(partial, bytes):
            partial = partial.decode(errors="replace")
        return subprocess.CompletedProcess(cmd, 124, stdout=partial, stderr="timeout after %ss" % timeout)


def git(root: Path, *args: str, check: bool = True) -> str:
    cp = run(["git"] + list(args), root)
    if check and cp.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (" ".join(args), cp.stderr.strip()))
    return cp.stdout if cp.returncode == 0 else ""


def resolve_base(root: Path, explicit: Optional[str]) -> Optional[str]:
    """Base commit for changed-scope checks: --base, TEZCA_BASE_SHA, then merge-base with main."""
    candidates = [explicit, os.environ.get("TEZCA_BASE_SHA")]
    for c in candidates:
        if c:
            sha = git(root, "rev-parse", "--verify", "--quiet", c + "^{commit}", check=False).strip()
            if sha:
                mb = git(root, "merge-base", sha, "HEAD", check=False).strip()
                return mb or sha
            return None
    for ref in ("origin/main", "main", "origin/master", "master"):
        sha = git(root, "rev-parse", "--verify", "--quiet", ref + "^{commit}", check=False).strip()
        if sha:
            mb = git(root, "merge-base", sha, "HEAD", check=False).strip()
            if mb:
                return mb
    return None


def changed_files(root: Path, base: Optional[str], include_worktree: bool, staged_only: bool = False) -> List[str]:
    files = set()
    if staged_only:
        files.update(_lines(git(root, "diff", "--cached", "--name-only", "--diff-filter=ACMR", check=False)))
        return sorted(files)
    if base:
        files.update(_lines(git(root, "diff", "--name-only", "--diff-filter=ACMR", base, "HEAD", check=False)))
    if include_worktree:
        files.update(_lines(git(root, "diff", "--name-only", "--diff-filter=ACMR", "HEAD", check=False)))
        files.update(_lines(git(root, "ls-files", "--others", "--exclude-standard", check=False)))
    return sorted(f for f in files if (root / f).exists())


def changed_lines(root: Path, base: Optional[str], include_worktree: bool) -> Dict[str, List[int]]:
    """Added/modified line numbers per file, from a zero-context diff."""
    out: Dict[str, List[int]] = {}
    diffs = []
    if base:
        diffs.append(git(root, "diff", "-U0", "--no-color", "--diff-filter=ACMR", base, "HEAD", check=False))
    if include_worktree:
        diffs.append(git(root, "diff", "-U0", "--no-color", "--diff-filter=ACMR", "HEAD", check=False))
    for d in diffs:
        for path, lines in parse_unified_diff(d).items():
            out.setdefault(path, [])
            out[path] = sorted(set(out[path]) | set(lines))
    if include_worktree:
        for f in _lines(git(root, "ls-files", "--others", "--exclude-standard", check=False)):
            p = root / f
            if p.is_file():
                try:
                    n = len(p.read_text(errors="replace").splitlines())
                except OSError:
                    continue
                out[f] = list(range(1, n + 1))
    return out


_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def parse_unified_diff(diff: str) -> Dict[str, List[int]]:
    result: Dict[str, List[int]] = {}
    current = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            target = line[4:].strip()
            current = target[2:] if target.startswith("b/") else (None if target == "/dev/null" else target)
            if current:
                result.setdefault(current, [])
            continue
        m = _HUNK.match(line)
        if m and current:
            start = int(m.group(1))
            count = int(m.group(2)) if m.group(2) is not None else 1
            result[current].extend(range(start, start + count))
    return result


def _lines(text: str) -> List[str]:
    return [l.strip() for l in text.splitlines() if l.strip()]


def matches_any(path: str, globs: Iterable[str]) -> bool:
    for g in globs:
        if fnmatch.fnmatch(path, g):
            return True
        # fnmatch's "**/" needs at least one directory; also try the pattern without it.
        if g.startswith("**/") and fnmatch.fnmatch(path, g[3:]):
            return True
    return False


def tool_version(cmd: List[str], root: Path) -> str:
    if not which(cmd[0]):
        return ""
    cp = run(cmd, root, timeout=60)
    text = (cp.stdout or cp.stderr or "").strip().splitlines()
    return text[0].strip() if text else ""


def sha256_files(root: Path, paths: Iterable[str]) -> str:
    h = hashlib.sha256()
    for rel in sorted(set(paths)):
        h.update(rel.encode())
        p = root / rel
        try:
            h.update(p.read_bytes())
        except (FileNotFoundError, IsADirectoryError, PermissionError):
            h.update(b"<missing>")
    return h.hexdigest()


def git_state_dir(root: Path) -> Path:
    """Per-worktree state (locks, caches, hook rounds) inside the worktree's own git dir."""
    gd = git(root, "rev-parse", "--git-dir", check=False).strip()
    base = Path(gd) if gd else root / ".git"
    if not base.is_absolute():
        base = root / base
    d = base / "tezca-quality"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------- reports

def write_reports(ctx: Context, command: str, results: List[StepResult], started: float) -> dict:
    ctx.reports.mkdir(parents=True, exist_ok=True)
    overall = PASS
    if any(blocking(r) for r in results):
        overall = FAIL
    summary = {
        "schemaVersion": REPORT_SCHEMA_VERSION,
        "tool": "tezca-quality",
        "toolVersion": _plugin_version(ctx.root),
        "stack": "ios",
        "command": command,
        "mode": ctx.mode,
        "commit": ctx.head,
        "baseCommit": ctx.base or "",
        "scope": ctx.scope,
        "status": overall,
        "startedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
        "durationSeconds": round(time.time() - started, 2),
        "steps": [r.to_dict() for r in results],
    }
    (ctx.reports / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    write_junit(ctx.reports / "quality-junit.xml", results)
    return summary


def write_junit(path: Path, results: List[StepResult]) -> None:
    suites = ET.Element("testsuites", name="tezca-quality")
    for r in results:
        failures = [f for f in r.findings if not f.baselined and f.severity == "error"] if r.status == FAIL else []
        suite = ET.SubElement(suites, "testsuite", name=r.step, tests=str(max(1, len(failures))),
                              failures=str(len(failures) if r.status == FAIL else 0),
                              errors="1" if r.status == UNAVAILABLE else "0",
                              skipped="1" if r.status in (NOT_APPLICABLE, REPORT_ONLY) else "0",
                              time="%.2f" % r.duration)
        if not failures:
            case = ET.SubElement(suite, "testcase", classname=r.step, name=r.step, time="%.2f" % r.duration)
            if r.status == UNAVAILABLE:
                ET.SubElement(case, "error", message=redact(r.note or "tool unavailable"))
            elif r.status == FAIL:
                ET.SubElement(case, "failure", message=redact(r.note or "failed"))
            elif r.status in (NOT_APPLICABLE, REPORT_ONLY):
                ET.SubElement(case, "skipped", message=redact(r.note or r.status))
        for f in failures:
            case = ET.SubElement(suite, "testcase", classname=r.step, name="%s %s:%d" % (f.rule_id, f.path, f.line))
            ET.SubElement(case, "failure", message=redact(f.message), type=f.rule_id).text = redact(f.evidence)
    path.write_text(ET.tostring(suites, encoding="unicode"))


def _plugin_version(root: Path) -> str:
    try:
        return (root / ".tezca-quality" / "VERSION").read_text().strip()
    except FileNotFoundError:
        return "unknown"
