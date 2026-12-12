#!/usr/bin/env python3
"""Scaffolds (or adapts) an iOS app for the tezca-ios-development architecture.

New project:
    python3 scaffold.py --root ~/dev/Kratos --app-name Kratos --bundle-id com.acme.kratos \
        --mode native --database swiftdata \
        --local-url http://localhost:8080/v1/ --dev-url https://dev.api.acme.com/v1/ --prod-url https://api.acme.com/v1/

Existing Xcode project (adds Packages/ and links AppFeature into the app target):
    python3 scaffold.py --root . --app-name Kratos --existing-project Kratos.xcodeproj --target Kratos ...

KMP consumer:
    python3 scaffold.py ... --mode kmp --kmp-url https://github.com/acme/kratos-sdk-spm --kmp-version 1.4.0 \
        --kmp-product KratosSDK --kmp-module KratosSDK --kmp-bridge nativecoroutines --kmp-result-type ResultState

Run with --dry-run to print the plan without writing anything.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import pbxproj  # noqa: E402

TEMPLATES = Path(__file__).resolve().parent.parent / "assets" / "templates"
DATABASE_DIRS = {"swiftdata": "DatabaseSwiftData", "grdb": "DatabaseGRDB", "coredata": "DatabaseCoreData"}
EXTRAS = {
    "kingfisher": ('.package(url: "https://github.com/onevcat/Kingfisher.git", from: "8.0.0")', "Kingfisher", "Kingfisher"),
    "nuke": ('.package(url: "https://github.com/kean/Nuke.git", from: "12.0.0")', "NukeUI", "Nuke"),
    "lottie": ('.package(url: "https://github.com/airbnb/lottie-spm.git", from: "4.5.0")', "Lottie", "lottie-spm"),
}


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", required=True, help="Folder that contains (or will contain) the .xcodeproj")
    p.add_argument("--app-name", required=True, help="Swift identifier, e.g. Kratos")
    p.add_argument("--display-name", help="Home-screen name (defaults to app name)")
    p.add_argument("--bundle-id", required=True)
    p.add_argument("--min-ios", default="17.0")
    p.add_argument("--team-id", default="")
    p.add_argument("--mode", choices=["native", "kmp"], default="native")
    p.add_argument("--database", choices=["swiftdata", "coredata", "grdb", "none"], help="Local database (default: swiftdata for native, none for kmp)")
    p.add_argument("--networking", choices=["yes", "no"], help="Include the Alamofire Networking module (default: yes for native, no for kmp)")
    p.add_argument("--local-url", default="http://localhost:8080/")
    p.add_argument("--dev-url", default="https://dev.api.example.com/")
    p.add_argument("--prod-url", default="https://api.example.com/")
    p.add_argument("--extras", default="", help="Comma list: " + ",".join(EXTRAS))
    p.add_argument("--kmp-url", help="SPM URL of the SDK's Swift package")
    p.add_argument("--kmp-path", help="Local path of the SDK's Swift package (instead of --kmp-url)")
    p.add_argument("--kmp-version", help="Version for --kmp-url (exact tag)")
    p.add_argument("--kmp-package", help="SPM package identity (defaults to the URL/path's last component)")
    p.add_argument("--kmp-product", help="SPM product name of the SDK")
    p.add_argument("--kmp-module", help="Swift module name to import (defaults to --kmp-product)")
    p.add_argument("--kmp-bridge", choices=["nativecoroutines", "skie"], default="nativecoroutines")
    p.add_argument("--kmp-result-type", default="ResultState", help="Kotlin result wrapper exported to Swift")
    p.add_argument("--kmp-exposes", choices=["usecases", "viewmodels"], default="usecases")
    p.add_argument("--kmp-link", action="append", default=[], metavar="URL|VERSION|PRODUCT[,PRODUCT]",
                   help="Extra SPM products the SDK binary needs but its package forgets to declare, linked into KMPBridge. "
                        "Repeatable. E.g. 'https://github.com/firebase/firebase-ios-sdk.git|12.0.0|FirebaseRemoteConfig'")
    p.add_argument("--existing-project", help="Path to an existing .xcodeproj to adapt instead of creating one")
    p.add_argument("--target", help="App target name in --existing-project (defaults to app name)")
    p.add_argument("--force", action="store_true", help="Overwrite an existing Packages/ folder")
    p.add_argument("--validators", choices=["yes", "no"], default="yes",
                   help="Install the quality validators (add-validators skill): ./quality, rules, hooks, CI (default: yes)")
    p.add_argument("--agent-hooks", default="claude,codex", help="Agent hooks for the validators: claude,codex or none")
    p.add_argument("--git-hooks", action="store_true", help="Also install the opt-in pre-commit/pre-push hooks")
    p.add_argument("--codeowner", default="", help="Owner of the protected quality files in CODEOWNERS, e.g. @AchsDCerrillo")
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args()


def url_for_xcconfig(url: str) -> str:
    # In xcconfig, "//" starts a comment; "$()" breaks it up without changing the value.
    return url.replace("//", "/$()/")


def copy_tree(src: Path, dst: Path, replacements: dict[str, str], dry: bool, written: list[str]) -> None:
    for path in sorted(src.rglob("*")):
        if path.is_dir() or path.name == ".DS_Store":
            continue
        rel = Path(*[replace(part, replacements) for part in path.relative_to(src).parts])
        target = dst / rel
        written.append(str(target))
        if dry:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            target.write_text(replace(path.read_text(), replacements))
        except UnicodeDecodeError:
            shutil.copyfile(path, target)


def replace(text: str, replacements: dict[str, str]) -> str:
    for key, value in replacements.items():
        text = text.replace(key, value)
    return text


def main() -> None:
    a = parse_args()
    root = Path(a.root).expanduser().resolve()
    app = a.app_name
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", app):
        sys.exit(f"--app-name must be a Swift identifier, got '{app}'")
    networking = (a.networking or ("yes" if a.mode == "native" else "no")) == "yes"
    database = a.database or ("swiftdata" if a.mode == "native" else "none")
    if a.mode == "kmp":
        if not (a.kmp_url or a.kmp_path) or not a.kmp_product:
            sys.exit("--mode kmp needs --kmp-url (with --kmp-version) or --kmp-path, plus --kmp-product")
        if a.kmp_url and not a.kmp_version:
            sys.exit("--kmp-url needs --kmp-version")
    kmp_module = a.kmp_module or a.kmp_product
    kmp_package = a.kmp_package or (Path(a.kmp_path).name if a.kmp_path else (a.kmp_url or "").rstrip("/").split("/")[-1].removesuffix(".git"))
    packages_dir = root / "Packages"
    if packages_dir.exists() and not a.force and not a.dry_run:
        sys.exit(f"{packages_dir} already exists. Re-run with --force to overwrite, or use new-feature to extend it.")

    major = a.min_ios.split(".")[0]
    replacements = {
        "__APP_NAME__": app,
        "__DISPLAY_NAME__": a.display_name or app,
        "__BUNDLE_ID__": a.bundle_id,
        "__DEV_URL__": url_for_xcconfig(a.dev_url),
        "__PROD_URL__": url_for_xcconfig(a.prod_url),
        "__SDK_MODULE__": kmp_module or "",
        "__RESULT_TYPE__": a.kmp_result_type,
    }

    # ---- Package.swift --------------------------------------------------------------
    deps, core_targets, appfeature_deps = [], [], []
    if networking:
        deps.append('.package(url: "https://github.com/Alamofire/Alamofire.git", from: "5.10.0")')
        core_targets.append('.target(name: "Networking", dependencies: ["Core", factory, .product(name: "Alamofire", package: "Alamofire")])')
        appfeature_deps.append('"Networking"')
    if database != "none":
        db_deps = ['"Core"', "factory"]
        if database == "grdb":
            deps.append('.package(url: "https://github.com/groue/GRDB.swift.git", from: "7.0.0")')
            db_deps.append('.product(name: "GRDB", package: "GRDB.swift")')
        core_targets.append(f'.target(name: "Database", dependencies: [{", ".join(db_deps)}])')
        appfeature_deps.append('"Database"')
    if a.mode == "kmp":
        if a.kmp_path:
            deps.append(f'.package(path: "{Path(a.kmp_path).expanduser().resolve()}")')
        else:
            deps.append(f'.package(url: "{a.kmp_url}", exact: "{a.kmp_version}")')
        bridge_deps = ['"Core"', f'.product(name: "{a.kmp_product}", package: "{kmp_package}")']
        if a.kmp_bridge == "nativecoroutines":
            deps.append('.package(url: "https://github.com/rickclephas/KMP-NativeCoroutines.git", from: "1.0.0")')
            bridge_deps.append('.product(name: "KMPNativeCoroutinesAsync", package: "KMP-NativeCoroutines")')
            bridge_deps.append('.product(name: "KMPNativeCoroutinesCore", package: "KMP-NativeCoroutines")')
            bridge_deps.append('.product(name: "KMPNativeCoroutinesCombine", package: "KMP-NativeCoroutines")')
        for link in a.kmp_link:
            try:
                url, version, products = link.split("|")
            except ValueError:
                sys.exit(f"--kmp-link must be URL|VERSION|PRODUCT[,PRODUCT], got '{link}'")
            package_id = url.rstrip("/").split("/")[-1].removesuffix(".git")
            deps.append(f'.package(url: "{url}", from: "{version}")')
            bridge_deps += [f'.product(name: "{prod.strip()}", package: "{package_id}")' for prod in products.split(",")]
        core_targets.append(f'.target(name: "KMPBridge", dependencies: [{", ".join(bridge_deps)}])')
        appfeature_deps.append('"KMPBridge"')
    extras = [e.strip() for e in a.extras.split(",") if e.strip()]
    for extra in extras:
        if extra not in EXTRAS:
            sys.exit(f"Unknown extra '{extra}'. Choose from {', '.join(EXTRAS)}")
        decl, product, package = EXTRAS[extra]
        deps.append(decl)
        core_targets.append(f'// {extra}: add `.product(name: "{product}", package: "{package}")` to the targets that need it')

    package_swift = (TEMPLATES / "packages" / "Package.swift.tmpl").read_text()
    package_swift = package_swift.replace("__MIN_IOS_MAJOR__", major)
    package_swift = package_swift.replace("__PACKAGE_DEPENDENCIES__", "".join(f"        {d},\n" for d in deps))
    package_swift = package_swift.replace("__CORE_TARGETS__", "".join(
        f"        {t}\n" if t.startswith("//") else f"        {t},\n" for t in core_targets))
    package_swift = package_swift.replace("__APPFEATURE_DEPENDENCIES__", "".join(f"                {d},\n" for d in appfeature_deps))

    # ---- Write files ----------------------------------------------------------------
    written: list[str] = []
    src_templates = TEMPLATES / "packages" / "Sources"
    if not a.dry_run:
        if packages_dir.exists():
            shutil.rmtree(packages_dir)
        packages_dir.mkdir(parents=True)
        (packages_dir / "Package.swift").write_text(package_swift)
    written.append(str(packages_dir / "Package.swift"))

    for module in ["Core", "DesignSystem", "Navigation", "AppFeature"]:
        copy_tree(src_templates / module, packages_dir / "Sources" / module, replacements, a.dry_run, written)
    if networking:
        copy_tree(src_templates / "Networking", packages_dir / "Sources" / "Networking", replacements, a.dry_run, written)
    if database != "none":
        copy_tree(src_templates / DATABASE_DIRS[database], packages_dir / "Sources" / "Database", replacements, a.dry_run, written)
    if a.mode == "kmp":
        bridge_src = src_templates / "KMPBridge"
        if a.kmp_bridge == "skie":
            bridge_src = TEMPLATES / "kmp-skie" / "KMPBridge"
        copy_tree(bridge_src, packages_dir / "Sources" / "KMPBridge", replacements, a.dry_run, written)
    copy_tree(TEMPLATES / "packages" / "Tests", packages_dir / "Tests", replacements, a.dry_run, written)

    # AppBootstrap imports for the optional modules.
    bootstrap = packages_dir / "Sources" / "AppFeature" / "AppBootstrap.swift"
    if not a.dry_run:
        imports = [m for m, on in [("Database", database != "none"), ("Networking", networking), ("KMPBridge", a.mode == "kmp")] if on]
        text = bootstrap.read_text().replace("// tezca-ios:bootstrap-imports", "\n".join(f"import {m}" for m in imports) + "\n// tezca-ios:bootstrap-imports")
        db_registration = {
            "swiftdata": "container.appDatabase.register { try! AppDatabase(models: AppDatabaseModels.all) }",
            "grdb": "container.appDatabase.register { try! AppDatabase.live(migrations: AppDatabaseModels.migrations) }",
            "coredata": "",
        }.get(database, "")
        if db_registration:
            text = text.replace("// tezca-ios:bootstrap-database", db_registration + "\n        // tezca-ios:bootstrap-database")
        bootstrap.write_text(text)
        if database in ("swiftdata", "grdb"):
            models_file = packages_dir / "Sources" / "AppFeature" / "AppDatabaseModels.swift"
            if database == "swiftdata":
                models_file.write_text(
                    "import Database\nimport SwiftData\n// tezca-ios:feature-imports\n\n"
                    "/// Every feature's SwiftData models. `make-database` appends `<Feature>Models.all`.\n"
                    "enum AppDatabaseModels {\n    static var all: [any PersistentModel.Type] {\n"
                    "        let modules: [[any PersistentModel.Type]] = [\n"
                    "            // tezca-ios:database-models\n        ]\n        return modules.flatMap { $0 }\n    }\n}\n")
            else:
                models_file.write_text(
                    "import Database\n// tezca-ios:feature-imports\n\n"
                    "/// Every feature's GRDB migrations. `make-database` appends `<Feature>Migrations.self`.\n"
                    "enum AppDatabaseModels {\n    static var migrations: [any DatabaseMigrationsProvider.Type] {\n        [\n"
                    "            // tezca-ios:database-migrations\n        ]\n    }\n}\n")
            written.append(str(models_file))

    # ---- Xcode project ----------------------------------------------------------------
    if a.existing_project:
        project = Path(a.existing_project).expanduser()
        if not project.is_absolute():
            project = root / project
        target = a.target or app
        if not a.dry_run:
            changed = pbxproj.link_local_package(project / "project.pbxproj", target)
            print(("Linked" if changed else "Already linked") + f" Packages/AppFeature into target {target}")
        config_dir = root / "Config"
        if not config_dir.exists():
            copy_tree(TEMPLATES / "app" / "Config", config_dir, replacements, a.dry_run, written)
            print("NOTE: Config/*.xcconfig + Info.plist were created. In Xcode, set them as the target's base configurations "
                  "and INFOPLIST_FILE = Config/Info.plist (or merge API_BASE_URL / APP_ENVIRONMENT into your existing setup).")
    else:
        copy_tree(TEMPLATES / "app", root, replacements, a.dry_run, written)
        proj_dir = root / f"{app}.xcodeproj"
        written.append(str(proj_dir / "project.pbxproj"))
        if not a.dry_run:
            proj_dir.mkdir(parents=True, exist_ok=True)
            (proj_dir / "project.pbxproj").write_text(pbxproj.render_project(app, a.min_ios, a.team_id))
            schemes = proj_dir / "xcshareddata" / "xcschemes"
            schemes.mkdir(parents=True, exist_ok=True)
            target_id = pbxproj.oid(app, "target")
            (schemes / f"{app}.xcscheme").write_text(pbxproj.render_scheme(app, target_id, "Debug"))
            (schemes / f"{app}Prod.xcscheme").write_text(pbxproj.render_scheme(app, target_id, "Release"))
            (schemes / f"{app}Local.xcscheme").write_text(pbxproj.render_scheme(
                app, target_id, "Debug", environment={"API_BASE_URL": a.local_url, "APP_ENVIRONMENT": "local"}))
            gitignore = root / ".gitignore"
            if not gitignore.exists():
                gitignore.write_text(".DS_Store\nxcuserdata/\n*.xcuserstate\nDerivedData/\n.build/\n.swiftpm/\nPackages/.build/\n")

    # ---- Config for the other skills ------------------------------------------------------
    config = {
        "appName": app,
        "bundleId": a.bundle_id,
        "minIOS": a.min_ios,
        "mode": a.mode,
        "database": database,
        "networking": networking,
        "packagesPath": "Packages",
        "features": [],
        "extras": extras,
    }
    if a.mode == "kmp":
        config["kmp"] = {
            "package": kmp_package, "product": a.kmp_product, "module": kmp_module,
            "url": a.kmp_url, "path": a.kmp_path, "version": a.kmp_version,
            "bridge": a.kmp_bridge, "resultType": a.kmp_result_type, "exposes": a.kmp_exposes, "links": a.kmp_link,
        }
    if not a.dry_run:
        (root / ".tezca-ios.json").write_text(json.dumps(config, indent=2) + "\n")
    written.append(str(root / ".tezca-ios.json"))

    print(("[dry-run] would write" if a.dry_run else "Wrote") + f" {len(written)} files under {root}")
    for path in written:
        print("  " + str(Path(path).relative_to(root)) if path.startswith(str(root)) else "  " + path)

    # ---- Quality validators: the same installer as the add-validators skill (one set of templates)
    if a.validators == "yes":
        installer = Path(__file__).resolve().parents[2] / "add-validators" / "scripts" / "install_validators.py"
        if not installer.exists():
            print("WARNING: add-validators skill not found next to start-ios; validators not installed. "
                  "Install the whole plugin and run the add-validators skill.")
        elif a.dry_run:
            print(f"[dry-run] would install the quality validators with {installer.relative_to(installer.parents[2])}")
        else:
            cmd = [sys.executable, str(installer), "--root", str(root), "--agent-hooks", a.agent_hooks]
            if a.git_hooks:
                cmd.append("--git-hooks")
            if a.codeowner:
                cmd += ["--codeowner", a.codeowner]
            print("\nInstalling quality validators (add-validators):")
            code = subprocess.call(cmd)
            if code not in (0, 2):
                print(f"WARNING: validator installer exited with {code}; run the add-validators skill to finish.")


if __name__ == "__main__":
    main()
