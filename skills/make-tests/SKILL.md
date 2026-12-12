---
name: make-tests
description: Write or update unit tests for a SwiftUI iOS app built with tezca-ios-development, using Swift Testing (@Suite, @Test, #expect) and protocol fakes. Covers remote data sources (FakeAPIClient plus JSON decoding), DAOs and local data sources (in-memory SwiftData, GRDB or Core Data), offline-first repositories with the SyncEngine outbox, use cases with business rules, @Observable ViewModels (async intents, LoadState, forms, pagination), and navigation logic, all runnable with xcodebuild on the simulator. Use it whenever the user asks for tests, coverage, TDD, a regression test for a bug, or to check that something works in an iOS app, even if they don't say 'unit test'.
---

# make-tests: fast tests at every layer

The architecture exists partly to make this easy. Each layer depends on protocols, ViewModels take use cases through `init`, and async intents are plain `async` methods, so tests need no mocking framework and no UI. Read `../ios-architecture/SKILL.md` first.

**References** (all passing), in `../ios-architecture/assets/reference-feature/Tests/`:
- `NotesFakes.swift`: `FakeAPIClient`, a fake remote data source, a fake repository, DTO samples
- `NotesFeatureTests.swift`: one suite per layer

GRDB and Core Data DAO tests are in `../ios-architecture/assets/variants/*/`.

## What to test per layer

| Layer | Test with | Assert |
|---|---|---|
| Remote data source | `FakeAPIClient` with canned responses | right endpoint/query/body; DTO decoding of the **real JSON sample** via `JSONCoders.decoder` |
| Local data source / DAO | in-memory DB (`AppDatabase.inMemory(<F>Models.all)`, `.inMemory(migrations:)`, `CoreDataStack(..., inMemory: true)`) | observe emits after writes; refresh keeps pending rows; deletes |
| Repository | fake remote (actor) + in-memory local + `SyncEngine(store: InMemoryPendingOperationStore(), connectivity: StaticConnectivityMonitor(isConnected:))` | refresh writes locally; offline write is stored and queued; online write syncs and marks synced; errors propagate as `AppError` |
| Use case | fake repository | rules: validation codes, combination, offline handling |
| ViewModel (`@MainActor` suite) | real use cases over fake repositories | `await vm.start()` / `await vm.save()`, then state, field errors and result events |
| Navigation | `Router`, `AppNavigator`, deep-link parser | pushes / flow switches |

## Steps
1. Find the test target `Packages/Tests/<Feature>FeatureTests/`, created by `new-feature`. It needs the same infrastructure dependencies as the feature (Networking / Database / GRDB); add any that are missing in `Package.swift`.
2. Put fakes in `<Feature>Fakes.swift`, reusing what exists:
   - **Shared mutable fakes:** fakes of protocols called across actors are `actor`s, or `final class … @unchecked Sendable` with a lock. `@unchecked` is acceptable in tests only.
   - **Configuring actor fakes:** give them `set(...)` methods, because tests can't mutate actor state directly.
3. Write tests with Swift Testing:
   - Use `@Suite("…")` per layer, `@Test func describesBehavior()`, `#expect(...)`, and `#expect(throws: AppError.x) { try await … }`.
   - **ViewModel suites** are marked `@MainActor`.
   - **Inputs:** use `@testable import <Feature>Feature` to reach internal types, and inject time, IDs and debounce (`debounce: .zero`) through init parameters instead of sleeping in tests.
   - **Streams:** take `var iterator = stream.makeAsyncIterator()` and `try await iterator.next()` for each expected emission. Never use `Task.sleep` to wait for one.
4. Run:
   ```bash
   xcodebuild -project <App>.xcodeproj -scheme <Feature>FeatureTests -destination 'platform=iOS Simulator,id=<SIM_ID>' test
   ```
   - **Add `-collect-test-diagnostics never`**, so a crash fails in seconds instead of collecting diagnostics for minutes.
   - The package is iOS-only, so `swift test` on macOS won't work. Every test target has an auto-generated scheme with its name.
   - **In-memory databases:** `AppDatabase.inMemory` uses a unique store name and serializes container creation, so parallel suites are safe. If you build a `ModelContainer` yourself in a test, do the same.
   - **Secrets:** use `InMemorySecureStore` (Core) instead of the Keychain in tests.
   - **"Syncs later" tests:** `StaticConnectivityMonitor` is fixed. Enqueue with an offline `SyncEngine`, then create an online `SyncEngine` over the **same** `InMemoryPendingOperationStore` and call `drain()`. See `reference-offline-paged/Tests`.
5. **Bug fixes:** write the failing test first, watch it fail, then fix.
6. **Quality gate** (when the project has `.tezca-quality/`): run `./quality coverage`. It fails when the lines you changed are less than 70% covered (IOS-TEST-001) and lists the uncovered lines in `quality-reports/coverage/diff-coverage.json`. Cover them with tests that **assert** results; a test that only calls code raises the number without protecting anything, and mutation testing (`./quality mutation`, IOS-TEST-003) exposes exactly that. Never delete, skip or weaken a failing test to get green. The `validate-tests` skill has the loop, and how to write snapshot tests for Content views when `gates.snapshots.enabled` is on.

## Output
List the tests added per layer and the run result, with the counts from `Test run with N tests … passed`. If something can't be tested yet (e.g. a missing fake for a third-party SDK), say what's needed.
