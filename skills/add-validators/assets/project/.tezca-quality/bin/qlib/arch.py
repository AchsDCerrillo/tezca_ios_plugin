"""Architecture rules (IOS-ARCH-xxx) evaluated over facts extracted with SwiftSyntax.

The Swift extractor in .tezca-quality/arch-extract only parses files and writes facts
(imports, type declarations, references, member accesses). Every decision lives here, in
plain Python, so the rules can be unit-tested without a Swift toolchain.
"""
from __future__ import annotations

import fnmatch
import json
import re
import time
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from .common import (FAIL, NOT_APPLICABLE, PASS, UNAVAILABLE, Context, Finding, StepResult,
                     norm_path, run, sha256_files, which)

UI_MODULES = {"SwiftUI", "UIKit", "AppKit"}
PERSISTENCE_MODULES = {"SwiftData", "CoreData", "GRDB"}
NETWORK_MODULES = {"Alamofire", "Networking"}
VIEWMODEL_FORBIDDEN_TYPE = re.compile(
    r"(Repository|DataSource|Dao|DAO|APIClient|Endpoint|ModelContext|ModelContainer|DatabaseQueue|"
    r"DatabasePool|DatabaseWriter|NSManagedObjectContext|URLSession)$")
STORED_TASK = re.compile(r"(^|[^A-Za-z])(Task\b|AnyCancellable\b)")
DEFAULT_PUBLIC_SUFFIXES = ("Destinations", "Models", "Migrations", "Sync")
DEFAULT_ALLOWED_PRODUCTS = ["FactoryKit", "GRDB", "Kingfisher", "NukeUI", "Lottie"]


class Layout:
    def __init__(self, cfg: dict, exceptions: dict):
        # Normalized so a package at the repository root ("./Sources") classifies like "Packages/Sources".
        self.sources_root = norm_path(cfg.get("sourcesRoot", "Packages/Sources"))
        self.tests_root = norm_path(cfg.get("testsRoot", "Packages/Tests"))
        self.app_sources = [norm_path(p) for p in cfg.get("appSources", []) if norm_path(p)]
        self.suffix = cfg.get("featureSuffix", "Feature")
        self.root_module = cfg.get("compositionRoot", "AppFeature")
        self.infra = set(cfg.get("infrastructureModules", ["Core", "Networking", "Database", "DesignSystem", "Navigation", "KMPBridge"]))
        self.mode = cfg.get("mode", "native")
        self.kmp_module = cfg.get("kmpModule") or ""
        self.kmp_exposes = cfg.get("kmpExposes") or "usecases"
        self.allowed_products = set(cfg.get("allowedFeatureProducts", DEFAULT_ALLOWED_PRODUCTS))
        self.public_facades = set(exceptions.get("publicFacades", []))
        self.exceptions = exceptions.get("exceptions", [])

    def is_feature(self, module: str) -> bool:
        return bool(module) and module.endswith(self.suffix) and module != self.root_module and module != self.suffix

    def classify(self, path: str) -> Tuple[str, str, List[str]]:
        """(module, kind, parts-after-module) where kind is source, test, app or other."""
        for root, kind in ((self.sources_root, "source"), (self.tests_root, "test")):
            if root and path.startswith(root + "/"):
                rest = path[len(root) + 1:].split("/")
                return rest[0], kind, rest[1:]
        for app in self.app_sources:
            if path == app or path.startswith(app + "/"):
                return "App", "app", path[len(app) + 1:].split("/")
        return "", "other", path.split("/")

    def excepted(self, rule: str, path: str, symbol: str = "") -> bool:
        for e in self.exceptions:
            if e.get("rule") != rule:
                continue
            if e.get("path") and not fnmatch.fnmatch(path, e["path"]):
                continue
            if e.get("symbol") and e["symbol"] != symbol:
                continue
            if not e.get("reason") or not e.get("approvedBy"):
                continue  # an exception without a reason and an approver doesn't count
            return True
        return False


def _layer(parts: List[str]) -> str:
    return parts[0] if parts else ""


