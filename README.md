# tezca-ios-development

Skills that set up a SwiftUI iOS app and grow it into a **multimodule MVVM** codebase, following Android's [Guide to app architecture](https://developer.android.com/topic/architecture) translated to modern Swift:

```
Alamofire Endpoint → RemoteDataSource ┐
SwiftData / Core Data / GRDB → LocalDataSource ┴→ Repository (offline-first + outbox) → UseCase → @Observable ViewModel → SwiftUI Screen
```

The app can be **fully native**, or a **Kotlin Multiplatform SDK consumer**. In that case the SDK provides use cases (or ViewModels) and the app adds thin Swift wrappers, ViewModels and UI.

## Skills

| Skill | What it does |
|---|---|
| `start-ios` | Creates or adapts the project. Sets up a thin app target plus one local Swift package with Core, Networking (Alamofire), Database (SwiftData, Core Data or GRDB), DesignSystem, Navigation, AppFeature and, in KMP mode, KMPBridge. Adds Factory DI, Local/Dev/Prod flavors and `.tezca-ios.json`. Builds and tests. |
| `new-feature <name>` | Adds a `<Name>Feature` module (onboarding, payments, user-profile…) with its route enum, destinations, DI, String Catalog and test target, all wired into the app. |
| `make-api` | Builds the remote data source: Endpoint enum, Codable DTOs, Alamofire through `APIClient`, and errors mapped to `AppError`. |
| `make-database` | Builds the entity, DAO and local data source with reactive `AsyncThrowingStream`s (SwiftData `@ModelActor`, Core Data or GRDB). |
| `make-repository` | Combines the remote and local data sources. **Offline-first by default** (observe the cache, refresh, write locally, then sync through the `SyncEngine` outbox), or remote-only when you say "no offline". |
| `make-usecase` | Creates one action per struct with `callAsFunction` and business rules. In KMP mode it wraps the SDK use case instead. |
| `make-viewmodel` | Creates an `@MainActor @Observable` ViewModel in one of three variants: read-only, form, or search + pagination. No stored Tasks or Combine sinks. |
| `make-screen` | The orchestrator: builds every missing layer, then the Screen, a stateless Content view, previews and strings, and wires the route and DI. |
| `make-navigation` | Typed routes, push, sheets and covers, login/logout flows, tabs, and deep links. |
| `make-tests` | Swift Testing suites for every layer, using fakes and in-memory databases. |
| `kmp-bridge` | Connects a KMP SDK: KMP-NativeCoroutines or SKIE, `ResultState`/`KotlinThrowable` → Swift, SDK ViewModel adapters, and upgrades. |
| `ios-architecture` | The shared rulebook every skill reads. It also holds **compiled and tested reference code** in `skills/ios-architecture/assets/`. |
| `add-validators` | Installs the quality validators in a new or existing project, idempotently: the `./quality` command, the rule catalog and thresholds, Claude Code/Codex hooks, opt-in git hooks, CI/weekly/release-gate workflows, Dependabot and CODEOWNERS. `start-ios` runs it by default. |
| `validate-quality` | Runs `./quality quick`/`check`, reads findings by rule ID and fixes the code (format, lint, architecture, dependencies), at most two rounds, never by touching the policy. |
| `validate-tests` | Runs tests, differential coverage, mutation and snapshots, and closes the gaps with tests that assert behavior; never deletes tests or re-records snapshots to get green. |

Agent: **`ios-architect`**, a read-only reviewer that checks a feature against the rules.

## What the generated code uses

