"""IOS-POLICY-001: protected quality files can't be weakened without human approval.

Compares the working tree (or HEAD in CI) with the trusted base commit. Any change to a protected
path is reported; changes that loosen a gate, disable a rule, add an exception or grow the
baseline fail unless TEZCA_POLICY_APPROVED=1 (CI sets it from the quality-policy-approved label,
which only humans should be allowed to apply; CODEOWNERS and rulesets are the real protection).
"""
from __future__ import annotations

import json
import os
import time
from typing import List, Optional

from .common import FAIL, NOT_APPLICABLE, PASS, Context, Finding, StepResult, git, matches_any

SNAPSHOT_GLOB = "**/__Snapshots__/**"

# The validator's own code and wiring. Protected even if an older config.json doesn't list them.
ALWAYS_PROTECTED = [
    "quality",
    ".tezca-quality/VERSION",
    ".tezca-quality/bin/**",
    ".tezca-quality/hooks/**",
    ".tezca-quality/arch-extract/**",
    ".tezca-quality/config.json",
    ".tezca-quality/rules.json",
    ".tezca-quality/exceptions.json",
    ".tezca-quality/arch-baseline.json",
]


def policy_changed_paths(ctx: Context) -> List[str]:
    """Every path added, modified or deleted since the base, renames split into delete + add.

    `--no-renames` matters: with rename detection a protected file moved elsewhere shows up only
    under its new name, and the deletion of the protected path would go unnoticed.
    """
    out = set()
    if ctx.mode == "ci":
        out.update(_split(git(ctx.root, "diff", "--name-only", "--no-renames", ctx.base, "HEAD", check=False)))
    else:
        # base..worktree, staged and unstaged together, plus files git doesn't track yet.
        out.update(_split(git(ctx.root, "diff", "--name-only", "--no-renames", ctx.base, check=False)))
        out.update(_split(git(ctx.root, "ls-files", "--others", "--exclude-standard", check=False)))
    return sorted(out)


def _split(text: str) -> List[str]:
    return [l.strip() for l in (text or "").splitlines() if l.strip()]