def _bare_type(t: str) -> str:
    t = t.strip()
    for prefix in ("any ", "some ", "inout ", "@escaping ", "@Sendable "):
        if t.startswith(prefix):
            t = t[len(prefix):]
    t = t.rstrip("?!")
    t = re.sub(r"<.*>$", "", t)
    return t.split(".")[-1].strip("() []")


def _is_viewmodel(t: dict) -> bool:
    return t.get("name", "").endswith("ViewModel") and t.get("kind") in ("class", "struct", "actor", "enum") and not t.get("parent")


def evaluate(facts: dict, package: Optional[dict], layout: Layout, enabled: Set[str]) -> List[Finding]:
    findings: List[Finding] = []

    def add(rule: str, path: str, line: int, message: str, evidence: str, symbol: str = ""):
        if rule not in enabled or layout.excepted(rule, path, symbol):
            return
        findings.append(Finding(rule, message, path, line, evidence))

    files = facts.get("files", [])
    # Types declared in each feature's Data/ layer: nothing above the repository may name them.
    data_types: Dict[str, Set[str]] = {}
    model_types: Set[str] = set()
    for f in files:
        module, kind, parts = layout.classify(f["path"])
        for t in f.get("types", []):
            if kind == "source" and _layer(parts) == "Data" and t.get("kind") != "extension":
                if not t.get("name", "").endswith(DEFAULT_PUBLIC_SUFFIXES):
                    data_types.setdefault(module, set()).add(t["name"])
            if "Model" in t.get("attributes", []):
                model_types.add(t["name"])

    for f in files:
        path = f["path"]
        module, kind, parts = layout.classify(path)
        layer = _layer(parts)
        imports = [(i["module"], i.get("line", 0)) for i in f.get("imports", [])]
        import_names = {m for m, _ in imports}
        is_test = kind == "test"
        viewmodels = [t for t in f.get("types", []) if _is_viewmodel(t)] if kind == "source" else []

        # 001 / 002: module boundaries through imports
        for mod, line in imports:
            if not layout.is_feature(mod) or kind == "other":
                continue
            if kind == "source" and layout.is_feature(module) and mod != module:
                add("IOS-ARCH-001", path, line, "%s imports %s; features never import each other" % (module, mod),
                    "import %s" % mod)
            elif kind == "source" and (module in layout.infra or (module and not layout.is_feature(module) and module != layout.root_module)):
                add("IOS-ARCH-002", path, line, "%s imports feature %s; only %s composes features" % (module, mod, layout.root_module),
                    "import %s" % mod)
            elif kind == "test" and layout.is_feature(mod):
                own = module[: -len("Tests")] if module.endswith("Tests") else module
                own = own[: -len("Snapshot")] if own.endswith("Snapshot") else own
                if layout.is_feature(own) and mod != own:
                    add("IOS-ARCH-001", path, line, "Tests of %s import %s" % (own, mod), "import %s" % mod)

        # 003: domain purity
        if kind == "source" and layout.is_feature(module) and layer == "Domain":
            forbidden = UI_MODULES | PERSISTENCE_MODULES | NETWORK_MODULES | {"Database", "DesignSystem", "Navigation", "Combine"}
            kmp_ok = layout.mode == "kmp" and len(parts) > 1 and parts[1] == "UseCase"
            if layout.kmp_module and not kmp_ok:
                forbidden |= {layout.kmp_module, "KMPBridge"}
            elif not kmp_ok:
                forbidden |= {"KMPBridge"}
            for mod, line in imports:
                if mod in forbidden:
                    add("IOS-ARCH-003", path, line, "Domain code imports %s" % mod, "import %s" % mod)

        # 004: no UI in non-UI infrastructure
        if kind == "source" and module in {"Core", "Networking", "Database", "KMPBridge"}:
            for mod, line in imports:
                if mod in UI_MODULES | {"DesignSystem", "Navigation"}:
                    add("IOS-ARCH-004", path, line, "%s is UI-free but imports %s" % (module, mod), "import %s" % mod)

        # ViewModel rules (005, 006, 007, 016)
        for vm in viewmodels:
            name = vm["name"]
            line = vm.get("line", 0)
            missing = []
            if vm.get("kind") != "class":
                missing.append("class")
            if "final" not in vm.get("modifiers", []):
                missing.append("final")
            if "MainActor" not in vm.get("attributes", []):
                missing.append("@MainActor")
            if "Observable" not in vm.get("attributes", []):
                missing.append("@Observable")
            if missing:
                add("IOS-ARCH-005", path, line, "%s is missing %s" % (name, ", ".join(missing)),
                    "%s missing %s" % (name, ",".join(missing)), name)
            members = [("property", p) for p in vm.get("storedProperties", [])] + \
                      [("init parameter", p) for p in vm.get("initParams", [])]
            for what, p in members:
                bare = _bare_type(p.get("type", ""))
                if bare and VIEWMODEL_FORBIDDEN_TYPE.search(bare) and not bare.endswith("UseCase"):
                    add("IOS-ARCH-006", path, p.get("line", line),
                        "%s %s '%s' has type %s; ViewModels depend only on use cases" % (name, what, p.get("name"), bare),
                        "%s.%s: %s" % (name, p.get("name"), bare), name)
                for attr in p.get("attributes", []):
                    # Factory property wrappers: @Injected(\.notesRepository) var repository (no explicit type)
                    m = re.match(r"(?:Injected|LazyInjected|WeakLazyInjected|InjectedObject|DynamicInjected)\s*\((.*)\)", attr)
                    if m:
                        key = re.findall(r"\.(\w+)", m.group(1))
                        name_ = key[-1] if key else m.group(1)
                        if not name_.endswith("UseCase"):
                            add("IOS-ARCH-006", path, p.get("line", line),
                                "%s injects %s with @%s; ViewModels depend only on use cases" % (name, name_, attr.split("(")[0]),
                                "%s @%s %s" % (name, attr.split("(")[0], name_), name)
                if bare == "Router" or bare == "AppNavigator":
                    add("IOS-ARCH-006", path, p.get("line", line),
                        "%s holds a %s; screens navigate, ViewModels expose state" % (name, bare),
                        "%s.%s: %s" % (name, p.get("name"), bare), name)
                default = p.get("default", "")
                m = re.search(r"Container\.shared\.(\w+)", default or "")
                if m and not m.group(1).endswith("UseCase"):
                    add("IOS-ARCH-006", path, p.get("line", line),
                        "%s resolves %s from the container; inject a use case instead" % (name, m.group(1)),
                        "%s default Container.shared.%s" % (name, m.group(1)), name)
            for p in vm.get("storedProperties", []):
                text = (p.get("type", "") + " " + p.get("initializer", "")).strip()
                if STORED_TASK.search(text):
                    add("IOS-ARCH-007", path, p.get("line", line),
                        "%s stores '%s' (%s); load from .task instead of stored Tasks or sinks" % (name, p.get("name"), text),
                        "%s.%s" % (name, p.get("name")), name)
            forbidden_imports = PERSISTENCE_MODULES | NETWORK_MODULES | {"Database", "KMPBridge"}
            if layout.kmp_module:
                forbidden_imports.add(layout.kmp_module)
            if layout.mode == "kmp" and layout.kmp_exposes == "viewmodels":
                forbidden_imports -= {layout.kmp_module, "KMPBridge"}  # SDK ViewModel adapters
            for mod, mline in imports:
                if mod in forbidden_imports:
                    add("IOS-ARCH-006", path, mline, "%s's file imports %s" % (name, mod), "import %s" % mod, name)
                if mod == "SwiftUI":
                    add("IOS-ARCH-016", path, mline, "%s imports SwiftUI; bindings belong to the screen" % name,
                        "import SwiftUI", name)

        # Container lookups inside ViewModel bodies (not only defaults)
        if viewmodels:
            default_lines = {p.get("line") for vm in viewmodels for p in vm.get("initParams", []) if p.get("default")}
            for acc in f.get("memberAccesses", []):
                m = re.match(r"Container\.shared\.(\w+)", acc.get("expr", ""))
                if m and not m.group(1).endswith("UseCase") and acc.get("line") not in default_lines:
                    add("IOS-ARCH-006", path, acc.get("line", 0),
                        "ViewModel file resolves %s from the container" % m.group(1),
                        "Container.shared.%s" % m.group(1))

        # 008: @unchecked Sendable
        if not is_test:
            for u in f.get("uncheckedSendable", []):
                add("IOS-ARCH-008", path, u.get("line", 0),
                    "%s is @unchecked Sendable" % (u.get("type") or "type"), "%s @unchecked Sendable" % u.get("type", ""),
                    u.get("type", ""))

        # 009: data-layer types above the repository
        if kind == "source" and layout.is_feature(module) and layer in ("Domain", "Presentation", "Navigation"):
            forbidden_names = data_types.get(module, set())
            seen = set()
            for ref in f.get("references", []):
                n = ref.get("name", "")
                if n in forbidden_names and n not in seen:
                    seen.add(n)
                    add("IOS-ARCH-009", path, ref.get("line", 0),
                        "%s layer uses data-layer type %s" % (layer, n), "%s uses %s" % (layer, n), n)

        # 010: SwiftData containment
        if not is_test:
            allowed_sd = (kind == "source" and (module == "Database" or module == layout.root_module or
                                                (layer == "Data" and len(parts) > 1 and parts[1] == "Local")))
            for mod, line in imports:
                if mod == "SwiftData" and not allowed_sd:
                    add("IOS-ARCH-010", path, line, "SwiftData imported outside Data/Local", "import SwiftData")
            for t in f.get("types", []):
                if "Model" in t.get("attributes", []) and kind == "source" and not (
                        module == "Database" or (layer == "Data" and len(parts) > 1 and parts[1] == "Local")):
                    add("IOS-ARCH-010", path, t.get("line", 0), "@Model %s declared outside Data/Local" % t["name"],
                        "@Model %s" % t["name"], t["name"])
                if t.get("name", "").endswith(("Dao", "DAO")) and "SwiftData" in import_names and t.get("kind") != "actor":
                    add("IOS-ARCH-010", path, t.get("line", 0),
                        "SwiftData DAO %s must be a @ModelActor actor" % t["name"], "%s not actor" % t["name"], t["name"])
            if kind == "source" and not allowed_sd and layer != "Data":
                for ref in f.get("references", []):
                    if ref.get("name") in model_types:
                        add("IOS-ARCH-010", path, ref.get("line", 0),
                            "@Model type %s used outside the data layer" % ref["name"], "uses @Model %s" % ref["name"], ref["name"])

        # 011: public surface of feature modules
        if kind == "source" and layout.is_feature(module):
            for d in f.get("publicDecls", []):
                if not d.get("topLevel"):
                    continue
                n = d.get("name", "")
                ok = d.get("kind") != "extension" and (n.endswith(DEFAULT_PUBLIC_SUFFIXES) or n in layout.public_facades
                                                      or ("%s.%s" % (module, n)) in layout.public_facades)
                if not ok:
                    add("IOS-ARCH-011", path, d.get("line", 0),
                        "%s exposes public %s %s" % (module, d.get("kind", "declaration"), n),
                        "public %s %s" % (d.get("kind", ""), n), n)

        # 012: DI registrations location
        if f.get("containerExtensions") and kind == "source" and module != layout.root_module and "DI" not in parts[:-1]:
            for c in f["containerExtensions"]:
                add("IOS-ARCH-012", path, c.get("line", 0), "extension Container outside a DI/ folder", "extension Container")

        # 013 / 014: deprecated navigation and main-queue dispatch
        if not is_test:
            for ref in f.get("references", []):
                if ref.get("name") == "NavigationView":
                    add("IOS-ARCH-013", path, ref.get("line", 0), "NavigationView is not used; use RoutedStack/NavigationStack",
                        "NavigationView")
                    break
            for acc in f.get("memberAccesses", []):
                if acc.get("expr", "").startswith("DispatchQueue.main"):
                    add("IOS-ARCH-014", path, acc.get("line", 0), "DispatchQueue.main in new code; use @MainActor",
                        acc.get("expr", ""))

        # 015: KMP SDK at the edge
        if layout.mode == "kmp" and layout.kmp_module and kind == "source":
            for mod, line in imports:
                if mod != layout.kmp_module:
                    continue
                allowed = module in ("KMPBridge", layout.root_module) or (
                    layout.is_feature(module) and layer in ("Data", "DI")) or (
                    layout.is_feature(module) and layer == "Domain" and len(parts) > 1 and parts[1] == "UseCase")
                if layer == "Presentation" and viewmodels and layout.kmp_exposes == "viewmodels":
                    allowed = True
                if not allowed:
                    add("IOS-ARCH-015", path, line, "%s imported in %s/%s" % (mod, module, layer or "-"), "import %s" % mod)

    if package:
        findings.extend(evaluate_package(package, layout, enabled))
    unique, seen = [], set()
    for f in findings:  # a property and its init parameter often report the same problem
        if f.fingerprint() not in seen:
            seen.add(f.fingerprint())
            unique.append(f)
    return unique


