---
name: ios-architecture
description: Architecture conventions for SwiftUI iOS apps built with the tezca-ios-development skills. Covers the multimodule layout (one local Swift package with Core, Networking, Database, DesignSystem, Navigation, AppFeature and NameFeature targets), the layers (Endpoint/DAO → DataSource → Repository → UseCase → @Observable ViewModel → Screen), naming, AppError and LoadState, Factory DI, async/await and Swift 6 concurrency rules, offline-first sync with the outbox, routing, theming, localization with String Catalogs, and the KMP-SDK mode. Use it whenever you write, review or move code in an iOS project that has a .tezca-ios.json file, or when the user asks where something belongs in an iOS/SwiftUI app, how layers talk, how to name a type, how errors reach the UI, or how to structure an MVVM SwiftUI feature, even if they don't say 'architecture'. Every make-* skill, new-feature and make-tests read it first.
---

# ios-architecture: the rules every generated file follows

This is Android's *Guide to app architecture* translated to SwiftUI. Data flows one way:

```
API (Alamofire Endpoint) ─┐
                          ├─► RemoteDataSource ─┐
DB (SwiftData/GRDB/CD) ───┴─► LocalDataSource ──┴─► Repository ─► UseCase ─► ViewModel ─► Screen
                                                    (offline-first)  (1 job)    (@Observable)  (SwiftUI)
```

Events flow back the other way. The Screen calls a ViewModel method, the ViewModel calls a use case, and the use case calls a repository. State only flows down.

Compiled and tested reference code lives in `assets/` (see `assets/README.md`):
- `reference-feature/`: an offline-first notes list, a create form and a paginated search.
- `reference-auth/`: login with a Keychain session, a token provider and the launch flow.
- `reference-offline-paged/`: an offline-first **paginated** list with offline creates. It shows `replaceFirstPage`, `refresh` returning `Page?`, `discard` → `syncFailed`, the server-ID swap, and syncing after reconnecting in tests.
- `reference-kmp/`: a KMP SDK consumer. It shows `KMPSDK` init (Firebase only when its plist exists), the error mapping, a wrapper use case with a fakeable `source`, and a ViewModel for one local-then-remote SDK flow (banner, watchdog).
- `variants/`: GRDB and Core Data local data sources.

When a skill says "follow the reference", open the matching file and copy its shape.

**When you can't ask the user** (automation, evals, "just do it"), don't stop. Use the defaults each skill lists, invent nothing about external contracts that you can avoid, and list every assumption in your final message.

## 1. Project layout

`.tezca-ios.json` at the project root records how `start-ios` set the project up. Read it first; it saves you asking the user again:

```json
{ "appName": "Kratos", "bundleId": "com.acme.kratos", "minIOS": "17.0",
  "mode": "native" | "kmp", "database": "swiftdata" | "grdb" | "coredata" | "none",
  "networking": true, "packagesPath": "Packages", "features": ["Onboarding", "Notes"], "extras": [],
  "kmp": { "product": "KratosSDK", "module": "KratosSDK", "bridge": "nativecoroutines" | "skie", "resultType": "ResultState", "exposes": "usecases" | "viewmodels" } }
```

