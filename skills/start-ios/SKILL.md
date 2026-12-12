---
name: start-ios
description: Set up a new or existing SwiftUI iOS app for multimodule MVVM. It creates a local Swift package with Core, Networking (Alamofire), Database (SwiftData, Core Data or GRDB), DesignSystem, Navigation (NavigationStack router) and AppFeature targets, Factory DI, async/await @Observable ViewModels, Local/Dev/Prod flavors and the .tezca-ios.json config, ready for network requests and local storage, with the quality validators (./quality, architecture rules, agent hooks, CI) on by default. It also handles apps that consume a Kotlin Multiplatform (KMP) SDK through SPM (KMP-NativeCoroutines or SKIE). Use it whenever the user wants to start, bootstrap, scaffold, initialize or 'set up' an iOS/SwiftUI project, add the base dependencies or architecture to an Xcode project, prepare an app for API calls and offline storage, or connect an iOS app to a KMP SDK, even if they only say 'new iOS app' or 'prepare my Xcode project'.
---

# start-ios: the project foundation

This skill produces a buildable app whose features are added later with `new-feature` and the `make-*` skills. Read `../ios-architecture/SKILL.md` before you start; it explains what each generated module is for.

The deterministic work (files, `Package.swift`, the `.xcodeproj`, schemes) is done by `scripts/scaffold.py`. Your job is to collect the answers, run it, verify the build and explain the result.

## 1. Gather the answers

