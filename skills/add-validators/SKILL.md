---
name: add-validators
description: Install or update the Tezca quality validators in an iOS/SwiftUI project, new or existing. It adds the `./quality` command (format, lint, architecture rules IOS-ARCH-xxx via SwiftSyntax, unit tests, differential coverage, mutation, snapshots, dependency and policy checks), the rule catalog and thresholds, Claude Code and Codex hooks, opt-in git hooks, the quality/weekly/release-gate GitHub workflows, Dependabot and CODEOWNERS, idempotently and without touching app code. Use it whenever the user wants to enforce the architecture, add quality gates, linters, coverage or mutation testing, CI checks, pre-commit/pre-push hooks or "make agents follow the structure" in an iOS repo, when they say "add validators", "quality gates", "harden this repo", "set up CI for the iOS app", or when an existing project lacks `.tezca-quality/`, even if they don't name the skill. start-ios calls the same installer for new projects.
---

# add-validators: turn the conventions into checks that run

The other skills describe how a Tezca iOS app should look. This one makes the rules executable, so an agent (or a person) finds out at the moment they break one, with a rule ID, a file and a line, instead of in review weeks later. It's the entry point for existing repositories; `start-ios` runs the same installer for new ones, so there's one implementation and one set of templates.

Read `../ios-architecture/SKILL.md` first if you haven't: every architecture rule maps to a section there.

## What gets installed

| Piece | Where | Kind |
|---|---|---|
| `./quality <command>` wrapper | repo root | managed (updated with the plugin) |
| Python gate, hooks, SwiftSyntax extractor | `.tezca-quality/bin`, `hooks`, `arch-extract` | managed |
| Thresholds, toolchain pins, protected paths | `.tezca-quality/config.json` | policy (created once, then yours) |
| Rule catalog with fixes | `.tezca-quality/rules.json` | policy |
| Approved exceptions, public facades | `.tezca-quality/exceptions.json` | policy |
| Known findings in old code | `.tezca-quality/arch-baseline.json` | policy |
| SwiftLint / SwiftFormat config | `.swiftlint.yml`, `.swiftformat` | policy |
| CI, weekly audit, release gate | `.github/workflows/quality*.yml`, `release-gate.yml` | policy |
| Dependabot, CODEOWNERS | `.github/` | policy |
| Claude Code / Codex hooks | `.claude/settings.json`, `.codex/hooks.json` | merged |
| Agent instructions block | `AGENTS.md`; `CLAUDE.md` gets the block too, or a one-line `@AGENTS.md` import when it doesn't exist and Claude hooks are on | merged |

"Managed" files are refreshed when the project copy is still the one we installed; a locally edited copy becomes a conflict that the installer reports and leaves alone. "Policy" files are created when missing and never overwritten, because they encode decisions the team has made. "Merged" files keep everything that's already there.

The full command list is in `./quality help`. In short: `quick` (format, lint, architecture, policy; seconds), `check` (quick + dependencies + tests + differential coverage + snapshots; what a change needs before review), `ci` (the same without cache or fixes, split into `--only linux|apple`), `weekly` (full suite), `baseline` (measure without failing) and `doctor` (tool versions).

## Steps

### 1. Look before you change anything

1. Find the project root (where the `.xcodeproj`, `Packages/` or `.tezca-ios.json` live) and check `git status`: a clean tree makes the diff reviewable.
2. Run the installer in dry-run mode and read its plan:
   ```bash
   python3 <skill-dir>/scripts/install_validators.py --root <project> --dry-run
   ```
   It prints every file it would create, update or merge, what it keeps, and the manual steps.
3. **Not a Tezca project** (no `.tezca-ios.json`): the plan says which package folder and app folder it inferred. Architecture rules stay off (`layout.mappingConfirmed: false`) until the user confirms that mapping, because imposing feature/layer rules on a layout we guessed would produce noise, not guidance. Show the user the inferred `sourcesRoot`, `testsRoot`, `appSources`, `featureSuffix` and `compositionRoot`, adjust them if they say so, and only then run with `--confirm-mapping`.

