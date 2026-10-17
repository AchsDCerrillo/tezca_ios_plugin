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

Agent: **`ios-architect`**, a read-only reviewer that checks a feature against the rules.

## What the generated code uses

- **Toolchain:** iOS 17+ and Swift 6 language mode (strict concurrency). The project is a single local SPM package, so you never edit `project.pbxproj` by hand.
- **Libraries:** [Alamofire](https://github.com/Alamofire/Alamofire) for HTTP and [Factory](https://github.com/hmlongco/Factory) for DI. SwiftData, Core Data or [GRDB](https://github.com/groue/GRDB.swift) for storage. Optionally Kingfisher or Nuke for images and Lottie for animations.
- **Async:** `async/await` and `AsyncThrowingStream` throughout. Combine is used only as an adapter.
- **Navigation:** `NavigationStack` with an `@Observable` `Router`, typed `AppRoute`s, and flows (launch / unauthenticated / authenticated).
- **UI:** theme tokens with light and dark values, String Catalogs per module (en + es), and `#Preview`s for every screen.

Everything in `skills/start-ios/assets/templates` and `skills/ios-architecture/assets` has been built with Xcode and passes its Swift Testing suites on the iOS simulator. The KMP mode was also built against a real SDK (DeepDecibelsSDK 1.4.0).

## Install

### Claude Code (marketplace)

```bash
claude plugin marketplace add https://github.com/AchsDCerrillo/tezca_ios_plugin.git
claude plugin install tezca-ios-development@tezca-ios-marketplace
```
Or from a local clone: `claude plugin marketplace add /path/to/iOS-plugin`.

Skills appear as `/tezca-ios-development:start-ios`, `/tezca-ios-development:make-screen`, and so on. They also trigger on their own when you describe the task.

### Codex, Cursor, Gemini CLI, Antigravity, Copilot, OpenCode (and Claude Code)

```bash
./install-skills.sh                                              # interactive
./install-skills.sh --scope project --agents all --project-dir ~/code/MyApp
./install-skills.sh --scope user --agents codex,cursor,gemini,antigravity
./install-skills.sh --uninstall --scope project --agents all --project-dir .
./install-skills.sh --list-agents
```

Where the skills go:

| Agent | Project scope | User scope |
|---|---|---|
| Claude Code (plugin) | `claude plugin install … --scope project` | `--scope user` |
| Codex / OpenCode / Copilot | `.agents/skills/` | `~/.agents/skills/` |
| Gemini CLI | `.agents/skills/` | `~/.gemini/skills/` |
| Antigravity | `.agents/skills/` | `~/.gemini/antigravity/skills/` |
| Cursor | `.agents/skills/` | `~/.cursor/skills/` |

The script only updates or removes folders it installed itself (they carry a `.tezca-ios-install` marker) and never edits agent config files.

## Typical flow

```
/tezca-ios-development:start-ios          → "Kratos, com.acme.kratos, native, SwiftData, dev URL https://dev.api…"
/tezca-ios-development:new-feature onboarding
/tezca-ios-development:make-screen        → "login: POST auth/login {email,password} → {access_token, user}; online only"
/tezca-ios-development:make-screen        → "workout history list from GET workouts?page=1, must work offline"
/tezca-ios-development:make-tests
```

## Requirements

macOS with Xcode 16+ (Swift 6), an iOS 17+ simulator, and python3 for the scaffold scripts.

## Development

`evals/evals.json` holds end-to-end scenarios for the skill-creator eval loop. The `*-workspace/` folders it creates are git-ignored.
