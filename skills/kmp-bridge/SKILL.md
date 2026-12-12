---
name: kmp-bridge
description: Connect a Kotlin Multiplatform (KMP) SDK to a SwiftUI iOS app built with tezca-ios-development. Covers wrapping SDK use cases (Kotlin Flows of ResultState through KMP-NativeCoroutines, or SKIE async/AsyncSequence) into Swift use cases that return async values and AsyncThrowingStreams, mapping KotlinThrowable and SDK exceptions to AppError, mapping Kotlin models (KotlinInt, NSArray, Pagination) to Swift domain structs, the emitLocalValues/emitRemoteValues offline flags, SDK initialization, adapting SDK ViewModels to @Observable, and upgrading the SDK version. Use it whenever the user mentions a KMP or Kotlin SDK, shared module, UseCasesFactory, createPublisher, asyncSequence, @NativeCoroutines, SKIE, ResultState or KotlinThrowable in an iOS app, or wants to call SDK code from SwiftUI, even if they just say 'use the SDK's X'.
---

# kmp-bridge: Kotlin SDK in, plain Swift out

A KMP SDK already has the data and domain layers. The iOS app should consume it through a thin Swift edge so that ViewModels and views are identical to a fully native app. That makes them testable without the SDK, and keeps Kotlin types (`KotlinInt`, `KotlinThrowable`, `ResultStateSuccess`) out of SwiftUI code. Read `../ios-architecture/SKILL.md` §9 first.

The `KMPBridge` module (created by `start-ios --mode kmp`) is the edge:

| Bridge | API | When |
|---|---|---|
| KMP-NativeCoroutines | `KMPBridge.stream(flow, as: Raw.self) { transform }`, `KMPBridge.first(flow, as:)` | SDK annotates with `@NativeCoroutines` and wraps results in `ResultState`/`DataResult` |
| SKIE | `KMPBridge.call { try await sdk.invoke() }`, `KMPBridge.stream(sequence) { transform }` | SDK uses SKIE: suspend = `async`, Flow = `AsyncSequence` |

Both map errors to `AppError` through `KMPBridge.map(_:)`.

## Wrap an SDK use case

1. **Find it.** Search the SDK's factories (e.g. `PlaylistUseCasesFactory.shared.getMyPlaylistsUseCaseV2` in Deep Decibels) or the generated header `DeepDecibelsSDK.framework/Headers/*.h`.
   - **Read the Kotlin signature.** Default arguments don't exist in Swift, so you must pass every parameter, and Kotlin `Int` becomes `Int32`.
   - **Prefer current versions.** If the SDK has `UseCase` and `UseCaseV2`, use the newest one.
2. **Domain model.** Create a Swift model in `Domain/Model/` with `init(sdk:)`. It can share the SDK's name (`Playlist`), because local types shadow imported ones, but always refer to the SDK type fully qualified (`DeepDecibelsSDK.Playlist`):
   - Convert `KotlinInt?` with `.intValue`.
   - Convert Kotlin `List<T>` (an `NSArray`) with `as? [T] ?? []`.
   - Kotlin `Long` arrives as `Int64`.
   - Keep only the fields the UI needs.
