# Reference code (compiled and tested)

Everything here was generated with these skills, built with Xcode in Swift 6 language mode, and tested on the iOS simulator.
Copy its *shape*, not its names.

| Folder | What it shows |
|---|---|
| `reference-feature/NotesFeature` | A complete feature: an offline-first list (SwiftData + outbox sync), a create form with validation, a remote-only paginated search, Factory DI, routes and destinations, and a String Catalog. |
| `reference-feature/Tests` | Swift Testing suites: the API via `FakeAPIClient`, the DAO with an in-memory SwiftData store, the repository with fakes and `SyncEngine`, use cases, and ViewModels. |
| `reference-auth/OnboardingFeature` | Login, remote-only: DTOs, an endpoint with `requiresAuth: false`, `LoginUseCase` validation with 401 → `.domain(code:)`, a form ViewModel and Screen. The session is stored in the Keychain via `SecureStore`, and the public `OnboardingSession` facade exposes `hasSession()` and a cycle-free `tokenProvider()`. |
| `reference-offline-paged/UserProfileFeature` | An offline-first paginated workout history with offline add:
- `replaceFirstPage(with:isLastPage:)` keeps older cached pages
- `RefreshWorkoutsUseCase` returns `Page?` (`nil` when offline) so the ViewModel knows `hasMore`
- an "offline, showing saved data" row
- `WorkoutsSyncHandler` with `discard` → `syncFailed`, and server-ID replacement

There are 37 tests. |
| `reference-auth/AppFeature` | Registering the token provider, choosing the first flow from the stored session, and onboarding as the unauthenticated root. |
| `reference-feature/AppBootstrap.swift`, `AppDatabaseModels.swift` | How a feature is wired into the composition root (models and sync handler). |
| `reference-kmp/` | Built against DeepDecibelsSDK 1.4.0:
- `KMPBridge/KMPSDK.swift`: configures Firebase only if `GoogleService-Info.plist` exists, inits the SDK with a trimmed base URL, exposes `canReachRemote`.
- `KMPBridge.swift`: the exception mapping.
- `PlaylistsFeature`: the `ObserveMyPlaylistsUseCase` wrapper with a `source` closure, and a ViewModel handling one local→remote flow (empty-cache spinner, error-after-emission banner, 15 s watchdog).

5 tests. |
| `variants/grdb` | The same local data source on GRDB (record, migrations provider, `ValueObservation`). |
| `variants/coredata` | The same local data source on Core Data (`.xcdatamodeld` contents XML, `CoreDataStack`, codegen entity). |
