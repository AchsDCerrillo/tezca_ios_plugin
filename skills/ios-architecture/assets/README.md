# Reference code (compiled and tested)

Everything here was generated with these skills, built with Xcode in Swift 6 language mode, and tested on the iOS simulator.
Copy its *shape*, not its names.

| Folder | What it shows |
|---|---|
| `reference-feature/NotesFeature` | A complete feature: an offline-first list (SwiftData + outbox sync), a create form with validation, a remote-only paginated search, Factory DI, routes and destinations, and a String Catalog. |
| `reference-feature/Tests` | Swift Testing suites: the API via `FakeAPIClient`, the DAO with an in-memory SwiftData store, the repository with fakes and `SyncEngine`, use cases, and ViewModels. |
| `reference-auth/OnboardingFeature` | Login, remote-only: DTOs, an endpoint with `requiresAuth: false`, `LoginUseCase` validation with 401 → `.domain(code:)`, a form ViewModel and Screen. The session is stored in the Keychain via `SecureStore`, and the public `OnboardingSession` facade exposes `hasSession()` and a cycle-free `tokenProvider()`. |
| `reference-auth/AppFeature` | Registering the token provider, choosing the first flow from the stored session, and onboarding as the unauthenticated root. |
| `reference-feature/AppBootstrap.swift`, `AppDatabaseModels.swift` | How a feature is wired into the composition root (models and sync handler). |
| `variants/grdb` | The same local data source on GRDB (record, migrations provider, `ValueObservation`). |
| `variants/coredata` | The same local data source on Core Data (`.xcdatamodeld` contents XML, `CoreDataStack`, codegen entity). |