def evaluate_package(package: dict, layout: Layout, enabled: Set[str]) -> List[Finding]:
    """IOS-ARCH-017 over `swift package dump-package` output."""
    out: List[Finding] = []
    if "IOS-ARCH-017" not in enabled:
        return out
    targets = {t.get("name"): t for t in package.get("targets", [])}
    manifest = "%s/Package.swift" % layout.sources_root.rsplit("/", 1)[0] if "/" in layout.sources_root else "Package.swift"
    allowed = set(layout.infra) | layout.allowed_products
    if layout.kmp_module:
        allowed.add(layout.kmp_module)
    for name, t in targets.items():
        if t.get("type") not in (None, "regular"):
            continue
        for dep in _deps(t):
            if layout.is_feature(name) and layout.is_feature(dep) and dep != name:
                msg, ev = "target %s depends on feature %s" % (name, dep), "%s -> %s" % (name, dep)
            elif name in layout.infra and (layout.is_feature(dep) or dep == layout.root_module):
                msg, ev = "infrastructure target %s depends on %s" % (name, dep), "%s -> %s" % (name, dep)
            elif layout.is_feature(name) and dep not in allowed and dep not in targets and dep != layout.root_module:
                msg, ev = "feature %s depends on product %s, which isn't in allowedFeatureProducts" % (name, dep), "%s -> %s" % (name, dep)
            else:
                continue
            if not layout.excepted("IOS-ARCH-017", manifest, ev):
                out.append(Finding("IOS-ARCH-017", msg, manifest, 0, ev))
    return out