### 2. Agree on the choices that are the user's

Ask in one round (AskUserQuestion when available), with these defaults:

- **Agent hooks:** Claude Code and Codex (`--agent-hooks claude,codex`). `none` if they only want CI.
- **Git hooks:** off by default. They're opt-in (`--git-hooks`) because they change what `git commit`/`git push` do on that machine.
- **Code owner** for the protected quality files, e.g. `--codeowner @AchsDCerrillo`. Without it CODEOWNERS becomes a manual step.
- **Runner labels:** Linux `[self-hosted, linux, x64, tezca-quality]` and Apple `[self-hosted, macOS, tezca-apple]`, unless they use others.

Show the plan's diff and get an explicit yes before anything **destructive or policy-changing**: merging into an existing workflow, adding exceptions or a baseline, changing an existing `.swiftlint.yml`, or wiring the release gate into a release workflow. Adding new files on a clean tree is the normal case and only needs the yes to the plan.

### 3. Install

```bash
python3 <skill-dir>/scripts/install_validators.py --root <project> \
  --agent-hooks claude,codex --codeowner @owner [--git-hooks] [--confirm-mapping]
```

Exit code 0 means applied; 2 means at least one conflict was kept as is (read the plan). Run it a second time: it must say "No changes". That's the idempotency check, and it's how updates work later.

### 4. Measure before enforcing (on the Mac)

The checks need macOS with the pinned Xcode, SwiftLint and SwiftFormat (`./quality doctor` lists what's missing). Linux can't run iOS XCTest; don't try.

1. Set `toolchain.xcode` in `.tezca-quality/config.json` to the Xcode the runner uses, and the simulator in `xcode.simulator`.
2. `./quality doctor`, then `./quality baseline`. Baseline runs everything and never fails, so you get the current numbers (findings per rule, coverage, test count, mutation score) without blocking anyone.
3. **Existing projects:** new rules apply to new code. If old code has architecture findings, show them to the user and, with their approval, record them with `./quality baseline --write-arch-baseline`, together with a short remediation plan (which findings, in which order). Never add exclusions silently: a baselined finding is still reported, it just doesn't block, and growing the baseline later is itself a policy change.
4. **New projects** from `start-ios` should be clean; if they aren't, fix the code, not the gate.

### 5. Report

Tell the user, briefly:
- what was installed, merged and kept (and any conflicts)
- the baseline numbers, or that measuring is pending a Mac run
- the manual steps the installer printed. The usual ones: install the pinned tools on the Mac runner; register the `tezca-apple` runner; make `quality-gate` a required check with a ruleset that agents can't bypass; restrict who can apply the `quality-policy-approved` label; trust the Codex hooks with `/hooks`; wire `release-gate.yml` into existing release workflows.

## Rules for you while doing this

- **Don't regenerate or refactor the app** to make checks pass during installation. The validators measure the project as it is.
- **Never lower a gate, disable a rule or add an exception to get green.** That's exactly what the protected-path policy check (IOS-POLICY-001) exists to catch, and it would fail in CI anyway.
- **Never write tokens or secrets** into config, workflows, hooks or logs. Sonar isn't wired for Swift on purpose (see `references/ci-and-runners.md`).
- **Don't claim it works end to end** until it has run on the Mac and in a real CI run. Say what was verified and what is pending.

## References

- `references/rules.md`: what each IOS-ARCH/UI/TEST/POLICY rule checks, how exceptions and the baseline work, what isn't automatable.
- `references/ci-and-runners.md`: workflows, runners, Sonar's position for Swift, branch protection, the policy label, release gate.
- `references/compatibility.md`: pinned versions, what was verified where, and the open items (Muter, xcresult formats, hook schemas).
