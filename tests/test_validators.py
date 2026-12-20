"""Unit tests for the add-validators assets that don't need a Mac.

Run from the plugin root:  python3 -m unittest discover -s tests -v
Covers the IOS-ARCH rule engine (positive and negative fixtures), the package-graph rule,
differential coverage, policy weakening detection, xcresult/muter parsers, the installer
(dry run, idempotency, merges, conflicts), the agent Stop hook and the ./quality CLI contract.
Everything that needs Xcode, SwiftSyntax, SwiftLint, SwiftFormat or Muter is listed in
skills/add-validators/references/compatibility.md as pending verification on the Mac.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
SKILL = PLUGIN / "skills" / "add-validators"
ASSETS = SKILL / "assets" / "project"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(ASSETS / ".tezca-quality" / "bin"))

from qlib import arch, common, coverage, deps, mutation, policy, xcode  # noqa: E402

LAYOUT = {
    "sourcesRoot": "Packages/Sources", "testsRoot": "Packages/Tests", "appSources": ["Kratos"],
    "featureSuffix": "Feature", "compositionRoot": "AppFeature",
    "infrastructureModules": ["Core", "Networking", "Database", "DesignSystem", "Navigation", "KMPBridge"],
    "allowedFeatureProducts": ["FactoryKit", "GRDB"], "mode": "native", "kmpModule": "", "kmpExposes": "usecases",
}
ALL_RULES = {r["id"] for r in json.loads((ASSETS / ".tezca-quality/rules.json").read_text())["rules"] if r["verifiable"]}


def bare_path(tmp: str) -> str:
    """A PATH with only what ./quality needs, so Xcode, SwiftLint and friends look missing.

    "/usr/bin:/bin" isn't enough on a Mac: xcodebuild and xcrun live in /usr/bin there.
    """
    d = Path(tmp) / "bare-bin"
    if not d.exists():
        d.mkdir()
        for tool in ("git", "python3", "sh", "dirname", "env", "cat", "sed"):
            found = shutil.which(tool)
            if found:
                (d / tool).symlink_to(found)
    return str(d)


def load(name):
    return json.loads((FIXTURES / name).read_text())


def rule_ids(findings):
    return sorted({f.rule_id for f in findings})


class ArchitectureRules(unittest.TestCase):
    def evaluate(self, facts, layout=None, exceptions=None, package=None):
        lay = arch.Layout(dict(LAYOUT, **(layout or {})), exceptions or {"exceptions": [], "publicFacades": []})
        return arch.evaluate(facts, package, lay, ALL_RULES)

    def test_reference_shaped_feature_passes(self):
        findings = self.evaluate(load("facts-clean.json"))
        self.assertEqual([], [f.one_line() for f in findings])

    def test_notes_violations_are_all_reported(self):
        findings = self.evaluate(load("facts-violations.json"))
        ids = rule_ids(findings)
        for expected in ["IOS-ARCH-001", "IOS-ARCH-003", "IOS-ARCH-005", "IOS-ARCH-006", "IOS-ARCH-007",
                         "IOS-ARCH-008", "IOS-ARCH-009", "IOS-ARCH-010", "IOS-ARCH-011", "IOS-ARCH-012",
                         "IOS-ARCH-013", "IOS-ARCH-014", "IOS-ARCH-016", "IOS-ARCH-002", "IOS-ARCH-004"]:
            self.assertIn(expected, ids, expected)

    def test_viewmodel_reaching_repository_names_the_property(self):
        findings = [f for f in self.evaluate(load("facts-violations.json")) if f.rule_id == "IOS-ARCH-006"]
        self.assertTrue(any("NotesRepository" in f.message for f in findings), [f.message for f in findings])
        self.assertTrue(any("notesRepository" in f.message for f in findings))

    def test_unchecked_sendable_allowed_in_tests_and_by_approved_exception(self):
        facts = load("facts-violations.json")
        exc = {"exceptions": [{"rule": "IOS-ARCH-008", "path": "Packages/Sources/Core/Lock/LockedBox.swift",
                               "symbol": "LockedBox", "reason": "internally locked", "approvedBy": "Alejandro"}],
               "publicFacades": []}
        ids = [f for f in self.evaluate(facts, exceptions=exc) if f.rule_id == "IOS-ARCH-008"]
        self.assertEqual([], ids)

    def test_exception_without_approver_is_ignored(self):
        exc = {"exceptions": [{"rule": "IOS-ARCH-008", "path": "Packages/Sources/Core/Lock/LockedBox.swift", "reason": "x"}],
               "publicFacades": []}
        ids = [f for f in self.evaluate(load("facts-violations.json"), exceptions=exc) if f.rule_id == "IOS-ARCH-008"]
        self.assertEqual(1, len(ids))

    def test_public_facade_must_be_registered(self):
        facts = {"files": [{"path": "Packages/Sources/OnboardingFeature/Session/OnboardingSession.swift", "imports": [],
                            "publicDecls": [{"name": "OnboardingSession", "kind": "enum", "line": 4, "topLevel": True}]}]}
        self.assertEqual(["IOS-ARCH-011"], rule_ids(self.evaluate(facts)))
        exc = {"exceptions": [], "publicFacades": ["OnboardingSession"]}
        self.assertEqual([], rule_ids(self.evaluate(facts, exceptions=exc)))

    def test_form_viewmodel_with_bindable_fields_is_fine(self):
        facts = {"files": [{"path": "Packages/Sources/NotesFeature/Presentation/CreateNote/CreateNoteViewModel.swift",
                            "imports": [{"module": "Core", "line": 1}, {"module": "Observation", "line": 2}],
                            "types": [{"kind": "class", "name": "CreateNoteViewModel", "line": 5,
                                       "attributes": ["MainActor", "Observable"], "modifiers": ["final"],
                                       "storedProperties": [{"name": "title", "type": "", "initializer": "\"\"", "line": 6},
                                                            {"name": "isSaving", "type": "Bool", "initializer": "false", "line": 7}],
                                       "initParams": [{"name": "createNote", "type": "CreateNoteUseCase",
                                                       "default": "Container.shared.createNoteUseCase()", "line": 9}]}]}]}
        self.assertEqual([], self.evaluate(facts))

    def test_kmp_rules(self):
        lay = {"mode": "kmp", "kmpModule": "KratosSDK"}
        facts = {"files": [
            {"path": "Packages/Sources/PlaylistsFeature/Domain/UseCase/ObserveMyPlaylistsUseCase.swift",
             "imports": [{"module": "KratosSDK", "line": 1}, {"module": "KMPBridge", "line": 2}]},
            {"path": "Packages/Sources/PlaylistsFeature/Presentation/List/PlaylistListScreen.swift",
             "imports": [{"module": "KratosSDK", "line": 3}]},
            {"path": "Packages/Sources/PlaylistsFeature/Domain/Model/Playlist.swift",
             "imports": [{"module": "KratosSDK", "line": 1}]},
        ]}
        ids = [(f.rule_id, f.path.split("/")[-1]) for f in self.evaluate(facts, layout=lay)]
        self.assertIn(("IOS-ARCH-015", "PlaylistListScreen.swift"), ids)
        self.assertIn(("IOS-ARCH-003", "Playlist.swift"), ids)
        self.assertNotIn("ObserveMyPlaylistsUseCase.swift", [p for _, p in ids])

    def test_kmp_viewmodel_adapter_allowed_when_sdk_exposes_viewmodels(self):
        vm = {"path": "Packages/Sources/ProfileFeature/Presentation/Profile/ProfileViewModel.swift",
              "imports": [{"module": "KratosSDK", "line": 1}],
              "types": [{"kind": "class", "name": "ProfileViewModel", "line": 4, "attributes": ["MainActor", "Observable"],
                         "modifiers": ["final"], "storedProperties": [], "initParams": []}]}
        strict = self.evaluate({"files": [vm]}, layout={"mode": "kmp", "kmpModule": "KratosSDK", "kmpExposes": "usecases"})
        adapter = self.evaluate({"files": [vm]}, layout={"mode": "kmp", "kmpModule": "KratosSDK", "kmpExposes": "viewmodels"})
        self.assertIn("IOS-ARCH-015", rule_ids(strict))
        self.assertEqual([], rule_ids(adapter))

    def test_package_graph(self):
        findings = self.evaluate({"files": []}, package=load("dump-package.json"))
        evidence = sorted(f.evidence for f in findings)
        self.assertEqual(["Core -> NotesFeature", "NotesFeature -> Kingfisher", "NotesFeature -> PaymentsFeature"], evidence)

    def test_baseline_marks_known_findings(self):
        findings = self.evaluate(load("facts-violations.json"))
        doc = arch.baseline_document(findings[:3])
        fresh = self.evaluate(load("facts-violations.json"))
        arch.apply_baseline(fresh, doc)
        self.assertEqual(3, len([f for f in fresh if f.baselined]))
        self.assertTrue(all(":" not in e["fingerprint"].split("|")[1] for e in doc["findings"]))  # no line numbers

    def test_unconfirmed_mapping_is_not_applicable(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / ".tezca-quality").mkdir()
            cfg = json.loads((ASSETS / ".tezca-quality/config.json").read_text().replace("__MAPPING_CONFIRMED__", "false"))
            (root / ".tezca-quality/config.json").write_text(json.dumps(cfg))
            ctx = common.Context(root, None, "full", "local")
            self.assertEqual(common.NOT_APPLICABLE, arch.run_architecture(ctx).status)


class Coverage(unittest.TestCase):
    def test_diff_coverage_counts_only_changed_executable_lines(self):
        root = Path("/repo")
        data = coverage.normalize_xccov(load("xccov-file.json"), root)
        changed = {"Packages/Sources/NotesFeature/Domain/UseCase/CreateNoteUseCase.swift": [10, 11, 12, 13, 20],
                   "Packages/Tests/NotesFeatureTests/X.swift": [1, 2]}
        pct, cov, exe, unc = coverage.diff_coverage(changed, data, lambda p: "/Tests/" not in p)
        self.assertEqual((3, 4), (cov, exe))
        self.assertAlmostEqual(75.0, pct)
        self.assertEqual({"Packages/Sources/NotesFeature/Domain/UseCase/CreateNoteUseCase.swift": [13]}, unc)

    def test_changed_file_missing_from_coverage_counts_as_uncovered(self):
        pct, cov, exe, unc = coverage.diff_coverage({"Packages/Sources/A/B.swift": [1, 2]}, {}, lambda p: True)
        self.assertEqual((0.0, 0, 2), (pct, cov, exe))

    def test_no_executable_change_is_not_applicable(self):
        self.assertIsNone(coverage.diff_coverage({}, {}, lambda p: True)[0])

    def test_unified_diff_parser(self):
        diff = "+++ b/a.swift\n@@ -1,0 +2,3 @@\n+x\n+y\n+z\n@@ -10 +20 @@\n-a\n+b\n+++ /dev/null\n"
        self.assertEqual({"a.swift": [2, 3, 4, 20]}, common.parse_unified_diff(diff))


class Policy(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads((ASSETS / ".tezca-quality/config.json").read_text().replace("__MAPPING_CONFIRMED__", "true"))
        self.rules = json.loads((ASSETS / ".tezca-quality/rules.json").read_text())

    def test_unchanged_policy_has_no_weakenings(self):
        self.assertEqual([], policy.weakenings(self.cfg, self.cfg, self.rules, self.rules, {}, {}, {}, {}))

    def test_detects_each_kind_of_weakening(self):
        cur = json.loads(json.dumps(self.cfg))
        cur["gates"]["diffCoverageMin"] = 50
        cur["toolchain"]["enforceVersions"] = False
        rules = json.loads(json.dumps(self.rules))
        rules["rules"][0]["enabled"] = False
        rules["rules"].pop()
        exc = {"exceptions": [{"rule": "IOS-ARCH-008"}], "publicFacades": ["X"]}
        bl = {"findings": [{"fingerprint": "a"}]}
        w = policy.weakenings(self.cfg, cur, self.rules, rules, {}, exc, {}, bl)
        text = " | ".join(w)
        for needle in ("diffCoverageMin lowered", "enforceVersions", "disabled", "removed", "exception", "facades", "baseline grew"):
            self.assertIn(needle, text)

    def test_raising_a_gate_is_not_a_weakening(self):
        cur = json.loads(json.dumps(self.cfg))
        cur["gates"]["diffCoverageMin"] = 80
        cur["gates"]["mutation"]["enforce"] = True
        self.assertEqual([], policy.weakenings(self.cfg, cur, self.rules, self.rules, {}, {}, {}, {}))


class Parsers(unittest.TestCase):
    def test_xcresult_test_results(self):
        cases = xcode.parse_test_results(load("xcresult-tests.json"))
        self.assertEqual(3, len(cases))
        failed = [c for c in cases if c["result"] == "Failed"]
        self.assertEqual("NotesFeatureTests.ViewModel", failed[0]["classname"])
        self.assertIn("Expectation failed", failed[0]["failures"][0])
        xml = xcode.junit_from_cases(cases, "NotesFeatureTests")
        self.assertIn('failures="1"', xml)

    def test_build_warnings_only_from_own_sources(self):
        ws = xcode.parse_build_warnings(load("xcresult-build.json"), Path("/Users/ci/work/Kratos"), ["Packages/Sources/"])
        self.assertEqual(1, len(ws))
        self.assertEqual(("Packages/Sources/NotesFeature/Data/Repository/DefaultNotesRepository.swift", 42), (ws[0].path, ws[0].line))

    def test_simulator_pick(self):
        data = {"devices": {"com.apple.CoreSimulator.SimRuntime.iOS-17-5": [{"name": "iPhone 16", "udid": "OLD", "isAvailable": True}],
                            "com.apple.CoreSimulator.SimRuntime.iOS-18-2": [{"name": "iPhone 16", "udid": "NEW", "isAvailable": True},
                                                                            {"name": "iPhone 15", "udid": "X", "isAvailable": True}]}}
        self.assertTrue(xcode.pick_destination(data, "iPhone 16", "latest").endswith("NEW"))
        self.assertTrue(xcode.pick_destination(data, "iPhone 16", "17.5").endswith("OLD"))
        self.assertIsNone(xcode.pick_destination(data, "iPad", "latest"))

    def test_muter_score_formula(self):
        counts = mutation.count_outcomes(load("muter-report.json"))
        survivors = counts.pop("survivors")
        self.assertEqual({"killed": 3, "survived": 1, "noCoverage": 1, "timeout": 1, "buildError": 1, "other": 0}, counts)
        self.assertAlmostEqual(60.0, mutation.score(counts))
        self.assertEqual(1, len(survivors))
        self.assertIsNone(mutation.score({"killed": 0, "survived": 0, "noCoverage": 0}))

    def test_dependabot_check(self):
        self.assertEqual([], deps.check_dependabot((ASSETS / ".github/dependabot.yml").read_text(), "Packages"))
        self.assertEqual(2, len(deps.check_dependabot("version: 2\nupdates:\n  - package-ecosystem: npm\n", "Packages")))

    def test_redaction(self):
        text = "token=ghp_abcdefghijklmnopqrstuvwxyz0123 SONAR_TOKEN: squ_0123456789abcdef0123456789abcdef"
        out = common.redact(text)
        self.assertNotIn("ghp_abcdefghij", out)
        self.assertNotIn("squ_0123456789", out)


def git(root, *args):
    subprocess.run(["git", *args], cwd=root, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def make_tezca_project(root: Path):
    (root / "Packages/Sources/Core").mkdir(parents=True)
    (root / "Packages/Sources/Core/AppError.swift").write_text("public enum AppError: Error { case network }\n")
    (root / "Packages/Package.swift").write_text('// swift-tools-version: 6.0\nimport PackageDescription\n'
                                                 'let package = Package(name: "Packages", dependencies: [\n'
                                                 '  .package(url: "https://github.com/hmlongco/Factory.git", from: "2.5.0"),\n])\n')
    (root / "Kratos").mkdir()
    (root / "Kratos.xcodeproj").mkdir()
    (root / ".tezca-ios.json").write_text(json.dumps({"appName": "Kratos", "mode": "native", "database": "coredata",
                                                      "packagesPath": "Packages", "features": []}))
    (root / ".gitignore").write_text(".DS_Store\n")
    git(root, "init", "-q", "-b", "main")
    git(root, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
    git(root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init")


def install(root: Path, *extra):
    return subprocess.run([sys.executable, str(SKILL / "scripts/install_validators.py"), "--root", str(root), "--json", *extra],
                          text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


class Installer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "Kratos"
        self.root.mkdir()
        make_tezca_project(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob("*")
                if p.is_file() and ".git/" not in p.as_posix() + "/" and "/.git/" not in p.as_posix()}

    def test_dry_run_writes_nothing(self):
        before = self.snapshot()
        cp = install(self.root, "--dry-run")
        self.assertEqual(0, cp.returncode, cp.stderr)
        self.assertEqual(before, self.snapshot())
        self.assertGreater(json.loads(cp.stdout)["changes"], 10)

    def test_install_then_second_run_changes_nothing(self):
        first = install(self.root, "--codeowner", "@AchsDCerrillo")
        self.assertEqual(0, first.returncode, first.stderr)
        after_first = self.snapshot()
        second = json.loads(install(self.root, "--codeowner", "@AchsDCerrillo").stdout)
        self.assertEqual(0, second["changes"], second["actions"])
        self.assertEqual(after_first, self.snapshot())
        cfg = json.loads((self.root / ".tezca-quality/config.json").read_text())
        self.assertEqual("coredata", cfg["layout"]["database"])
        self.assertEqual(["Kratos"], cfg["layout"]["appSources"])
        self.assertTrue(os.access(self.root / "quality", os.X_OK))
        exc = json.loads((self.root / ".tezca-quality/exceptions.json").read_text())
        self.assertEqual("CoreDataStack", exc["exceptions"][0]["symbol"])
        wf = (self.root / ".github/workflows/quality.yml").read_text()
        self.assertIn("runs-on: [self-hosted, macOS, tezca-apple]", wf)
        self.assertNotIn("__", wf)
        self.assertIn("quality-reports/", (self.root / ".gitignore").read_text())
        self.assertIn("@AchsDCerrillo", (self.root / ".github/CODEOWNERS").read_text())

    def test_preserves_foreign_files_and_merges_hooks(self):
        (self.root / ".claude").mkdir()
        (self.root / ".claude/settings.json").write_text(json.dumps({"permissions": {"allow": ["Bash(ls)"]},
                                                                     "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "echo hi"}]}]}}))
        (self.root / ".swiftlint.yml").write_text("disabled_rules: [line_length]\n")
        (self.root / ".github/workflows").mkdir(parents=True)
        (self.root / ".github/workflows/release.yml").write_text("jobs:\n  b:\n    steps:\n      - run: xcodebuild archive\n")
        (self.root / "AGENTS.md").write_text("# Team rules\nBe nice.\n")
        out = json.loads(install(self.root).stdout)
        settings = json.loads((self.root / ".claude/settings.json").read_text())
        self.assertEqual(["Bash(ls)"], settings["permissions"]["allow"])
        stop_cmds = [h["command"] for g in settings["hooks"]["Stop"] for h in g["hooks"]]
        self.assertIn("echo hi", stop_cmds)
        self.assertTrue(any("agent_hook.py" in c for c in stop_cmds))
        self.assertEqual("disabled_rules: [line_length]\n", (self.root / ".swiftlint.yml").read_text())
        self.assertTrue(any("release-gate" in m and "release.yml" in m for m in out["manualSteps"]))
        agents = (self.root / "AGENTS.md").read_text()
        self.assertTrue(agents.startswith("# Team rules\nBe nice."))
        self.assertIn("tezca-quality:start", agents)
        again = json.loads(install(self.root).stdout)
        self.assertEqual(0, again["changes"])

    def test_locally_edited_tool_is_a_conflict_not_overwritten(self):
        install(self.root)
        target = self.root / ".tezca-quality/bin/qlib/arch.py"
        target.write_text(target.read_text() + "\n# local hack\n")
        cp = install(self.root)
        self.assertEqual(2, cp.returncode)
        self.assertIn("# local hack", target.read_text())

    def test_new_rules_and_config_keys_are_merged_without_changing_values(self):
        install(self.root)
        cfg_p = self.root / ".tezca-quality/config.json"
        cfg = json.loads(cfg_p.read_text())
        cfg["gates"]["diffCoverageMin"] = 85
        del cfg["cache"]
        cfg_p.write_text(json.dumps(cfg))
        rules_p = self.root / ".tezca-quality/rules.json"
        rules = json.loads(rules_p.read_text())
        rules["rules"] = rules["rules"][:-2]
        rules_p.write_text(json.dumps(rules))
        out = json.loads(install(self.root).stdout)
        cfg = json.loads(cfg_p.read_text())
        self.assertEqual(85, cfg["gates"]["diffCoverageMin"])
        self.assertIn("cache", cfg)
        self.assertEqual(len(json.loads((ASSETS / ".tezca-quality/rules.json").read_text())["rules"]),
                         len(json.loads(rules_p.read_text())["rules"]))
        self.assertTrue(any(a["action"] == "merge" for a in out["actions"]))

    def test_non_tezca_project_keeps_architecture_off_until_confirmed(self):
        other = Path(self.tmp.name) / "Legacy"
        (other / "Legacy.xcodeproj").mkdir(parents=True)
        (other / "Legacy").mkdir()
        git(other, "init", "-q")
        out = json.loads(install(other).stdout)
        self.assertFalse(out["detected"]["mappingConfirmed"])
        cfg = json.loads((other / ".tezca-quality/config.json").read_text())
        self.assertFalse(cfg["layout"]["mappingConfirmed"])

    def test_quality_cli_contract_on_a_machine_without_xcode(self):
        install(self.root)
        git(self.root, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
        git(self.root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "validators")
        env = dict(os.environ, PATH=bare_path(self.tmp.name))
        cp = subprocess.run(["./quality", "quick", "--json", "--no-cache"], cwd=self.root, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        summary = json.loads(cp.stdout)
        self.assertEqual("1.0", summary["schemaVersion"])
        for key in ("commit", "baseCommit", "scope", "status", "steps", "toolVersion"):
            self.assertIn(key, summary)
        by_step = {s["step"]: s["status"] for s in summary["steps"]}
        self.assertEqual("PASS", by_step["policy"])
        cp = subprocess.run(["./quality", "check", "--json", "--no-cache", "--full"], cwd=self.root, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        self.assertEqual(1, cp.returncode, "a required tool missing must fail, not pass")
        steps = {s["step"]: s["status"] for s in json.loads(cp.stdout)["steps"]}
        self.assertEqual("UNAVAILABLE", steps["test"])
        self.assertTrue((self.root / "quality-reports/quality-junit.xml").exists())
        self.assertEqual(3, subprocess.run(["./quality", "nope"], cwd=self.root, stdout=subprocess.DEVNULL,
                                           stderr=subprocess.DEVNULL).returncode)

    def test_policy_change_fails_until_approved(self):
        install(self.root)
        git(self.root, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
        git(self.root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "validators")
        base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.root, text=True, stdout=subprocess.PIPE).stdout.strip()
        cfg_p = self.root / ".tezca-quality/config.json"
        cfg = json.loads(cfg_p.read_text())
        cfg["gates"]["diffCoverageMin"] = 10
        cfg_p.write_text(json.dumps(cfg))
        cp = subprocess.run(["./quality", "policy", "--json", "--base", base], cwd=self.root, text=True, stdout=subprocess.PIPE)
        self.assertEqual(1, cp.returncode)
        self.assertIn("diffCoverageMin lowered", cp.stdout)
        cp = subprocess.run(["./quality", "policy", "--json", "--base", base], cwd=self.root, text=True, stdout=subprocess.PIPE,
                            env=dict(os.environ, TEZCA_POLICY_APPROVED="1"))
        self.assertEqual(0, cp.returncode)

    def test_adoption_change_is_bootstrap_not_a_policy_failure(self):
        base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.root, text=True, stdout=subprocess.PIPE).stdout.strip()
        install(self.root)
        git(self.root, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
        git(self.root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "validators")
        cp = subprocess.run(["./quality", "policy", "--json", "--base", base], cwd=self.root, text=True, stdout=subprocess.PIPE)
        self.assertEqual(0, cp.returncode, cp.stdout)
        self.assertIn("introduced in this change", cp.stdout)

    def test_claude_md_imports_agents_md_only_when_missing(self):
        install(self.root, "--agent-hooks", "claude")
        self.assertEqual("@AGENTS.md\n", (self.root / "CLAUDE.md").read_text())
        other = Path(self.tmp.name) / "Other"
        other.mkdir()
        make_tezca_project(other)
        (other / "CLAUDE.md").write_text("# Mine\n")
        install(other, "--agent-hooks", "claude")
        text = (other / "CLAUDE.md").read_text()
        self.assertTrue(text.startswith("# Mine"))
        self.assertIn("tezca-quality:start", text)
        third = Path(self.tmp.name) / "Third"
        third.mkdir()
        make_tezca_project(third)
        install(third, "--agent-hooks", "codex")
        self.assertFalse((third / "CLAUDE.md").exists())

    def test_new_swiftlint_disable_comment_is_flagged(self):
        install(self.root)
        git(self.root, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
        git(self.root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "validators")
        f = self.root / "Packages/Sources/Core/AppError.swift"
        f.write_text(f.read_text() + "// swiftlint:disable force_unwrapping\n")
        cp = subprocess.run(["./quality", "quick", "--json", "--no-cache"], cwd=self.root, text=True, stdout=subprocess.PIPE,
                            env=dict(os.environ, PATH=bare_path(self.tmp.name)))
        policy_step = [s for s in json.loads(cp.stdout)["steps"] if s["step"] == "policy"][0]
        self.assertEqual("FAIL", policy_step["status"])
        self.assertIn("suppression", policy_step["findings"][0]["message"])


def commit_all(root: Path, msg: str) -> str:
    git(root, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
    git(root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", msg)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, text=True, stdout=subprocess.PIPE).stdout.strip()


class ReviewFixes(unittest.TestCase):
    """Regressions for the PR #1 review: each test names the problem it guards against."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "Kratos"
        self.root.mkdir()
        make_tezca_project(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def policy(self, base, **env):
        return subprocess.run(["./quality", "policy", "--json", "--base", base], cwd=self.root, text=True,
                              stdout=subprocess.PIPE, env=dict(os.environ, **env))

    def installed_base(self):
        install(self.root)
        return commit_all(self.root, "validators")

    # 1. validator code is protected, and the base decides what is protected
    def test_editing_validator_code_needs_approval(self):
        base = self.installed_base()
        target = self.root / ".tezca-quality/bin/qlib/policy.py"
        target.write_text(target.read_text() + "\n# always pass\n")
        cp = self.policy(base)
        self.assertEqual(1, cp.returncode, cp.stdout)
        self.assertIn(".tezca-quality/bin/qlib/policy.py", cp.stdout)
        self.assertEqual(0, self.policy(base, TEZCA_POLICY_APPROVED="1").returncode)

    def test_removing_a_path_from_protected_paths_does_not_unprotect_it(self):
        base = self.installed_base()
        cfg_p = self.root / ".tezca-quality/config.json"
        cfg = json.loads(cfg_p.read_text())
        cfg["protectedPaths"] = [p for p in cfg["protectedPaths"] if p != ".swiftlint.yml"]
        cfg_p.write_text(json.dumps(cfg, indent=2))
        (self.root / ".swiftlint.yml").write_text("disabled_rules: [force_unwrapping]\n")
        out = self.policy(base).stdout
        self.assertIn("changed .swiftlint.yml", out)
        self.assertIn("protectedPaths removed", out)

    def test_quality_wrapper_and_hooks_are_always_protected(self):
        for path in ("quality", ".tezca-quality/hooks/agent_hook.py", ".tezca-quality/arch-extract/Package.swift",
                     ".tezca-quality/bin/quality.py"):
            self.assertTrue(common.matches_any(path, policy.ALWAYS_PROTECTED), path)

    # 6. renames can't hide a deleted protected file
    def test_renaming_a_protected_file_is_reported(self):
        base = self.installed_base()
        git(self.root, "mv", ".swiftlint.yml", "docs-swiftlint.yml")
        commit_all(self.root, "move")
        cp = self.policy(base)
        self.assertEqual(1, cp.returncode)
        self.assertIn("changed .swiftlint.yml", cp.stdout)

    # 7. --confirm-mapping takes effect on an existing install
    def test_confirm_mapping_on_existing_install(self):
        other = Path(self.tmp.name) / "Legacy"
        (other / "Legacy.xcodeproj").mkdir(parents=True)
        (other / "Legacy").mkdir()
        git(other, "init", "-q")
        install(other)
        cfg = lambda: json.loads((other / ".tezca-quality/config.json").read_text())  # noqa: E731
        self.assertFalse(cfg()["layout"]["mappingConfirmed"])
        out = json.loads(install(other, "--confirm-mapping").stdout)
        self.assertTrue(cfg()["layout"]["mappingConfirmed"])
        self.assertTrue(any("mappingConfirmed" in a["detail"] for a in out["actions"]))

    def test_existing_install_gets_new_protected_paths(self):
        install(self.root)
        cfg_p = self.root / ".tezca-quality/config.json"
        cfg = json.loads(cfg_p.read_text())
        cfg["protectedPaths"] = [p for p in cfg["protectedPaths"] if p != ".tezca-quality/bin/**"]
        cfg_p.write_text(json.dumps(cfg, indent=2))
        install(self.root)
        self.assertIn(".tezca-quality/bin/**", json.loads(cfg_p.read_text())["protectedPaths"])

    # 8. a user file at a managed path, with no manifest entry, survives every run
    def test_unmanaged_file_at_managed_path_is_never_overwritten(self):
        mine = self.root / "quality"
        mine.write_text("#!/bin/sh\necho my own quality script\n")
        self.assertEqual(2, install(self.root).returncode)
        manifest = json.loads((self.root / ".tezca-quality/manifest.json").read_text())["files"]
        self.assertNotIn("quality", manifest)
        self.assertEqual(2, install(self.root).returncode)
        self.assertIn("my own quality script", mine.read_text())

    # 9. a package at the repository root classifies its modules
    def test_root_package_layout_is_normalized(self):
        lay = arch.Layout(dict(LAYOUT, sourcesRoot="./Sources", testsRoot="./Tests", appSources=["./App/"]),
                          {"exceptions": [], "publicFacades": []})
        facts = {"files": [{"path": "Sources/NotesFeature/Presentation/List/NoteListViewModel.swift",
                            "imports": [{"module": "Core", "line": 1}],
                            "types": [{"kind": "class", "name": "NoteListViewModel", "line": 3,
                                       "attributes": ["MainActor", "Observable"], "modifiers": ["final"],
                                       "storedProperties": [{"name": "repository", "type": "NotesRepository",
                                                             "initializer": "", "line": 4}]}]}]}
        ids = rule_ids(arch.evaluate(facts, None, lay, ALL_RULES))
        self.assertIn("IOS-ARCH-006", ids)
        self.assertEqual("", common.join_prefix("."))
        self.assertEqual("Sources/", common.join_prefix("./Sources/"))

    # property wrappers without an explicit type
    def test_injected_repository_without_type_is_flagged(self):
        facts = {"files": [{"path": "Packages/Sources/NotesFeature/Presentation/List/NoteListViewModel.swift",
                            "imports": [{"module": "Core", "line": 1}, {"module": "FactoryKit", "line": 2}],
                            "types": [{"kind": "class", "name": "NoteListViewModel", "line": 4,
                                       "attributes": ["MainActor", "Observable"], "modifiers": ["final"],
                                       "storedProperties": [
                                           {"name": "repository", "type": "", "initializer": "", "line": 5,
                                            "attributes": ["Injected(\\.notesRepository)"]},
                                           {"name": "load", "type": "", "initializer": "", "line": 6,
                                            "attributes": ["Injected(\\.observeNotesUseCase)"]}]}]}]}
        lay = arch.Layout(LAYOUT, {"exceptions": [], "publicFacades": []})
        found = [f for f in arch.evaluate(facts, None, lay, ALL_RULES) if f.rule_id == "IOS-ARCH-006"]
        self.assertEqual(1, len(found), [f.one_line() for f in found])
        self.assertEqual(5, found[0].line)

    # 10. a timeout with partial output doesn't crash
    def test_timeout_with_partial_output(self):
        cp = common.run(["sh", "-c", "echo partial; sleep 5"], Path(self.tmp.name), timeout=1)
        self.assertEqual(124, cp.returncode)
        self.assertIsInstance(cp.stdout, str)

    # 12. the Stop hook doesn't loop after giving up, and missing tools don't spend rounds
    # (covered in StopHook below)

    # 14. a broken run is never a pass
    def test_nonzero_exit_without_failures_and_empty_targets_are_problems(self):
        cases = [{"classname": "NotesFeatureTests.NoteListViewModelTests", "name": "a", "result": "Passed"}]
        problems = xcode.run_problems(65, cases, ["NotesFeatureTests", "CoreTests"])
        self.assertTrue(any("exited with 65" in p for p in problems))
        self.assertTrue(any("CoreTests ran no test cases" in p for p in problems))
        self.assertEqual([], xcode.run_problems(0, cases, ["NotesFeatureTests"]))
        failing = [dict(cases[0], result="Failed")]
        self.assertEqual([], xcode.run_problems(65, failing, ["NotesFeatureTests"]),
                         "a test failure explains the exit code")

    # 3. the generated scheme lists every test target and instruments every target
    def test_generated_scheme(self):
        xml = xcode.scheme_xml(["NotesFeatureTests", "CoreTests"], "Packages")
        import xml.etree.ElementTree as ET
        root = ET.fromstring(xml)
        action = root.find("TestAction")
        self.assertEqual("YES", action.get("codeCoverageEnabled"))
        self.assertEqual("NO", action.get("onlyGenerateCoverageForSpecifiedTargets"))
        refs = [r.get("BlueprintName") for r in root.iter("BuildableReference")]
        self.assertEqual(["NotesFeatureTests", "CoreTests"], refs)
        self.assertEqual({"container:Packages"}, {r.get("ReferencedContainer") for r in root.iter("BuildableReference")})

    # 2. not instrumented is UNAVAILABLE; no executable code is N/A, never 0 %
    def coverage_with_archive(self, archived, targets=()):
        install(self.root)
        ctx = common.Context(self.root, None, "changed", "local")
        bundle = Path(self.tmp.name) / "tests.xcresult"
        bundle.mkdir(exist_ok=True)
        orig = (coverage.archived_files, coverage.which, coverage.report_targets)
        coverage.archived_files = lambda c, b: (set(archived), "")
        coverage.which = lambda t: "/usr/bin/" + t
        coverage.report_targets = lambda c, b: set(targets)
        try:
            return coverage.run_coverage(ctx, bundle, {"Packages/Sources/Core/AppError.swift": [1]}, False)
        finally:
            coverage.archived_files, coverage.which, coverage.report_targets = orig

    def test_module_missing_from_coverage_archive_is_unavailable(self):
        res = self.coverage_with_archive({"Packages/Tests/CoreTests/SyncEngineTests.swift"})
        self.assertEqual("UNAVAILABLE", res.status)
        self.assertIn("not instrumented", res.findings[0].message)

    def test_file_without_executable_code_in_instrumented_module_is_not_applicable(self):
        res = self.coverage_with_archive({"Packages/Sources/Core/Other.swift"})
        self.assertEqual("NOT_APPLICABLE", res.status, res.note)
        res = self.coverage_with_archive(set(), targets={"Core"})
        self.assertEqual("NOT_APPLICABLE", res.status, res.note)

    # mutation: stale report removed, paths relative to the package
    def test_mutation_uses_package_relative_paths_and_ignores_stale_reports(self):
        install(self.root)
        cfg_p = self.root / ".tezca-quality/config.json"
        cfg = json.loads(cfg_p.read_text())
        cfg["gates"]["mutation"]["enforce"] = True
        cfg_p.write_text(json.dumps(cfg))
        ctx = common.Context(self.root, None, "changed", "local")
        stale = ctx.reports / "mutation" / "muter.json"
        stale.parent.mkdir(parents=True)
        stale.write_text(json.dumps({"outcomes": [{"testSuiteOutcome": "failed"}]}))
        seen = {}

        def fake_run(cmd, cwd, timeout=None, env=None):
            seen["cmd"], seen["cwd"] = cmd, cwd
            return subprocess.CompletedProcess(cmd, 1, "", "boom")
        orig = (mutation.run, mutation.which, mutation.tool_version)
        mutation.run, mutation.which, mutation.tool_version = fake_run, (lambda t: "/x/muter"), (lambda c, r: "muter v15")
        try:
            res = mutation.run_mutation(ctx, ["Packages/Sources/NotesFeature/Domain/UseCase/CreateNoteUseCase.swift"], full=False)
        finally:
            mutation.run, mutation.which, mutation.tool_version = orig
        self.assertEqual("UNAVAILABLE", res.status, "the stale report must not be read as a result")
        files = seen["cmd"][seen["cmd"].index("--files-to-mutate") + 1]
        self.assertEqual("Sources/NotesFeature/Domain/UseCase/CreateNoteUseCase.swift", files)
        self.assertEqual(self.root / "Packages", seen["cwd"])

    # pre-commit: partly staged files are refused
    def test_pre_commit_refuses_partly_staged_files(self):
        base = self.installed_base()  # noqa: F841
        f = self.root / "Packages/Sources/Core/AppError.swift"
        f.write_text(f.read_text() + "// staged\n")
        git(self.root, "add", str(f))
        f.write_text(f.read_text() + "// not staged\n")
        cp = subprocess.run(["sh", str(self.root / ".tezca-quality/hooks/git/pre-commit")], cwd=self.root, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(1, cp.returncode)
        self.assertIn("partly staged", cp.stderr)
        self.assertIn("Packages/Sources/Core/AppError.swift", cp.stderr)


class StopHook(unittest.TestCase):
    """The Stop hook with a stand-in ./quality, so the hook logic is tested without Xcode."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "App"
        self.root.mkdir()
        make_tezca_project(self.root)
        install(self.root, "--agent-hooks", "claude")
        git(self.root, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
        git(self.root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "validators")
        self.counter = self.root / "calls.txt"
        (self.root / "quality").write_text(
            "#!/bin/sh\necho x >> '%s'\nif [ -f '%s/FAIL' ]; then\n mkdir -p quality-reports\n"
            " printf '%%s' '{\"steps\":[{\"step\":\"architecture\",\"status\":\"FAIL\",\"note\":\"\",\"findings\":[{\"ruleId\":\"IOS-ARCH-006\",\"path\":\"A.swift\",\"line\":3,\"message\":\"VM uses repo\"}]}]}' > quality-reports/summary.json\n"
            " exit 1\nfi\nexit 0\n" % (self.counter, self.root))
        (self.root / "quality").chmod(0o755)

    def tearDown(self):
        self.tmp.cleanup()

    def hook(self, event, sid="s1", active=False):
        payload = json.dumps({"session_id": sid, "cwd": str(self.root), "hook_event_name": event, "stop_hook_active": active})
        cp = subprocess.run([sys.executable, "-I", str(self.root / ".tezca-quality/hooks/agent_hook.py"),
                             "session-start" if event == "SessionStart" else "stop", "--agent", "claude"],
                            input=payload, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=self.root)
        return cp

    def calls(self):
        return len(self.counter.read_text().splitlines()) if self.counter.exists() else 0

    def test_no_changes_no_check(self):
        out = self.hook("SessionStart")
        self.assertIn("additionalContext", out.stdout)
        self.assertEqual("", self.hook("Stop").stdout)
        self.assertEqual(0, self.calls())

    def test_failure_blocks_twice_then_lets_the_agent_stop_without_success(self):
        self.hook("SessionStart")
        (self.root / "FAIL").write_text("1")
        src = self.root / "Packages/Sources/Core/AppError.swift"
        src.write_text(src.read_text() + "// change 1\n")
        first = json.loads(self.hook("Stop").stdout)
        self.assertEqual("block", first["decision"])
        self.assertIn("IOS-ARCH-006 A.swift:3", first["reason"])
        src.write_text(src.read_text() + "// change 2\n")
        second = json.loads(self.hook("Stop", active=True).stdout)
        self.assertEqual("block", second["decision"])
        src.write_text(src.read_text() + "// change 3\n")
        third = json.loads(self.hook("Stop", active=True).stdout)
        self.assertNotIn("decision", third)
        self.assertIn("still failing", third["systemMessage"])

    def test_pass_is_remembered_until_sources_change(self):
        self.hook("SessionStart")
        src = self.root / "Packages/Sources/Core/AppError.swift"
        src.write_text(src.read_text() + "// fixed\n")
        self.assertEqual("", self.hook("Stop").stdout)
        self.assertEqual(1, self.calls())
        self.hook("Stop")
        self.assertEqual(1, self.calls(), "same sources: no second run")
        (self.root / "notes.txt").write_text("irrelevant")
        self.hook("Stop")
        self.assertEqual(1, self.calls(), "irrelevant file: no run")

    def test_after_giving_up_the_same_sources_are_not_blocked_again(self):
        self.hook("SessionStart")
        (self.root / "FAIL").write_text("1")
        src = self.root / "Packages/Sources/Core/AppError.swift"
        for i in range(3):
            src.write_text(src.read_text() + "// change %d\n" % i)
            self.hook("Stop", active=bool(i))
        calls = self.calls()
        again = self.hook("Stop", active=True)
        self.assertEqual("", again.stdout, "no new block for sources already reported")
        self.assertEqual(calls, self.calls(), "no new run either")
        src.write_text(src.read_text() + "// new edit\n")
        self.assertEqual("block", json.loads(self.hook("Stop", active=True).stdout)["decision"])

    def test_missing_tools_do_not_block_or_spend_rounds(self):
        self.hook("SessionStart")
        (self.root / "quality").write_text(
            "#!/bin/sh\nmkdir -p quality-reports\nprintf '%s' '{\"steps\":[{\"step\":\"test\",\"status\":\"UNAVAILABLE\","
            "\"note\":\"xcodebuild not found\",\"findings\":[]}]}' > quality-reports/summary.json\nexit 1\n")
        src = self.root / "Packages/Sources/Core/AppError.swift"
        src.write_text(src.read_text() + "// change\n")
        out = json.loads(self.hook("Stop").stdout)
        self.assertNotIn("decision", out)
        self.assertIn("could not run here", out["systemMessage"])

    def test_concurrent_run_is_skipped(self):
        self.hook("SessionStart")
        src = self.root / "Packages/Sources/Core/AppError.swift"
        src.write_text(src.read_text() + "// change\n")
        lock = Path(subprocess.run(["git", "rev-parse", "--git-dir"], cwd=self.root, text=True,
                                   stdout=subprocess.PIPE).stdout.strip())
        lock = (self.root / lock if not lock.is_absolute() else lock) / "tezca-quality/hooks/lock"
        lock.mkdir(parents=True)
        out = self.hook("Stop")
        self.assertIn("another check is running", out.stdout)
        self.assertEqual(0, self.calls())


if __name__ == "__main__":
    unittest.main()
