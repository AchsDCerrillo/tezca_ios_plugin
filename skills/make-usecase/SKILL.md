---
name: make-usecase
description: Create or update a domain use case in a SwiftUI iOS app (tezca-ios-development). Each use case is a Sendable struct with exactly one responsibility and a single callAsFunction. It uses one or more repositories, holds business rules (validation, combining data, permissions, ordering), and returns async values or AsyncThrowingStreams. In KMP mode it wraps the Kotlin SDK use case through KMPBridge so ViewModels stay SDK-free. Use it whenever the user wants a use case, interactor or business rule, wants logic that combines several repositories, wants to expose a KMP SDK use case to SwiftUI, or says 'add the logic for X', even if they don't say 'use case'.
---

# make-usecase: one business action

A use case is one thing the product does: observe notes, log in, apply a coupon, refresh the feed. ViewModels depend on use cases, never directly on repositories. That keeps rules in one testable place and lets several screens reuse them. Read `../ios-architecture/SKILL.md` first.

**References** (compiled): `../ios-architecture/assets/reference-feature/NotesFeature/Domain/UseCase/`.
- `ObserveNotesUseCase`: stream passthrough
- `RefreshNotesUseCase`: rule "offline isn't an error"
- `CreateNoteUseCase`: validation
- `SearchNotesUseCase`: pagination

## Before you start
1. **Read the config.** Read `.tezca-ios.json` and find the feature.
2. **Name it verb + noun** (ios-architecture §2): `Observe…`, `Get…`, `Refresh…`, or an imperative command (`Login`, `ApplyCoupon`).
3. **One responsibility.** If the request is two actions ("load the profile and update the avatar"), make two use cases and say why. Combining *several repositories* to answer one question is fine (`ObserveDashboardUseCase` = workouts + payments).
4. **Reuse first.** Search `Domain/UseCase/` for one that already does this. Change it or add a parameter. Never add a `…V2`.
5. **Repositories.** Find the ones it needs, and create missing ones with `make-repository` (native). In KMP mode, find the SDK use case instead (search the SDK's factories, e.g. `<Feature>UseCasesFactory`, or its generated header).

## Steps (native)
1. Create `Domain/UseCase/<Name>UseCase.swift`:
   ```swift
   struct <Name>UseCase: Sendable {
       let repository: any <X>Repository          // one or more repositories / other use cases
       func callAsFunction(<params>) async throws -> <Result>     // or -> AsyncThrowingStream<…>
   }
   ```
   - **Business rules live here.** Validation throws `AppError.validation(field:reason:)` with stable `reason` codes; other rule failures throw `AppError.domain(code:)`. The ViewModel turns these codes into localized messages.
   - **Combining streams:** iterate both inside one `AsyncThrowingStream`, or use `AsyncAlgorithms.combineLatest` if the project already has swift-async-algorithms. Don't add the dependency just for one use case.
   - **Testable time and IDs:** inject time (`now: @Sendable () -> Date`) or ID generation when the rule depends on them.
2. **DI**, below `// tezca-ios:<feature>-usecases` (unscoped; use cases are cheap and stateless):
   ```swift
   var <name>UseCase: Factory<<Name>UseCase> {
       self { <Name>UseCase(repository: self.<x>Repository()) }
   }
   ```

## Steps (KMP mode)
The SDK use case already holds the business logic. The Swift wrapper only adapts it (read the `kmp-bridge` skill for the details of your bridge):

```swift
import Core
import KMPBridge
@preconcurrency import <SDKModule>

/// Streams the user's playlists from the SDK (local first, then remote).
struct ObservePlaylistsUseCase: Sendable {
    func callAsFunction(online: Bool) -> AsyncThrowingStream<[Playlist], any Swift.Error> {   // Swift.Error: SDKs may export `Error`
        let sdk = PlaylistUseCasesFactory.shared.getMyPlaylistsUseCaseV2
        return KMPBridge.stream(sdk.invoke(emitLocalValues: true, emitRemoteValues: online), as: [SDKPlaylist].self) {
            $0.map(Playlist.init(sdk:))            // SDK models → Swift domain structs
        }
    }
}
```
- **Swift domain models.** Map SDK classes into Swift domain structs (`Domain/Model/`) in an initializer `init(sdk:)`. ViewModels must not see Kotlin types, so they stay testable without the SDK.
- **One-shot calls:** use `try await KMPBridge.first(sdk.invoke(...), as: X.self)`. With SKIE: `try await KMPBridge.call { try await sdk.invoke(...) }`.
- **Testability:** take the SDK use case as an init parameter with a default value when you need to fake it in tests.
- **Map with `transform:`** instead of `.map` on the stream. `.map` returns an `AsyncMapSequence`, and use cases should always return `AsyncThrowingStream` so ViewModels look the same in both modes.

## Verify
- **Build.**
- **Tests:** offer tests with a fake repository via `make-tests`. Use cases with rules always deserve one.

## Output
One sentence on what the use case does, its dependencies, its rules and error codes, and its DI property. Next: `make-viewmodel`.