```
<App>.xcodeproj           thin app target: @main App, Assets, Config/{Local,Dev,Prod}.xcconfig + Info.plist
<App>/<App>App.swift      AppBootstrap.configure(); WindowGroup { AppRootView() }
Packages/Package.swift    ONE local package, many targets. Edit only at the `// tezca-ios:` markers.
Packages/Sources/
  Core/                   AppError, LoadState, AppConfiguration, AppLogger, ConnectivityMonitoring,
                          ChangeSignal, SyncEngine + PendingOperation (outbox). No UI.
  Networking/             Endpoint, APIClient, AlamofireAPIClient, AuthTokenProvider, JSONCoders   [networking]
  Database/               AppDatabase (+ CoreDataStack)                                             [database != none]
  KMPBridge/              KMPBridge.stream/first/call + error mapping                               [kmp]
  DesignSystem/           AppTheme tokens, StateView, ErrorView, PrimaryButton, AppTextField, strings
  Navigation/             AppRoute, Routes/<Name>Route.swift, Router, AppNavigator, RoutedStack
  AppFeature/             composition root: AppRootView, AppRoots, AppDestinations, AppBootstrap, AppDatabaseModels
  <Name>Feature/          one module per product area (Onboarding, Payments, UserProfile...)
    Data/Remote/          <Name>Endpoint, DTOs, <Name>RemoteDataSource
    Data/Local/           entities / records, DAO, <Name>LocalDataSource, <Name>Models|<Name>Migrations
    Data/Repository/      Default<Name>Repository, mappers
    Data/Sync/            <Name>SyncHandler (outbox replays) + public <Name>Sync factory
    Domain/Model/         plain Sendable structs
    Domain/Repository/    repository protocols
    Domain/UseCase/       one struct per action
    Presentation/<Screen>/ <Screen>ViewModel.swift, <Screen>Screen.swift (Screen + Content + previews)
    Navigation/           <Name>Destinations (public, the module's only UI entry point)
    DI/                   Container+<Name>.swift
    Resources/            Localizable.xcstrings
Packages/Tests/<Name>FeatureTests/
```

**Dependency rules.** A feature module may import Core, DesignSystem, Navigation, Networking, Database, KMPBridge, FactoryKit, and in KMP mode the SDK. **It never imports another feature.** To use another feature, navigate to its route (`router.push(.payments(.paywall))`); to share data, move the model or protocol down into Core. Only AppFeature imports every feature.

**What a module exposes.** Inside a feature, everything is `internal` except what AppFeature needs:
- `<Name>Destinations`
- `<Name>Models` / `<Name>Migrations`
- `<Name>Sync`
- optionally one small **public facade** enum for app-wide services the feature owns, e.g. `OnboardingSession.hasSession()` / `.tokenProvider()` in `reference-auth`

AppFeature calls the facade, never `Container.shared.<internalThing>` from another module, because those properties are internal and won't compile there. Internal by default means a feature can be refactored without breaking anything else.

## 2. Layers and naming

| Layer | Type | Name | Notes |
|---|---|---|---|
| Remote | `enum … : Endpoint` | `NotesEndpoint` | one case per call; `path`, `method`, `query`, `body`, `requiresAuth` |
| Remote | `struct … : Codable, Sendable` | `NoteDTO`, `CreateNoteRequest` | wire format only; snake_case handled by `JSONCoders` |
| Remote | protocol + `Default…` struct | `NotesRemoteDataSource` | depends on `any APIClient`; returns DTOs, throws `AppError` |
| Local | `@Model` / GRDB record / NSManagedObject | `NoteEntity` | can have local-only fields (`isPendingSync`) |
| Local | `@ModelActor actor` / struct | `NotesDao` | queries; returns domain models (Sendable) |
| Local | protocol + `Default…` | `NotesLocalDataSource` | `observe…() -> AsyncThrowingStream`, `upsert`, `delete`; notifies `ChangeSignal` |
| Data | protocol (Domain/Repository) + `Default…` | `NotesRepository` | combines remote + local; owns sync |
| Domain | `struct … : Sendable` | `Note` | no Codable, no persistence |
| Domain | `struct … : Sendable` with `callAsFunction` | `ObserveNotesUseCase` | verb + noun, one job |
| Presentation | `@MainActor @Observable final class` | `NoteListViewModel` | state + intents, no SwiftUI types except bindings |
| Presentation | `struct … : View` | `NoteListScreen` + `NoteListContent` | Screen owns the VM; Content is stateless and previewable |

Use-case verbs: `Observe…` returns a stream. `Get…` is a one-shot read. `Refresh…`/`Sync…` pull from the server. Commands are imperative (`CreateNote`, `Login`, `ApplyCoupon`). Never create a `…V2` copy: change the existing type or add a parameter.

## 3. Errors and state

- **Every layer throws `AppError`** (Core). `AlamofireAPIClient` maps HTTP and URL errors, local data sources wrap storage errors as `.storage`, and `KMPBridge` maps Kotlin exceptions. Business rules throw `.validation(field:reason:)` or `.domain(code:)` with stable codes the ViewModel can translate.
- **Read-only screens** expose `private(set) var state: LoadState<Value>` (`.loading / .content / .empty / .error`), and `StateView` renders it.
- **Forms** expose fields as plain `var`s (for `$viewModel.title` bindings) and `private(set)` flags: `isSaving`, `titleError`, `error`. A finished action shows up as a one-shot property (`createdNote`) that the screen reacts to with `.onChange`.
- **User-facing messages** come from `AppError.userMessage` (DesignSystem) or from the feature's String Catalog. Never show `error.localizedDescription` from a library.

## 4. Concurrency (Swift 6 language mode)

The packages compile in Swift 6 mode, so data races are compile errors. These rules keep it painless:

- **Models.** Domain models, DTOs, use cases, data sources and repositories are `Sendable` structs. If a type has to hold mutable state, make it an `actor`.
- **ViewModels** are `@MainActor @Observable final class`. Their async work runs in methods the Screen calls from `.task {}` / `.task(id:)` / `.refreshable {}` or from `Task { await vm.save() }` in a button. **Don't store `Task`s or `AnyCancellable`s** to load data. SwiftUI cancels `.task` when the view disappears, which avoids the retain cycles and duplicate subscriptions that `sink { self... }` causes. Restart a stream by bumping an `id` (`loadID += 1`) used in `.task(id:)`.
- **SwiftData models never leave their actor.** DAOs are `@ModelActor` and return domain structs. GRDB records are already value types.
- **Combine is only an adapter.** Use it to debounce a search field (or `AsyncAlgorithms`) or to consume a KMP `createPublisher`, and convert to async at the edge.
- **Never mark a type `@unchecked Sendable`** to silence the compiler. The only exceptions are a type that is internally locked, or test fakes.

## 5. Dependency injection (Factory)

- **Registrations.** Each module extends `Container` in its `DI/` file, with one computed property per type below the marker for its kind: `// tezca-ios:<feature>-datasources`, `-repositories`, `-usecases`.
- **Scopes.** Repositories and local data sources that own state are `.singleton`. Everything else is unique, the default.
- **ViewModels** aren't registered. Their `init` takes use cases with defaults: `init(observeNotes: ObserveNotesUseCase = Container.shared.observeNotesUseCase())`. Tests pass fakes directly, and screens just call `NoteListViewModel()`.
- **App-wide overrides** go in `AppBootstrap.configure()` (marker `// tezca-ios:bootstrap-registrations`), for example `container.authTokenProvider.register { OnboardingSession.tokenProvider() }`.
  - `register` keeps the scope declared on the original property, so don't append `.singleton`; it only produces an unused-result warning.
- **Avoid DI cycles:** `apiClient` depends on `authTokenProvider`. A token provider must read the stored session directly (a local data source over `SecureStore`), never through a repository or anything else that needs `apiClient`. A cycle compiles fine but crashes at launch.

## 6. Offline-first data

This is the default for anything the user reads. It's skipped only when the user says otherwise ("no offline", "online only", "don't cache"), and is never used for login or payments.

1. **Read** from local storage only: `repository.observeX()` returns `local.observeX()`.
2. **Refresh** by fetching remote, then `local.replaceSynced(with:)` or `upsert`. Rows with local-only changes (`isPendingSync`) must survive a refresh.
3. **Write locally first**, then enqueue `PendingOperation(kind: "<feature>.<action>", encoding: request)` on `SyncEngine`. A `SyncHandler` with the same `kind` replays it later and marks the row synced. The engine drains in order, retries, and drops an operation after 5 failures.
4. **Offline isn't an error** for refreshes: `Refresh…UseCase` swallows `AppError.network(.offline)` so cached data stays on screen.
5. **Operations the server keeps rejecting** are dropped after `maxAttempts`, and the engine calls `SyncHandler.discard(_:error:)`. Implement it to mark the row as failed (or roll it back) so the UI doesn't show "syncing" forever.
6. **Server-assigned IDs:** prefer client-generated IDs that the API accepts. If the server assigns its own, `markSynced` must replace the local row with the server's row (delete the local ID, insert the server ID) inside one write, or the next refresh will show a duplicate.
7. **Offline + paginated lists:**
   - Cache every page you fetch by upserting.
   - `refresh()` fetches page 1 and upserts, deleting only synced rows that are *newer* than the last item of page 1 and missing from it, so older cached pages survive.
   - Pagination state (`page`, `hasMore`) lives in the ViewModel and comes from the remote response.

Secrets (tokens, credentials) go in `SecureStore` (Core: `KeychainSecureStore`, `InMemorySecureStore` for tests), never in the database or UserDefaults.

## 7. Navigation

- **Routes.** `AppRoute` (Navigation) has one case per feature, `case notes(NotesRoute)`, and each `<Name>Route` lists that feature's screens. `case root` is the feature's entry screen.
- **Navigating.** Screens read `@Environment(Router.self) private var router` and call `push`, `pop`, `present`, `presentFullScreen` or `dismiss`. ViewModels never hold a router; the screen reacts to ViewModel state or events.
- **Flows.** `AppNavigator.switchTo(.authenticated / .unauthenticated)` changes flow (login and logout), and each flow has its own `Router`.
- **Wiring.** `AppDestinations` maps `AppRoute` to `<Name>Destinations.view(for:)`, and `AppRoots` holds each flow's first screen.

## 8. UI, theming, localization

- **Tokens only.** `@Environment(\.appTheme) private var theme`, then `theme.colors.*`, `theme.spacing.*`, `theme.typography.*`, `theme.radius.*`. No hex literals or fixed font sizes in feature code: the tokens already handle dark mode and Dynamic Type.
- **Reuse components.** Use `StateView`, `LoadingView`, `ErrorView`, `EmptyStateView`, `PrimaryButton` and `AppTextField` before writing a new one. If a component is needed by two features, add it to DesignSystem.
- **Strings.** Every user-facing string lives in the module's `Resources/Localizable.xcstrings`. Keys are `<feature>.<screen>.<element>`, with `en` plus every language already in the catalog (es by default). Read them with `Text("key", bundle: .module)` / `String(localized: "key", bundle: .module)`; without `bundle: .module` SwiftUI looks in the app bundle and shows the raw key.
- **Previews.** Each screen file has `#Preview`s of its `Content` view for the main states. Content takes plain values and closures, so previews need no DI.
- **Don't name a View property `body`** except the real one; use `text` or `content`.

## 9. KMP mode (`"mode": "kmp"`)

The SDK already contains the data layer (API, DB, repositories), so the iOS app adds **Swift use-case wrappers + ViewModels + UI**:

- **Use cases wrap the SDK.** Each one is a `struct` that calls the SDK and converts it to async: `KMPBridge.stream(...)` for flows, `KMPBridge.first(...)` for one-shot calls, or `KMPBridge.call {}` with SKIE.
- **SDK types stay at the edge.** ViewModels never import the SDK and never see `KotlinThrowable`, `ResultState`, `KotlinInt` and similar types. Wrappers map SDK models into Swift domain structs.
- **SDK ViewModels.** If the SDK exposes ViewModels (`"exposes": "viewmodels"`), wrap each one in an `@Observable` adapter (see the kmp-bridge skill).
- **Native data layers are still possible.** `make-api` / `make-database` / `make-repository` still apply to data the SDK doesn't cover (e.g. a native-only feature).

## 10. Verification

Run these after every generating skill (find a simulator id with `xcrun simctl list devices available | grep iPhone`):

```bash
xcodebuild -project <App>.xcodeproj -scheme <App> -destination 'platform=iOS Simulator,id=<SIM_ID>' build
xcodebuild -project <App>.xcodeproj -scheme <Name>FeatureTests -destination 'platform=iOS Simulator,id=<SIM_ID>' test
```

- **Package tests.** Each test target has an autogenerated scheme with the same name. `swift build` on macOS won't work because the package is iOS-only.
- **Faster failures:** add `-collect-test-diagnostics never` to `xcodebuild test`. Otherwise a crashing test spends minutes collecting diagnostics and looks hung.
- **Markers.** If a `// tezca-ios:` marker is missing, add it back where this document describes it rather than editing around it, so the scripts keep working.

### Executable rules (`./quality`)

Projects with `.tezca-quality/` (installed by `start-ios` or `add-validators`) check most of this document automatically. Each finding carries a rule ID that points back here:

| Section | Rule IDs |
|---|---|
| §1 layout and dependency rules | IOS-ARCH-001, 002, 004, 011, 017 |
| §2 layers, DTOs/entities | IOS-ARCH-003, 009 |
| §4 concurrency | IOS-ARCH-005, 007, 008, 010, 014, 016 |
| §5 DI | IOS-ARCH-006, 012 |
| §7 navigation | IOS-ARCH-013 |
| §8 UI tokens and errors | IOS-UI-001, 002 |
| §9 KMP | IOS-ARCH-015 |

- **While working:** `./quality quick` (format, lint, architecture, policy). **Before reporting or a PR:** `./quality check` (adds tests, own-source warnings and differential coverage). Fix with the `validate-quality` and `validate-tests` skills.
- **Policy is protected.** `.tezca-quality/`, `.swiftlint.yml`, `.swiftformat`, `.github/workflows/` and `__Snapshots__/` change only with human approval (IOS-POLICY-001). Fix the code, never the gate.
- **Public facades** (§1) must be listed in `.tezca-quality/exceptions.json` → `publicFacades` by a human, e.g. `OnboardingSession` from `reference-auth`.
