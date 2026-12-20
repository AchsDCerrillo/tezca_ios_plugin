---
name: validate-tests
description: "Run and fix the test side of the Tezca iOS quality gate: unit tests (Swift Testing/XCTest) on the pinned simulator, own-source compiler warnings, differential coverage of changed lines (70% gate), mutation testing with Muter (killed/(killed+survived+no-coverage)) and Point-Free snapshot tests in verify mode. It writes meaningful tests with fakes, kills surviving mutants and fixes UI regressions, in at most two automatic rounds, never by deleting tests or re-recording snapshots. Use it whenever `./quality test`, `coverage`, `mutation` or `snapshots` fails, when IOS-TEST-xxx or IOS-BUILD-001 findings appear, when diff coverage is below the gate, when the user asks to 'add tests for this', 'raise coverage', 'why did the snapshot change', or before handing off a change in a repo with `.tezca-quality/`, even if they don't name the skill."
---

# validate-tests: tests that prove behavior, measured honestly

Coverage, mutation score and snapshots are proxies. Each one is easy to satisfy without testing anything: call the code without asserting, assert `true`, re-record the snapshot. The gate can't always tell, so you have to: a test earns its place by failing when the behavior breaks.

Read `../make-tests/SKILL.md` for how to test each layer with fakes; this skill is about running the suite, reading results and closing gaps.

These checks need macOS with the pinned Xcode and simulator. If you're on Linux or the tools are missing, the steps report UNAVAILABLE: say so to the user; don't simulate results.

## 1. Run

| Command | What it runs | Rule |
|---|---|---|
| `./quality test` | every test target in one run (generated scheme, coverage on for app and package code); warnings in your own sources fail; a nonzero exit with no failing test, or a test target with zero tests, fails too | IOS-TEST-002, IOS-BUILD-001 |
| `./quality coverage` | tests + coverage of the lines you changed vs the merge-base | IOS-TEST-001 |
| `./quality mutation` | Muter on changed eligible logic (`--full` for everything) | IOS-TEST-003 |
| `./quality snapshots` | `*SnapshotTests` targets in verify mode | IOS-TEST-004 |

Reports: `quality-reports/tests/tests-junit.xml` and `xcodebuild.log`, `quality-reports/coverage/diff-coverage.json` (uncovered lines per file), `quality-reports/mutation/muter.json`, `quality-reports/snapshots/artifacts/` (reference, actual and diff images).

## 2. Fix by finding

**A test fails (IOS-TEST-002).** Read the failure message and the code under test. Decide which side is wrong: if the test encodes the intended behavior, fix the implementation; if the behavior changed on purpose (the user asked for it), update the test to the new behavior and say so. Never delete, skip (`.disabled`, `XCTSkip`) or loosen an assertion to get green.

**Build warning in own sources (IOS-BUILD-001).** Fix it (unused value, deprecated API, concurrency warning). Third-party warnings aren't counted, so don't touch dependencies.

**Coverage below the gate (IOS-TEST-001).** `diff-coverage.json` lists the uncovered changed lines. For each, write a test that exercises that branch **and asserts its observable result**: the returned value, the emitted state, the thrown `AppError`, the write to the fake repository, the queued outbox operation. Follow make-tests: fakes for repositories and the API client, in-memory databases, `await vm.start()` then `#expect(vm.state == …)`, `#expect(throws: AppError.validation(...))`. Async code: cover cancellation and error paths, not only the happy path. Don't test previews, generated code or pure SwiftUI layout for coverage's sake; if a changed line is genuinely untestable, tell the user rather than gaming the number. A **not instrumented** finding (UNAVAILABLE) is a setup problem, not missing tests: the file's target isn't loaded by any test target or coverage is off. Add the feature's test target (new-feature/make-tests) or tell the user; don't count it as covered.

**Surviving mutants (IOS-TEST-003).** Each survivor is a change to the code (a flipped comparison, a removed call) that no test noticed. Add the assertion that would notice: a boundary case for `<` vs `<=`, a check that the side effect happened. Timeouts and build errors are listed separately and aren't your score. While mutation is REPORT_ONLY, still fix obvious survivors in code you touched and report the score.

**Snapshot mismatch (IOS-TEST-004).** Open the reference, actual and diff images in the artifacts. If the UI regressed, fix the view. If the change is intended (the user asked for this visual change), stop and tell the user: re-recording references needs their explicit approval (`TEZCA_SNAPSHOT_RECORD_APPROVED=1 ./quality snapshots --record`), and changed references are reviewed like code. Never re-record to make a failure disappear.

## 3. Writing snapshot tests

Snapshot tests render a feature's stateless `Content` view with fixed inputs, so they're deterministic:
- Put them in a `<Name>FeatureSnapshotTests` target depending on the feature and `SnapshotTesting` (swift-snapshot-testing, pinned version in `.tezca-quality/config.json`). Enable the step with `gates.snapshots.enabled` (a policy change, so the user turns it on).
- Feed the Content view plain values from fakes: no network, no DI, no real clock, animations disabled.
- Fix the environment: device size, light **and** dark, locale (`en` and `es`), Dynamic Type size, the pinned simulator and OS.
- One snapshot per meaningful state (loading, content, empty, error, form with field errors).

A snapshot test is not an end-to-end UI test; it doesn't replace ViewModel tests.

## 4. Two rounds, then report

Run, fix, run again. After two rounds that still fail, stop and report the failing tests, the uncovered lines or survivors, what you tried, and what you need. Don't present a red result as done, and don't count UNAVAILABLE or REPORT_ONLY as passing.
