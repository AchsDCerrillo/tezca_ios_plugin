# Versions, what was verified, and what's pending

Pinned in `.tezca-quality/config.json` → `toolchain` (and `arch-extract/Package.swift` for swift-syntax). Change them together, and treat a change as a policy change.

| Tool | Pinned | Role |
|---|---|---|
| Xcode | set per runner (`toolchain.xcode`) | build, XCTest/Swift Testing, xccov, xcresulttool |
| Simulator | `xcode.simulator` (default iPhone 16, latest iOS) | test destination |
| swift-syntax | 603.0.2 (`exact:`) | architecture fact extractor |
| SwiftLint | 0.65.1 | lint, IOS-UI custom rules |
| SwiftFormat | 0.64.8 | format |
| Muter | v15 | mutation (report-only) |
| swift-snapshot-testing | 1.19.7 | snapshot tests |
| actions/checkout | v7.0.1 @ 3d3c42e5aac5ba805825da76410c181273ba90b1 | CI |
| actions/upload-artifact | v7.0.2 @ cf430e030ddbb5b0abf93d22962f4752f3646cd9 | CI |
| python3 | ≥ 3.9 (Xcode command line tools) | `./quality`, hooks, installer |

With `toolchain.enforceVersions` on, a different SwiftLint, SwiftFormat or Xcode makes the step UNAVAILABLE (which fails), so results don't drift between machines.

## Verified in the plugin's own tests (Linux, Python 3.13)

`python3 -m unittest discover -s tests` (58 tests):
- every IOS-ARCH rule against positive (reference-shaped Notes feature) and negative facts, KMP variants, the package graph, exceptions without approver, facades, the baseline
- differential coverage math, unified-diff parsing, xccov/xcresult/Muter parsers on sample JSON
- policy weakening detection, `swiftlint:disable` detection, `TEZCA_POLICY_APPROVED`
- installer: dry run writes nothing, second run changes nothing, foreign files kept, hooks merged, edited managed file → conflict, new keys/rules merged without changing values, non-Tezca layout stays off until confirmed
- `./quality` contract on a machine without Xcode: report schema, exit codes, UNAVAILABLE fails `check`
- Stop hook: no run without relevant changes, block twice then stop without claiming success, pass cached until sources change, concurrent run skipped, no repeated block for sources it already gave up on, missing tools don't block or spend rounds
- review fixes: validator code protected and the base deciding what's protected, renamed protected files reported, `--confirm-mapping` on an existing install, a user file at a managed path never overwritten, root-package paths, `@Injected(\.repo)` without a type, timeout output, nonzero `xcodebuild` exit and empty test targets, generated test scheme, a module with no coverage data → UNAVAILABLE while a file with no executable code → N/A, Muter paths and stale reports, partly staged commits
- the tests run with a PATH that only holds git, python3 and the shell, so they also pass on a Mac where `/usr/bin` has `xcodebuild`

## Pending: needs the Mac and a real CI run

None of this has run yet. Don't treat it as working until it has.

1. **Extractor build:** `swift build -c release --package-path .tezca-quality/arch-extract` with the runner's Xcode, then compare its facts for `skills/ios-architecture/assets/reference-*` with the expected clean result (the references must produce zero findings, except `OnboardingSession`, which must be registered in `publicFacades`).
2. **One xcodebuild test run from the repository root** with `-project` and the generated user scheme `TezcaQuality` (`<project>/xcuserdata/<user>.xcuserdatad/xcschemes/`): that Xcode accepts its `container:Packages` test references, that coverage covers package and app targets (`onlyGenerateCoverageForSpecifiedTargets="NO"`), and the fallback without a project (`<Package>-Package` scheme with `-only-testing`). Also the result bundle formats of `xcresulttool get test-results tests` / `get build-results` on the pinned Xcode, and `xccov view --archive --file-list` / `--file` paths.
11. **Policy in CI:** the trusted-copy step (`git archive` of the base's `.tezca-quality/bin`), the live label lookup, the label removal on new commits and the merged-PR label on `main`.
3. **SwiftLint/SwiftFormat on the templates and references:** measure, then tune `.swiftlint.yml`/`.swiftformat` so newly generated projects start clean (the start-ios acceptance criterion).
4. **Muter spike:** Swift 6 language mode, the pinned Xcode, an iOS-only local package; confirm the CLI flags in `gates.mutation.command`, per-file scope, JSON output shape and runtime. If it can't mutate the target, keep mutation report-only and document why. No license needed; don't claim compatibility without a run.
5. **Snapshot tests:** `TEST_RUNNER_SNAPSHOT_TESTING_RECORD` / `TEST_RUNNER_SNAPSHOT_ARTIFACTS` reach the simulator test process; images are stable across runs on the pinned simulator.
6. **Hooks:** Claude Code Stop/SessionStart in a temporary worktree with a deliberate violation and its fix; Codex project hooks after `/hooks` trust (schema per developers.openai.com/codex/hooks, verified against the docs only).
7. **Git hooks:** pre-commit and pre-push in a worktree; `--no-verify` skipping them must still be caught by CI.
8. **CI:** a real run in a private TezcaCode repository: runner pick-up, HTTPS, artifacts, `quality-gate` result, a PR that weakens policy (fails), the label (passes), `release-gate.yml` rejecting a SHA that isn't on main or has no passing gate.
9. **Runner sizing:** Linux runner starts at 5 GB / 4 CPU, one job at a time; measure the Apple job's time and disk before enabling weekly mutation.
10. **Acceptance:** Notes feature with a ViewModel that reaches a repository, a cross-feature import, an async test and an altered snapshot, in both a native and a KMP consumer project (`tests/acceptance/` in the plugin).