def _base_json(ctx: Context, rel: str) -> Optional[dict]:
    if not ctx.base:
        return None
    text = git(ctx.root, "show", "%s:%s" % (ctx.base, rel), check=False)
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def _cur_json(ctx: Context, rel: str) -> Optional[dict]:
    try:
        return json.loads((ctx.root / rel).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def weakenings(base_cfg: dict, cur_cfg: dict, base_rules: dict, cur_rules: dict, base_exc: dict, cur_exc: dict,
               base_bl: dict, cur_bl: dict) -> List[str]:
    """Human-readable list of changes that make the gate easier to pass."""
    out = []
    bg, cg = (base_cfg or {}).get("gates", {}), (cur_cfg or {}).get("gates", {})
    if float(cg.get("diffCoverageMin", 0)) < float(bg.get("diffCoverageMin", 0)):
        out.append("diffCoverageMin lowered %s -> %s" % (bg.get("diffCoverageMin"), cg.get("diffCoverageMin")))
    bm, cm = bg.get("mutation", {}) or {}, cg.get("mutation", {}) or {}
    if float(cm.get("minScore", 0)) < float(bm.get("minScore", 0)):
        out.append("mutation.minScore lowered %s -> %s" % (bm.get("minScore"), cm.get("minScore")))
    if bm.get("enforce") and not cm.get("enforce"):
        out.append("mutation.enforce switched off")
    if bg.get("warningsAsErrors", True) and not cg.get("warningsAsErrors", True):
        out.append("warningsAsErrors switched off")
    bs, cs = bg.get("snapshots", {}) or {}, cg.get("snapshots", {}) or {}
    if bs.get("enabled") and not cs.get("enabled"):
        out.append("snapshots switched off")
    bl, cl = (base_cfg or {}).get("layout", {}), (cur_cfg or {}).get("layout", {})
    added_products = set(cl.get("allowedFeatureProducts", [])) - set(bl.get("allowedFeatureProducts", []))
    if added_products:
        out.append("allowedFeatureProducts added %s" % sorted(added_products))
    if set(bl.get("infrastructureModules", [])) != set(cl.get("infrastructureModules", [])) and bl:
        out.append("infrastructureModules changed")
    if bl.get("mappingConfirmed") and not cl.get("mappingConfirmed", True):
        out.append("layout.mappingConfirmed switched off (disables architecture rules)")
    btc, ctc = (base_cfg or {}).get("toolchain", {}), (cur_cfg or {}).get("toolchain", {})
    if btc.get("enforceVersions", True) and not ctc.get("enforceVersions", True):
        out.append("toolchain.enforceVersions switched off")
    removed_protected = set((base_cfg or {}).get("protectedPaths", [])) - set((cur_cfg or {}).get("protectedPaths", []))
    if removed_protected:
        out.append("protectedPaths removed %s" % sorted(removed_protected))
    base_rule = {r["id"]: r for r in (base_rules or {}).get("rules", [])}
    cur_rule = {r["id"]: r for r in (cur_rules or {}).get("rules", [])}
    for rid, r in base_rule.items():
        if rid not in cur_rule:
            out.append("rule %s removed" % rid)
        elif r.get("enabled", True) and not cur_rule[rid].get("enabled", True):
            out.append("rule %s disabled" % rid)
    be = {json.dumps(e, sort_keys=True) for e in (base_exc or {}).get("exceptions", [])}
    ce = {json.dumps(e, sort_keys=True) for e in (cur_exc or {}).get("exceptions", [])}
    if ce - be:
        out.append("%d architecture exception(s) added" % len(ce - be))
    if set((cur_exc or {}).get("publicFacades", [])) - set((base_exc or {}).get("publicFacades", [])):
        out.append("public facades added")
    bb = {e.get("fingerprint") for e in (base_bl or {}).get("findings", [])}
    cb = {e.get("fingerprint") for e in (cur_bl or {}).get("findings", [])}
    if cb - bb:
        out.append("architecture baseline grew by %d finding(s)" % len(cb - bb))
    return out


def run_policy(ctx: Context, changed: List[str], approved: Optional[bool] = None) -> StepResult:
    res = StepResult("policy", tool="tezca-policy", scope="protected paths vs %s" % (ctx.base or "-"))
    started = time.time()
    if approved is None:
        approved = os.environ.get("TEZCA_POLICY_APPROVED") == "1"
    if not ctx.base:
        res.status = NOT_APPLICABLE if ctx.mode != "ci" else FAIL
        res.note = "no trusted base commit to compare against"
        if ctx.mode == "ci":
            res.findings.append(Finding("IOS-POLICY-001", "CI needs a base commit (fetch history: fetch-depth 0)"))
        return res
    if _base_json(ctx, ".tezca-quality/config.json") is None:
        # The change that introduces the validators has nothing trusted to compare with. It is reviewed
        # like any other protected change (CODEOWNERS), but blocking it here would block adoption itself.
        res.status = PASS
        res.note = "validators introduced in this change (no policy at the base); review it through CODEOWNERS"
        res.metrics = {"bootstrap": True}
        return res
    # The trusted base decides what is protected: a change can't unprotect itself by editing the list.
    base_cfg = _base_json(ctx, ".tezca-quality/config.json") or {}
    protected = sorted(set(base_cfg.get("protectedPaths", [])) | set(ctx.config.get("protectedPaths", []))
                       | set(ALWAYS_PROTECTED))
    touched = sorted(p for p in set(changed) | set(policy_changed_paths(ctx)) if matches_any(p, protected))
    weak = weakenings(
        _base_json(ctx, ".tezca-quality/config.json"), _cur_json(ctx, ".tezca-quality/config.json"),
        _base_json(ctx, ".tezca-quality/rules.json"), _cur_json(ctx, ".tezca-quality/rules.json"),
        _base_json(ctx, ".tezca-quality/exceptions.json"), _cur_json(ctx, ".tezca-quality/exceptions.json"),
        _base_json(ctx, ".tezca-quality/arch-baseline.json"), _cur_json(ctx, ".tezca-quality/arch-baseline.json"))
    res.metrics = {"protectedChanged": touched, "weakenings": weak, "approved": approved}
    snapshot_changes = [p for p in touched if matches_any(p, [SNAPSHOT_GLOB])]
    other = [p for p in touched if p not in snapshot_changes]
    if approved:
        res.status = PASS
        res.note = "policy changes approved by a human: %s" % (", ".join(touched) or "none")
        return res
    for w in weak:
        res.findings.append(Finding("IOS-POLICY-001", "policy weakened: " + w, ".tezca-quality", 0, w))
    for p in other:
        res.findings.append(Finding("IOS-POLICY-001", "protected quality file changed; needs human review", p, 0, "changed " + p))
    for p in snapshot_changes:
        res.findings.append(Finding("IOS-TEST-004", "snapshot reference changed; re-recording needs human approval", p, 0, "changed " + p))
    res.status = FAIL if res.findings else PASS
    res.duration = time.time() - started
    return res