- **Toolchain:** iOS 17+ and Swift 6 language mode (strict concurrency). The project is a single local SPM package, so you never edit `project.pbxproj` by hand.
- **Libraries:** [Alamofire](https://github.com/Alamofire/Alamofire) for HTTP and [Factory](https://github.com/hmlongco/Factory) for DI. SwiftData, Core Data or [GRDB](https://github.com/groue/GRDB.swift) for storage. Optionally Kingfisher or Nuke for images and Lottie for animations.
- **Async:** `async/await` and `AsyncThrowingStream` throughout. Combine is used only as an adapter.
- **Navigation:** `NavigationStack` with an `@Observable` `Router`, typed `AppRoute`s, and flows (launch / unauthenticated / authenticated).
- **UI:** theme tokens with light and dark values, String Catalogs per module (en + es), and `#Preview`s for every screen.

Everything in `skills/start-ios/assets/templates` and `skills/ios-architecture/assets` has been built with Xcode and passes its Swift Testing suites on the iOS simulator. The KMP mode was also built against a real SDK (DeepDecibelsSDK 1.4.0).

## Quality gates

Conventions only help if something checks them. Projects set up by `start-ios` (or adopted with `add-validators`) get a `./quality` command:

| Command | Checks |
|---|---|
| `./quality quick` | SwiftFormat, SwiftLint (`--strict`), architecture rules over the module graph, protected-policy changes |
| `./quality check` | quick + dependency pins + unit tests on the pinned simulator + own-source warnings + **differential coverage** (70% of changed lines) |
| `./quality ci` / `weekly` | what CI and the Sunday audit run (mutation with Muter, snapshots, global coverage) |

Architecture rules (`IOS-ARCH-001`…`017`) are evaluated over facts that a small SwiftSyntax tool extracts: features never import each other, ViewModels are `@MainActor @Observable final` and depend only on use cases, Domain has no UI/persistence/network imports, DTOs and entities don't leave the data layer, SwiftData stays in `Data/Local`, no `@unchecked Sendable` without an approved exception, minimal public API, DI registrations in `DI/`. Each finding has a rule ID, file and line, and the catalog says how to fix it.

**Local first, CI enforced.** A Stop hook (Claude Code, Codex) runs `./quality check` when sources changed and hands the findings back to the agent, at most two rounds; git hooks are opt-in. CI (`.github/workflows/quality.yml`) runs on the TezcaCode Linux runner and the `tezca-apple` Mac runner, and the `quality-gate` check is the one to require. Quality policy files are protected: loosening a threshold, disabling a rule or adding an exception fails CI until a human approves it. Sonar Community has no Swift analyzer, so iOS projects are gated by these checks instead. Details: `skills/add-validators/references/`.

Plugin tests (no Mac needed): `python3 -m unittest discover -s tests`.

## Install

### Claude Code (marketplace)

Choose a scope first:

| Scope | Who gets the plugin | Where it's recorded |
|---|---|---|
| `user` (default) | you, in every project on this machine | `~/.claude/settings.json` |
| `project` | everyone who clones the repo (commit the file) | `<repo>/.claude/settings.json` |
| `local` | only you, only in this repo (not committed) | `<repo>/.claude/settings.local.json` |

**User scope** (all your projects):
```bash
claude plugin marketplace add https://github.com/AchsDCerrillo/tezca_ios_plugin.git
claude plugin install tezca-ios-development@tezca-ios-marketplace
```

**Project scope** (shared with your team). Run these from the root of your iOS repo:
```bash
cd ~/code/MyApp
claude plugin marketplace add https://github.com/AchsDCerrillo/tezca_ios_plugin.git --scope project
claude plugin install tezca-ios-development@tezca-ios-marketplace --scope project
git add .claude/settings.json && git commit -m "Add tezca-ios-development plugin"
```
When teammates open the repo in Claude Code and trust it, they're prompted to install the plugin.

**Local scope** (just you, just this repo). Run these from the root of your iOS repo:
```bash
cd ~/code/MyApp
claude plugin marketplace add https://github.com/AchsDCerrillo/tezca_ios_plugin.git --scope local
claude plugin install tezca-ios-development@tezca-ios-marketplace --scope local
```

**Install from a local clone** instead of GitHub (handy while developing the plugin). This works with any of the scopes above:
```bash
git clone https://github.com/AchsDCerrillo/tezca_ios_plugin.git ~/ai-plugins/iOS-plugin
claude plugin marketplace add ~/ai-plugins/iOS-plugin
claude plugin install tezca-ios-development@tezca-ios-marketplace
```
Use a local path only for `user` or `local` scope: teammates won't have your path.

**Check or remove** (pass the same `--scope` you installed with):
```bash
claude plugin list                                                             # see what's installed and where
claude plugin uninstall tezca-ios-development@tezca-ios-marketplace [--scope project]
claude plugin marketplace remove tezca-ios-marketplace                         # optional: drop the marketplace too
```

Restart Claude Code after installing. To get newer versions later, see [Update](#update). Skills appear as `/tezca-ios-development:start-ios`, `/tezca-ios-development:make-screen`, and so on. They also trigger on their own when you describe the task.

The installer script below can do the Claude Code steps too: `./install-skills.sh --agents claude-plugin --scope user|project`.

### Codex, Cursor, Gemini CLI, Antigravity, Copilot, OpenCode (and Claude Code)

Clone the repo once, then run the installer from it:
```bash
git clone https://github.com/AchsDCerrillo/tezca_ios_plugin.git ~/ai-plugins/iOS-plugin
cd ~/ai-plugins/iOS-plugin
./install-skills.sh --list-agents        # codex, opencode, gemini, antigravity, copilot, cursor, openclaw, claude-plugin, claude
./install-skills.sh                      # interactive: asks scope, project folder and agents
```

**User scope** (every project on this machine):
```bash
./install-skills.sh --scope user --agents codex,cursor,gemini,antigravity,copilot,opencode
```

**Project scope** (one repo; commit the skills to share them with your team):
```bash
./install-skills.sh --scope project --agents all --project-dir ~/code/MyApp
cd ~/code/MyApp && git add .agents .claude && git commit -m "Add tezca-ios skills"
```
At project scope, every agent except Claude reads one shared copy in `.agents/skills/`.

**Preview or uninstall** (to update, see [Update](#update)):
```bash
./install-skills.sh --dry-run --scope user --agents all       # show what would be written
./install-skills.sh --uninstall --scope project --agents all --project-dir ~/code/MyApp
```

Restart the agent after installing. Gemini CLI may need Agent Skills enabled in its settings.

Where the skills go:

| Agent | Project scope | User scope |
|---|---|---|
| Claude Code (plugin) | `claude plugin install … --scope project` | `--scope user` |
| Codex / OpenCode / Copilot | `.agents/skills/` | `~/.agents/skills/` |
| Gemini CLI | `.agents/skills/` | `~/.gemini/skills/` |
| Antigravity | `.agents/skills/` | `~/.gemini/antigravity/skills/` |
| Cursor | `.agents/skills/` | `~/.cursor/skills/` |

The script only updates or removes folders it installed itself (they carry a `.tezca-ios-install` marker) and never edits agent config files.

## Update

### Claude Code

Run both commands, in this order, then restart Claude Code:
```bash
claude plugin marketplace update tezca-ios-marketplace                  # 1. fetch the latest catalog
claude plugin update tezca-ios-development@tezca-ios-marketplace        # 2. update the installed plugin
```
The second command alone only sees the catalog you already fetched, so it can say you're up to date when you aren't.

- **Project or local scope:** run them from the root of your iOS repo and add `--scope project` or `--scope local` to the second command.
- **Installed from a local clone:** run `git -C ~/ai-plugins/iOS-plugin pull` first.
- **Check the result:** `claude plugin list` shows the installed version.

**Still missing recent changes?** Updates are detected by version number, so `already at the latest version` also appears when the repo changed without a version bump. Reinstall to get the current content (add the `--scope` you installed with):
```bash
claude plugin marketplace update tezca-ios-marketplace
claude plugin uninstall tezca-ios-development@tezca-ios-marketplace
claude plugin install tezca-ios-development@tezca-ios-marketplace
```

### Other agents

Pull the clone and run the installer again with the same scope and agents you used to install, then restart the agent:
```bash
cd ~/ai-plugins/iOS-plugin && git pull
./install-skills.sh --scope user --agents codex,cursor --yes                                   # user scope
./install-skills.sh --scope project --agents codex,cursor --project-dir ~/code/MyApp --yes     # project scope
```
At project scope, commit the updated skills so your team gets them too.

## Typical flow

```
/tezca-ios-development:start-ios          → "Kratos, com.acme.kratos, native, SwiftData, dev URL https://dev.api…"
/tezca-ios-development:new-feature onboarding
/tezca-ios-development:make-screen        → "login: POST auth/login {email,password} → {access_token, user}; online only"
/tezca-ios-development:make-screen        → "workout history list from GET workouts?page=1, must work offline"
/tezca-ios-development:make-tests
./quality check                           → or let the Stop hook run it; fix with validate-quality / validate-tests

# existing app
/tezca-ios-development:add-validators     → dry run, confirm the module mapping, install, ./quality baseline
```

## Requirements

macOS with Xcode 16+ (Swift 6), an iOS 17+ simulator, and python3 for the scaffold scripts. The quality checks also need SwiftLint and SwiftFormat at the versions pinned in `.tezca-quality/config.json` (Muter for mutation testing).

## Development

**Releasing an update:** raise `version` in both `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` (keep them equal) before pushing. Without a new version, `claude plugin update` won't deliver the changes to people who already have the plugin.

`evals/evals.json` holds end-to-end scenarios for the skill-creator eval loop; the new skills keep theirs as case folders in `skills/<skill>/evals/`. The `*-workspace/` folders it creates are git-ignored. `tests/` holds the validators' unit tests and `tests/acceptance/` the Mac acceptance run.