3. **Wrapper use case** in `Domain/UseCase/` (see `make-usecase` for naming):
   ```swift
   import Core
   @preconcurrency import DeepDecibelsSDK
   import KMPBridge

   struct ObserveMyPlaylistsUseCase: Sendable {
       func callAsFunction(page: Int = 1, online: Bool) -> AsyncThrowingStream<[Playlist], any Swift.Error> {
           let sdk = PlaylistUseCasesFactory.shared.getMyPlaylistsUseCaseV2
           return KMPBridge.stream(
               sdk.invoke(page: Int32(page), pageSize: 20, query: nil, sortOrder: nil, startDate: nil,
                          endDate: nil, orderBy: nil, emitLocalValues: true, emitRemoteValues: online),
               as: Pagination<DeepDecibelsSDK.Playlist>.self
           ) { ($0.data as? [DeepDecibelsSDK.Playlist] ?? []).map(Playlist.init(sdk:)) }
       }
   }
   ```
   This exact code compiles against DeepDecibelsSDK 1.4.0.
   - **Write `Swift.Error`** in every file that imports the SDK. Kotlin SDKs often export a class named `Error` (DeepDecibelsSDK does), and a bare `any Error` then fails with "'any' has no effect on concrete type 'Error'".
   - **`@preconcurrency import`:** Kotlin classes aren't `Sendable`, and this silences Swift 6 diagnostics at the edge only.
   - **Offline flags:** pass `emitRemoteValues: Container.shared.connectivityMonitor().isConnected`. That replaces `ConnectivityMonitor.shared.hasInternet` from older code.
   - **One-shot calls:** `try await KMPBridge.first(sdk.invoke(...), as: User.self)`.
   - **Commands returning `Unit`:** `_ = try await KMPBridge.first(sdk.invoke(...), as: KotlinUnit.self)`.
4. **DI:** register the wrapper in `Container+<Feature>.swift` like any use case. The ViewModel stays the standard one from `make-viewmodel`.
5. **Testability:** Kotlin classes can't be faked from Swift. Hold the SDK call in a closure property with a default (`var source: @Sendable (Bool) -> AsyncThrowingStream<…> = { online in KMPBridge.stream(…) }`), and pass a fake closure in tests.

## Error mapping

Fill in `KMPBridge.map(_ throwable:)` at `// tezca-ios:kmp-error-mapping` once, for the whole app. For Deep Decibels:

```swift
switch throwable {
case is NoSessionException, is UnAuthorizedUserException: return .unauthorized
case is NoPremiumException: return .domain(code: "premium_required")
case let e as ServerResponseException: return .server(statusCode: Int(e.httpCode), message: e.message)
default: break
}
```

- **Domain codes:** the UI handles `.domain(code: "premium_required")` (e.g. by presenting the paywall route), the same way `StateScreen` handled `.noPremium` in the old app.
- **Cancellation:** Kotlin `CancellationException` maps to `.cancelled`, which ViewModels ignore.

## SDK ViewModels (`"exposes": "viewmodels"`)

If the SDK ships ViewModels with a `StateFlow` UI state, wrap each one in an `@Observable` adapter instead of re-implementing its logic:

```swift
@MainActor
@Observable
final class ProfileViewModel {
    private(set) var state: ProfileUiState            // SDK state, or map it to a Swift struct
    private let sdk: SharedProfileViewModel

    init(sdk: SharedProfileViewModel = ProfileViewModelFactory.shared.create()) {
        self.sdk = sdk
        self.state = sdk.uiState                       // @NativeCoroutinesState value
    }

    func start() async {                               // run from .task { }
        do {
            for try await value in asyncSequence(for: sdk.uiStateFlow) { state = value }
        } catch {}
    }

    func onRefresh() { sdk.onRefresh() }               // forward intents
    func dispose() { sdk.clear() }                     // call from the screen's .onDisappear
}
```

Kotlin ViewModels own a `viewModelScope`, so call `clear()` when the screen goes away.

## Gotchas found on a real SDK (DeepDecibelsSDK)
- **Product name ≠ module name.** Read the SDK repo's `Package.swift`: the product you depend on (`DeepDecibelsSDKWrapper`) can differ from the module you `import` (`DeepDecibelsSDK`, the binary target). Set both in `.tezca-ios.json` → `kmp.product` / `kmp.module`, which `start-ios` does with `--kmp-product` / `--kmp-module`.
- **Missing transitive native dependencies.** "Undefined symbols `_OBJC_CLASS_$_FIR…`" means the XCFramework uses a native library that the SDK's Swift package doesn't declare. DeepDecibelsSDK 1.4.0 needs `FirebaseRemoteConfig`.
  - Pass `--kmp-link 'https://github.com/firebase/firebase-ios-sdk.git|12.0.0|FirebaseRemoteConfig'` to `start-ios`, or add the product to `KMPBridge` by hand.
  - Fix the SDK's `Package.swift` so other apps don't hit it.