Look around first: is there already an `.xcodeproj` in the folder, an existing `Packages/` folder, or a `.tezca-ios.json`? If `.tezca-ios.json` exists, the project is already set up, so offer `new-feature` instead (and `add-validators` if there's no `.tezca-quality/` folder yet).

Ask everything in one round, using AskUserQuestion when available, and suggest defaults so the user can just confirm. If you can't ask, use the defaults in this list and state them:

1. **App name**: a Swift identifier, e.g. `Kratos`. Also the display name if it differs.
2. **Bundle id**: e.g. `com.acme.kratos`. Dev and Local get `.dev` / `.local` suffixes, so all three can be installed side by side.
3. **Minimum iOS**: default **17.0**, which `@Observable`, SwiftData and `ContentUnavailableView` need. Lower versions aren't supported by these templates.
4. **Base URLs** for Local / Dev / Prod. The Local URL defaults to `http://localhost:8080/` plus the Dev path (e.g. `/v1/`).
5. **App type**:
   - **Fully native**: the app owns its data layer.
     - Ask which **local database** to use: **SwiftData** (recommended, Apple-native, simplest), **Core Data** (mature, best for complex migrations or apps that already use it), **GRDB** (SQLite with SQL control, great performance and reactive queries), or **none**.
     - HTTP always uses **Alamofire**.
   - **Consumes a KMP SDK**: ask for:
     - the SDK's **Swift package** (git URL + exact version, or a local path)
     - the **product / module name**
     - whether it's bridged with **KMP-NativeCoroutines** (`@NativeCoroutines`, `createPublisher`/`asyncSequence`) or **SKIE** (suspend functions are already `async`)
     - the **result wrapper** name (e.g. `ResultState`)
     - whether it exposes **use cases only** or **ViewModels** too
     - whether the iOS app also needs its **own** native networking or storage (usually no)

     If you can read the SDK sources or the generated header (`<Module>.framework/Headers/<Module>.h`), work out these answers yourself and just confirm them.
6. **Optional libraries** (from popular, well-maintained SPM libraries): `kingfisher` or `nuke` for remote images, `lottie` for animations. Skip them unless the user needs them; fewer dependencies means faster builds and fewer upgrade problems.
7. **Quality validators** (on by default): the scaffold installs them with the same installer as the `add-validators` skill, so the project starts with `./quality`, the IOS-ARCH rules, CI workflows and agent hooks. Ask only:
   - **agent hooks:** Claude Code and Codex (default), or `none`
   - **git hooks** (pre-commit/pre-push): off unless they opt in
   - **code owner** for the protected quality files, e.g. `@AchsDCerrillo`

   Turn validators off (`--validators no`) only if the user asks; they can add them later with `add-validators`.

## 2. Run the scaffold

The scaffold runs in one of two modes, depending on whether an `.xcodeproj` exists.

**New project** (no `.xcodeproj` in the folder):
```bash
python3 <skill-dir>/scripts/scaffold.py --root <project-dir> --app-name Kratos --bundle-id com.acme.kratos \
  --min-ios 17.0 --mode native --database swiftdata \
  --local-url http://localhost:8080/v1/ --dev-url https://dev.api.kratos.com/v1/ --prod-url https://api.kratos.com/v1/ \
  [--display-name "Kratos Gym"] [--team-id ABCDE12345] [--extras kingfisher]
```
- **What it creates:** `<App>.xcodeproj` with two configurations (Debug → `Config/Dev.xcconfig`, Release → `Config/Prod.xcconfig`) and three shared schemes:
  - `<App>` (Debug, Dev)
  - `<App>Local` (Debug; launch environment variables `API_BASE_URL` / `APP_ENVIRONMENT` point it at the local server)
  - `<App>Prod` (Release)

  There's no custom "Local" configuration on purpose: Xcode builds local packages with Release settings under non-standard configuration names. It also writes `<App>/<App>App.swift`, `Config/`, `Packages/`, `.gitignore` and `.tezca-ios.json`.
- **No pbxproj edits later:** the app folder is a *synchronized* group, so new files in it are picked up automatically, and every module is a target in `Packages/Package.swift`.

**Existing project:**
1. Add `--existing-project <App>.xcodeproj --target <AppTarget>`.
2. The script adds the `Packages` local package and links `AppFeature` into the target. It is idempotent.
3. It writes `Config/` only if the folder doesn't exist.
4. Then edit the existing `@main` App by hand:
   - Call `AppBootstrap.configure()` in `init()`.
   - Show `AppRootView()` in the `WindowGroup`.
   - Make sure `API_BASE_URL` and `APP_ENVIRONMENT` reach Info.plist, either through the generated xcconfigs or the existing configuration.

   Don't delete the existing screens. Explain that they can be moved into feature modules over time.

**KMP SDK:**
```bash
python3 <skill-dir>/scripts/scaffold.py ... --mode kmp \
  --kmp-url https://github.com/acme/kratos-sdk-spm --kmp-version 1.4.0 --kmp-product KratosSDK \
  --kmp-bridge nativecoroutines --kmp-result-type ResultState --kmp-exposes usecases [--networking no --database none] \
  [--kmp-link 'https://github.com/firebase/firebase-ios-sdk.git|12.0.0|FirebaseRemoteConfig']
```
`--kmp-link URL|VERSION|PRODUCT[,PRODUCT]` (repeatable) links native SPM products that the SDK binary uses but its package doesn't declare. DeepDecibelsSDK 1.4.0 needs the Firebase line above. Without it the first build fails with `Undefined symbols _OBJC_CLASS_$_FIR…`.
In KMP mode the scaffold creates `KMPBridge` instead of Networking and Database, unless you pass `--networking yes` / `--database …`.

**Find the KMP names in the SDK's `Package.swift`.** The product (`--kmp-product`, e.g. `DeepDecibelsSDKWrapper`) is often different from the module you import (`--kmp-module`, the binary target, e.g. `DeepDecibelsSDK`).

**After a KMP scaffold:**
1. Open `Packages/Sources/KMPBridge/KMPBridge.swift` and check that the success and failure casts match the SDK's exported names (`ResultStateSuccess.data`, `ResultStateFailure.exception`).
2. Fill in the `// tezca-ios:kmp-error-mapping` switch with the SDK's exception classes (e.g. `UnAuthorizedUserException` → `.unauthorized`).
3. **SDK initialization:** if the SDK needs it (e.g. `SDKInitializer.shared.initialize(configuration:)`), call it in `AppBootstrap.configure()` with `Container.shared.appConfiguration().baseURL`.

**Validator flags** (both modes): `--validators yes|no` (default yes), `--agent-hooks claude,codex|none`, `--git-hooks`, `--codeowner @owner`. The scaffold calls `../add-validators/scripts/install_validators.py`; templates live only in that skill, so don't copy them here. If the folder isn't a git repository yet, offer to `git init` it first: changed-scope checks, hooks and CI rely on git.

Run with `--dry-run` first if you're unsure what it will write.

## 3. Verify

1. Pick a simulator with `xcrun simctl list devices available | grep -m1 iPhone`.
2. Build and test:
   ```bash
   xcodebuild -project <App>.xcodeproj -scheme <App> -destination 'platform=iOS Simulator,id=<SIM_ID>' build
   xcodebuild -project <App>.xcodeproj -scheme CoreTests -destination 'platform=iOS Simulator,id=<SIM_ID>' test
   ```
   The first build resolves SPM packages and takes a few minutes. Fix any errors before reporting.
3. **Quality gate.** Commit `Packages/Package.resolved` once the first build has resolved packages (IOS-DEP-001 checks it). Then run `./quality doctor` and `./quality check`. A freshly generated project must pass: if format, lint or architecture flag generated code, report it as a template problem to fix in the plugin. Never lower a gate or add an exception to make a new project pass. Follow the `validate-quality` skill for any findings.
4. **Common issues:**
   - **Package resolution fails:** check network access, and for a private SDK repo, git credentials.
   - **Undefined `_OBJC_CLASS_$_FIR…` (or other) symbols in KMP mode:** the SDK's Swift package forgot a native dependency. Add that SPM product to `KMPBridge` (see kmp-bridge, "Gotchas").
   - **Linker errors in KMP mode:** the SDK may need `-ObjC -lsqlite3 -lc++` or extra system frameworks. Add them as `linkerSettings` on the `KMPBridge` target: `.linkedLibrary("sqlite3")`, `.linkedLibrary("c++")`, `.unsafeFlags(["-ObjC"])`. Unsafe flags are allowed here because `Packages` is a local root package.
   - **`Unable to find a destination`:** use a simulator `id=`, not a name.

## 4. Explain the result

Briefly describe:
- the module map (from ios-architecture §1)
- the three schemes / flavors, and where base URLs live (`Config/Dev.xcconfig`, `Config/Prod.xcconfig`, and the `<App>Local` scheme's environment variables)
- which database and bridge were chosen
- the quality setup: `./quality quick` while working, `./quality check` before a PR, the `quality` CI workflow with its `quality-gate` check, and the manual steps the installer printed (runners, required check, Codex `/hooks` trust)
- the next step: `new-feature <name>` (e.g. `onboarding` for registration → login → home), then `make-screen`

## What the scaffold already gives you

These files are the shared infrastructure the other skills rely on. Extend them; don't duplicate them:

| File | What it gives you |
|---|---|
| `Core/Error/AppError.swift` | the single error type, plus `AppError(error)` wrapping |
| `Core/State/LoadState.swift` | `.loading / .content / .empty / .error` with `isLoading`, `value`, `error` |
| `Core/Sync/SyncEngine.swift`, `PendingOperation.swift` | outbox for offline writes (ordered, retried, persisted as JSON) |
| `Core/Sync/ChangeSignal.swift` | turns any DAO into an observable `AsyncThrowingStream` |
| `Core/Config/SecureStore.swift` | Keychain-backed secrets store + `InMemorySecureStore` for tests |
| `Core/Connectivity/ConnectivityMonitor.swift` | `NWPathMonitor` wrapper + `StaticConnectivityMonitor` for tests |
| `Networking/AlamofireAPIClient.swift` | Alamofire session, JSON snake_case, auth interceptor with refresh, retry policy, `AppError` mapping, debug logging outside prod |
| `Database/AppDatabase.swift` | one SwiftData `ModelContainer` / GRDB pool (or a per-feature `CoreDataStack`) |
| `DesignSystem/*` | theme tokens (light/dark), `StateView`, buttons, text fields, error copy in en/es |
| `Navigation/*` | `AppRoute`, `Router`, `AppNavigator` (launch / unauthenticated / authenticated flows), `RoutedStack` |
| `AppFeature/*` | `AppRootView`, `AppRoots`, `AppDestinations`, `AppBootstrap` (DI overrides, DB, sync handlers, initial flow) |