def _deps(target: dict) -> List[str]:
    names = []
    for d in target.get("dependencies", []):
        for key in ("byName", "target", "product"):
            if key in d and d[key]:
                names.append(d[key][0])
                break
    return names


def apply_baseline(findings: List[Finding], baseline: dict) -> None:
    known = {e.get("fingerprint") for e in baseline.get("findings", [])}
    for f in findings:
        if f.fingerprint() in known:
            f.baselined = True


def baseline_document(findings: List[Finding]) -> dict:
    return {
        "schemaVersion": 1,
        "note": "Known architecture findings that existed before the validators were installed. They are reported but don't fail; anything new does. Shrink this list with a remediation plan; growing it is a policy change (IOS-POLICY-001).",
        "findings": sorted(({"fingerprint": f.fingerprint(), "ruleId": f.rule_id, "path": f.path} for f in findings),
                           key=lambda e: e["fingerprint"]),
    }


# ---------------------------------------------------------------- orchestration

def swift_files(ctx: Context) -> List[str]:
    out = []
    roots = [ctx.layout("sourcesRoot", "Packages/Sources"), ctx.layout("testsRoot", "Packages/Tests")] + list(ctx.layout("appSources", []) or [])
    for r in roots:
        base = ctx.root / r
        if base.is_dir():
            for p in base.rglob("*.swift"):
                rel = p.relative_to(ctx.root).as_posix()
                if "/.build/" not in rel and "/checkouts/" not in rel:
                    out.append(rel)
    return sorted(set(out))