- **Generic Kotlin classes** arrive as Objective-C lightweight generics: cast with `ResultStateSuccess<AnyObject>`, `Pagination<DeepDecibelsSDK.Playlist>`.
- **`NativeFlow`** lives in `KMPNativeCoroutinesCore`, which the bridge imports. The SDK's own `KMP-NativeCoroutines` version must be compatible with the app's (`from: "1.0.0"` resolves fine with an SDK pinned at `exact: "1.0.0"`).

## Offline behaviour of SDK flows

SDK use cases like `getMyPlaylistsUseCaseV2(emitLocalValues:emitRemoteValues:)` combine cache and network in **one** flow. It emits the local value, then the remote value, and then finishes. A remote failure can arrive *after* the local values. In the ViewModel:
- Keep the last content when the stream fails after emitting, and show an offline/error banner instead of the error screen. Only show `.error` when nothing was emitted.
- Implement pull-to-refresh by restarting the stream (`loadID += 1`), since there's no separate refresh call.
- If the SDK can't reach remote (no session, Firebase not configured) and the cache is empty, the flow may never emit. Use a timeout (`.task` + `Task.sleep` race) to fall back to `.empty` so the screen isn't stuck on a spinner.

## Initialization and upgrades

Compiled reference: `../ios-architecture/assets/reference-kmp/`. `KMPBridge/KMPSDK.swift` keeps the SDK and Firebase setup at the edge, and `AppBootstrap` only calls `KMPSDK.initialize(baseURL:)`. Gate `emitRemoteValues` on `connectivity.isConnected && KMPSDK.canReachRemote` so a missing Firebase config degrades to cache-only instead of crashing.


- **Firebase-based SDKs** (DeepDecibelsSDK uses Firebase Auth) crash on the first remote call if Firebase isn't configured. Add the app's `GoogleService-Info.plist` to the app target, then call `FirebaseApp.configure()` in `AppBootstrap.configure()` **before** initializing the SDK.
- **Initialization:** if the SDK needs it, initialize once in `AppBootstrap.configure()`:
  ```swift
  SDKInitializer.shared.initialize(configuration: SdkConfiguration(baseUrl: Container.shared.appConfiguration().baseURL.absoluteString))
  ```
  Add `@preconcurrency import <SDK>` to AppBootstrap; the AppFeature target already depends on KMPBridge.
  - **Trailing slash:** `absoluteString` keeps the trailing slash of the flavor URL. Check what the SDK expects (Deep Decibels passes the host without a trailing slash) and trim with `.trimmingCharacters(in: CharacterSet(charactersIn: "/"))` if needed. A wrong slash produces `//path` URLs at runtime, not compile errors.
- **Upgrade the SDK:**
  1. Change the `exact:` version in `Packages/Package.swift` and in `.tezca-ios.json`.
  2. Resolve, then build.
  3. Compile errors in wrappers are the point: the edge is the only place that needs changes.
- **Linker errors:** a static XCFramework that uses SQLite or C++ may need `linkerSettings: [.linkedLibrary("sqlite3"), .linkedLibrary("c++")]` on `KMPBridge` and on features that import the SDK.
- **Simulator architectures:** if the SDK has no x86_64 simulator slice, build with a concrete simulator `id=` or `ARCHS=arm64`.

## Verify
1. **Build** the app scheme.
2. **Tests:** for ViewModel tests, inject a fake use case. Wrappers are thin enough that a build plus one manual run is usually enough. If you want a test, call the real SDK in an integration test target.
3. **Quality gate** (when the project has `.tezca-quality/`): run `./quality quick` and fix what it reports with the `validate-quality` skill before you report. Most relevant: IOS-ARCH-015 (the SDK module stays in KMPBridge, `Data/`, `DI/`, `Domain/UseCase` and AppFeature; SDK ViewModel adapters are allowed when `exposes` is `viewmodels`).
