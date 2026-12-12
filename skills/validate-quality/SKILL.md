---
name: validate-quality
description: Run the Tezca iOS quality gate (`./quality quick` / `./quality check`), read its report by rule ID, file and line, and fix the code until it passes, in at most two automatic rounds, without touching the quality policy. Covers format (SwiftFormat), lint (SwiftLint), architecture rules IOS-ARCH-xxx (feature boundaries, ViewModels depending only on use cases, Domain purity, SwiftData isolation, @unchecked Sendable, public API, DI placement), dependency pins and protected-policy checks. Use it whenever you've changed Swift code in a repo that has `.tezca-quality/`, before saying a task is done, before opening a PR, when a Stop hook or pre-commit/pre-push hook blocks you, when CI's quality-gate fails, or when the user asks "does this pass the checks?", "fix the lint", "why is CI red?", even if they don't name the skill.
---

# validate-quality: run the gate, fix the code, stop honestly

The gate exists so the structure holds without anyone having to remember every rule. Your job is to make the code satisfy it, not to make the gate stop complaining. Those sound the same and aren't: deleting a test, adding `// swiftlint:disable`, lowering `diffCoverageMin` or adding an exception all turn the light green while making the codebase worse, and the policy check reports each of them.

Tests, coverage, mutation and snapshots have their own skill, `validate-tests`. This one handles everything else and decides which to use.

## 1. Run the right command

| Situation | Command |
|---|---|
| While editing, after each meaningful change | `./quality quick` (format, lint, architecture, policy on changed files; seconds) |
| Before saying you're done, before a PR, after a hook blocked you | `./quality check` (quick + dependencies + tests + differential coverage + snapshots) |
| Reproducing CI | `./quality ci --only apple` or `--only linux`, with `--base <base sha>` |

`check` compares against the merge-base with `origin/main` unless you pass `--base`. Results land in `quality-reports/summary.json` (all steps) and `quality-reports/quality-junit.xml`. Exit code 0 is pass; 1 is a failure or a missing tool.

## 2. Read the report

Read `quality-reports/summary.json`. For each step:

- **PASS**: nothing to do.
- **FAIL**: each finding has `ruleId`, `path`, `line`, `message`. Ignore findings with `baselined: true`; they're known debt and don't block.
- **UNAVAILABLE**: a required tool is missing or the wrong version (`./quality doctor` says which). This is a failure, not a pass. You can't fix it by editing code; report it to the user with the exact tool and version.
- **NOT_APPLICABLE**: nothing in scope (e.g. no Swift changes). Fine.
- **REPORT_ONLY**: measured but not enforced yet (mutation before its threshold is approved). Mention the number, don't block on it.

Look up each rule in `.tezca-quality/rules.json`: its `fix` says what the conforming code looks like, and `source` points to the section of `../ios-architecture/SKILL.md` with the reasoning and reference code.

## 3. Fix by rule

Fix the cause the rule describes. The common ones:

| Rule | What it usually means | Fix |
|---|---|---|
| IOS-ARCH-001/002/017 | a feature (or Core) reaches into another feature | navigate through the route (`router.push(.payments(.paywall))`) or move the shared type down into Core; edit `Package.swift` only at the `tezca-ios:` markers |
| IOS-ARCH-003/004 | UI, persistence or network imported where it doesn't belong | move that code to Data/ or Presentation/; Domain imports Foundation and Core |
| IOS-ARCH-005/016 | ViewModel shape | `@MainActor @Observable final class`, no `import SwiftUI` |
| IOS-ARCH-006 | ViewModel holds a repository, data source, router or resolves one from the container | create or reuse a use case (make-usecase) and inject that with a Factory default |
| IOS-ARCH-007 | stored `Task`/`AnyCancellable` | expose `func start() async` and call it from `.task(id:)` |
| IOS-ARCH-009 | DTO/entity/data type used above the repository | map it in Data/Repository; Domain and Presentation see domain structs |
| IOS-ARCH-010 | SwiftData outside Data/Local, or a DAO that isn't a `@ModelActor actor` | follow `reference-feature/NotesFeature/Data/Local` |
| IOS-ARCH-011 | a feature type became `public` | make it internal; only Destinations/Models/Migrations/Sync and approved facades are public |
| IOS-ARCH-012 | `extension Container` outside `DI/` | move it to `<Name>Feature/DI/Container+<Name>.swift` |
| IOS-ARCH-008 | `@unchecked Sendable` | make it a struct or an actor; a lock-protected type needs a human-approved exception, so ask instead of adding one |
| IOS-FMT-001 | formatting | `./quality format --fix` rewrites the files; review the diff, then rerun `quick` |
| IOS-LINT-001, IOS-UI-xxx | SwiftLint rule | fix the code (theme tokens, `AppError.userMessage`, …), not the config |
| IOS-DEP-001 | unpinned or uncommitted dependency | resolve and commit `Package.resolved`; pin versions |
| IOS-POLICY-001 | you (or someone) changed a protected file or added a suppression | revert it. If the change is genuinely needed, stop and ask the user: it needs human review |

Fix everything from one run before rerunning, so a round means something. Keep changes minimal and in the layer the rule names.

## 4. Two rounds, then stop honestly

Run, fix, run again. If it still fails after **two** rounds of fixes, stop. Report to the user:
- which checks still fail, with rule IDs and file:line
- what you tried and why it didn't work
- what you need from them (a design decision, an approved exception, a tool on the runner)

Don't say the task is done while the gate fails, and don't describe a red gate as "mostly passing". The Stop hook enforces the same two-round limit; when it lets you stop after two rounds it's so you can report, not because things passed.

## Never, to get green

- edit anything in `protectedPaths` (`.tezca-quality/`, `.swiftlint.yml`, `.swiftformat`, `.github/workflows/`, `__Snapshots__/`)
- add `swiftlint:disable` / `swiftformat:disable` comments
- delete, skip or weaken tests
- move code out of `Packages/Sources` to dodge the rules
- treat UNAVAILABLE as a pass

If you believe a rule is wrong for a case, say so to the user with the evidence; an approved exception is their call, recorded by a human in `exceptions.json`.

## In CI

`./quality ci` never fixes anything; it reports. When asked why CI is red, download or read the `quality-*` artifacts (summary.json and junit), map them to rules the same way, and fix in a commit. The aggregate `quality-gate` check fails if any job failed or was skipped.
