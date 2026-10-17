#!/usr/bin/env python3
"""Adds a feature module to a tezca-ios project (Packages/Package.swift + sources + wiring).

    python3 add_module.py --root . --name onboarding

Creates:
  Packages/Sources/<Name>Feature/{DI,Navigation,Resources}/...   (feature target)
  Packages/Tests/<Name>FeatureTests/...                            (test target)
  Packages/Sources/Navigation/Routes/<Name>Route.swift             (route enum)
and wires it at the `tezca-ios:` markers in Package.swift, AppRoute.swift and AppFeature.
Idempotent: running it twice for the same name changes nothing.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parent.parent / "assets" / "templates"


def pascal(name: str) -> str:
    parts = re.split(r"[^A-Za-z0-9]+", name)
    out = "".join(p[:1].upper() + p[1:] for p in parts if p)
    if out.endswith("Feature"):
        out = out[: -len("Feature")]
    if not out or not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", out):
        sys.exit(f"Cannot derive a Swift type name from '{name}'")
    return out


def already_present(text: str, block: str) -> bool:
    if "\n" not in block.strip():
        return any(existing.strip() == block.strip() for existing in text.splitlines())
    squash = lambda s: re.sub(r"\s+", "", s)
    return squash(block) in squash(text)


def insert_before(text: str, marker: str, line: str, path: Path) -> str:
    if already_present(text, line):
        return text
    match = re.search(rf"^([ \t]*)//\s*{re.escape(marker)}\s*$", text, re.M)
    if not match:
        sys.exit(f"Marker '// {marker}' not found in {path}. Restore it (see the ios-architecture skill) and retry.")
    indent = match.group(1)
    block = "".join(f"{indent}{l}\n" if l else "\n" for l in line.split("\n"))
    return text[: match.start()] + block + text[match.start():]


def edit(path: Path, fn, dry: bool) -> None:
    text = path.read_text()
    new = fn(text)
    if new != text:
        print(f"  updated {path}")
        if not dry:
            path.write_text(new)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--root", default=".", help="Project root containing .tezca-ios.json")
    p.add_argument("--name", required=True, help="Feature name, e.g. onboarding, user-profile, Payments")
    p.add_argument("--flow-root", choices=["unauthenticated", "authenticated"],
                   help="Make this feature's .root the first screen of that flow (e.g. onboarding → unauthenticated)")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()

    root = Path(a.root).expanduser().resolve()
    config_path = root / ".tezca-ios.json"
    if not config_path.exists():
        sys.exit(f"{config_path} not found. Run the start-ios skill first.")
    config = json.loads(config_path.read_text())
    packages = root / config.get("packagesPath", "Packages")

    name = pascal(a.name)
    lower = name[0].lower() + name[1:]
    module = f"{name}Feature"
    repl = {"__FEATURE__": name, "__feature__": lower, "__MODULE__": module}

    # ---- files --------------------------------------------------------------------
    for src in sorted((TEMPLATES / "feature").rglob("*")):
        if src.is_dir() or src.name == ".DS_Store":
            continue
        rel = str(src.relative_to(TEMPLATES / "feature"))
        for k, v in repl.items():
            rel = rel.replace(k, v)
        dst = packages / rel
        if dst.exists():
            continue
        content = src.read_text()
        for k, v in repl.items():
            content = content.replace(k, v)
        print(f"  created {dst}")
        if not a.dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(content)

    # ---- Package.swift ------------------------------------------------------------------
    deps = ['"Core"', '"DesignSystem"', '"Navigation"', "factory"]
    if config.get("networking"):
        deps.append('"Networking"')
    if config.get("database", "none") != "none":
        deps.append('"Database"')
    if config.get("database") == "grdb":
        deps.append('.product(name: "GRDB", package: "GRDB.swift")')
    if config.get("mode") == "kmp":
        kmp = config["kmp"]
        deps.append('"KMPBridge"')
        deps.append(f'.product(name: "{kmp["product"]}", package: "{kmp["package"]}")')
    target_decl = (
        f'.target(\n    name: "{module}",\n    dependencies: [{", ".join(deps)}],\n'
        f'    resources: [.process("Resources")]\n),'
    )
    test_deps = [f'"{module}"', '"Core"'] + [d for d in deps if d in ('"Networking"', '"Database"') or "GRDB" in d]
    test_decl = f'.testTarget(name: "{module}Tests", dependencies: [{", ".join(test_deps)}]),'

    def patch_package(text: str) -> str:
        if f'name: "{module}"' not in text:
            text = insert_before(text, "tezca-ios:feature-targets", target_decl, packages / "Package.swift")
        text = insert_before(text, "tezca-ios:appfeature-dependencies", f'"{module}",', packages / "Package.swift")
        text = insert_before(text, "tezca-ios:test-targets", test_decl, packages / "Package.swift")
        return text

    edit(packages / "Package.swift", patch_package, a.dry_run)

    # ---- Navigation -----------------------------------------------------------------------
    edit(packages / "Sources/Navigation/AppRoute.swift",
         lambda t: insert_before(t, "tezca-ios:app-routes", f"case {lower}({name}Route)", packages / "Sources/Navigation/AppRoute.swift"),
         a.dry_run)

    # ---- AppFeature wiring -------------------------------------------------------------------
    app_feature = packages / "Sources/AppFeature"

    def add_import(text: str, path: Path) -> str:
        return insert_before(text, "tezca-ios:feature-imports", f"import {module}", path)

    def patch_destinations(text: str) -> str:
        path = app_feature / "AppDestinations.swift"
        text = add_import(text, path)
        text = insert_before(text, "tezca-ios:destinations",
                             f"case let .{lower}(route):\n    {name}Destinations.view(for: route)", path)
        # The `default:` branch only exists so the empty switch compiles; drop it once real cases exist.
        return re.sub(r"\n[ \t]*default:\n[ \t]*EmptyView\(\)\n", "\n", text)

    edit(app_feature / "AppDestinations.swift", patch_destinations, a.dry_run)
    if a.flow_root:
        def patch_roots(text: str) -> str:
            path = app_feature / "AppRoots.swift"
            text = add_import(text, path)
            pattern = rf"(//\s*tezca-ios:root-{a.flow_root}\s*\n)([ \t]*)PlaceholderRootView\(title: \"[^\"]*\"\)"
            new_text, count = re.subn(pattern, rf"\1\2{name}Destinations.view(for: .root)", text)
            if count == 0 and f"{name}Destinations.view(for: .root)" not in text:
                print(f"  ! {a.flow_root} root is no longer a placeholder in {path}; left it unchanged")
            return new_text

        edit(app_feature / "AppRoots.swift", patch_roots, a.dry_run)

    # ---- config ------------------------------------------------------------------------------
    features = config.setdefault("features", [])
    if name not in features:
        features.append(name)
        if not a.dry_run:
            config_path.write_text(json.dumps(config, indent=2) + "\n")
        print(f"  registered {name} in .tezca-ios.json")

    print(f"Feature module {module} ready. Route enum: {name}Route (Navigation), destinations: {name}Destinations.")


if __name__ == "__main__":
    main()