def _extractor(ctx: Context) -> Tuple[Optional[Path], str]:
    pkg = ctx.root / ".tezca-quality" / "arch-extract"
    if not which("swift"):
        return None, "swift toolchain not found (the architecture extractor is a SwiftSyntax tool)"
    sources = [p.relative_to(ctx.root).as_posix() for p in pkg.rglob("*") if p.is_file() and ".build" not in p.parts]
    stamp_key = sha256_files(ctx.root, sources) + ":" + run(["swift", "--version"], ctx.root).stdout.strip()
    binary = pkg / ".build" / "release" / "tezca-arch-extract"
    stamp = pkg / ".build" / "tezca-stamp"
    if binary.exists() and stamp.exists() and stamp.read_text() == stamp_key:
        return binary, ""
    cp = run(["swift", "build", "-c", "release", "--package-path", str(pkg)], ctx.root, timeout=1800)
    if cp.returncode != 0 or not binary.exists():
        return None, "could not build the SwiftSyntax extractor: " + (cp.stderr or cp.stdout)[-1500:]
    stamp.write_text(stamp_key)
    return binary, ""


def run_architecture(ctx: Context, update_baseline: bool = False) -> StepResult:
    started = time.time()
    res = StepResult("architecture", tool="tezca-arch-extract (SwiftSyntax %s)" % (ctx.config.get("toolchain", {}).get("swiftSyntax", "?")),
                     scope="full graph; new findings block")
    if not ctx.layout("mappingConfirmed", True):
        res.status = NOT_APPLICABLE
        res.note = "Module mapping not confirmed yet (.tezca-quality/config.json layout.mappingConfirmed=false). Confirm it with add-validators before architecture rules are enforced."
        res.duration = time.time() - started
        return res
    files = swift_files(ctx)
    if not files:
        res.status = NOT_APPLICABLE
        res.note = "no Swift sources under the configured roots"
        return res
    binary, err = _extractor(ctx)
    if not binary:
        res.status = UNAVAILABLE
        res.note = err
        res.duration = time.time() - started
        return res
    ctx.reports.mkdir(parents=True, exist_ok=True)
    facts_path = ctx.reports / "architecture-facts.json"
    cp = run([str(binary), "--root", str(ctx.root), "--output", str(facts_path)] + files, ctx.root, timeout=900)
    if cp.returncode != 0:
        res.status = UNAVAILABLE
        res.note = "extractor failed: " + (cp.stderr or cp.stdout)[-1500:]
        return res
    facts = json.loads(facts_path.read_text())
    package = None
    pkg_dir = ctx.root / ctx.layout("packagesPath", "Packages")
    if (pkg_dir / "Package.swift").exists():
        dp = run(["swift", "package", "dump-package", "--package-path", str(pkg_dir)], ctx.root, timeout=600)
        if dp.returncode == 0:
            package = json.loads(dp.stdout)
        elif ctx.rule_enabled("IOS-ARCH-017"):
            # An enabled rule that can't be evaluated is UNAVAILABLE, never a silent pass.
            res.status = UNAVAILABLE
            res.note = "swift package dump-package failed, so IOS-ARCH-017 can't be checked: " + dp.stderr[-500:]
            res.duration = time.time() - started
            return res
    layout = Layout(ctx.config.get("layout", {}), ctx.exceptions)
    enabled = {r["id"] for r in ctx.rules.get("rules", []) if r.get("enabled", True) and r.get("verifiable")}
    findings = evaluate(facts, package, layout, enabled)
    if update_baseline:
        (ctx.root / ".tezca-quality" / "arch-baseline.json").write_text(json.dumps(baseline_document(findings), indent=2) + "\n")
        res.note = "baseline rewritten with %d findings; this is a policy change and needs human review" % len(findings)
    apply_baseline(findings, ctx.baseline)
    res.findings = findings
    new = [f for f in findings if not f.baselined]
    res.metrics = {"files": len(files), "findings": len(findings), "new": len(new), "baselined": len(findings) - len(new)}
    res.status = FAIL if new else PASS
    res.artifacts = [str(facts_path.relative_to(ctx.root))]
    res.duration = time.time() - started
    return res
