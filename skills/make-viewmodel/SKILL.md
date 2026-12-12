---
name: make-viewmodel
description: "Create or update a ViewModel in a SwiftUI iOS app (tezca-ios-development). It is an @MainActor @Observable final class that calls use cases, holds the screen's state (LoadState or form fields) and presentation logic, and exposes intents the screen calls from .task, .refreshable or buttons. There are three variants: read-only/observe, form with validation, and searchable paginated list. It uses async/await with no stored Tasks or Combine sinks, Factory default injection, and is testable with fakes. In KMP mode it can adapt a Kotlin SDK ViewModel. Use it whenever the user wants a ViewModel, presentation logic, screen state, form validation, search or pagination logic in SwiftUI, or wants to replace ObservableObject/@Published/Combine code, even if they don't say 'ViewModel'."
---

# make-viewmodel: state and intents for one screen

The ViewModel turns use-case results into what the screen draws and turns user actions into use-case calls. It holds presentation logic: which state to show, field errors, enabling buttons, pagination. Business rules belong in use cases. Read `../ios-architecture/SKILL.md` (§3 state, §4 concurrency) first.

**References** (compiled and tested), all in `../ios-architecture/assets/reference-feature/NotesFeature/Presentation/`:

| Variant | Use for | Reference |
|---|---|---|
| **read-only / observe** | details, dashboards, offline lists | `NoteList/NoteListViewModel.swift` |
| **form** | create, edit, login, register | `CreateNote/CreateNoteViewModel.swift` |
| **list-search** | server search, infinite scroll | `NoteSearch/NoteSearchViewModel.swift` |

## Rules that apply to every variant
- **Declaration:** `@MainActor @Observable final class <Screen>ViewModel` in `Presentation/<Screen>/`. Import `Core`, `FactoryKit`, `Observation`. Never import SwiftUI (bindings come from `@Bindable`/`@State` in the screen), the SDK, Networking or Database.
- **Dependencies:** only use cases, injected through `init` with Factory defaults: `init(getProfile: GetProfileUseCase = Container.shared.getProfileUseCase())`. Never inject repositories or data sources: if logic is needed, it belongs in a use case.
- **State visibility:** read-only state is `private(set) var`. Form fields the user edits are plain `var`. Use `@ObservationIgnored` for private stored values the UI never reads, such as `page`, `hasMore` or injected use cases if you make them `var`.
- **Async work:**
  - Methods are `async`, and the screen drives them: `.task { await vm.start() }`, `.task(id: vm.loadID)`, `.task(id: vm.query)`, `.refreshable { await vm.refresh() }`, `Task { await vm.save() }`.
  - **No stored `Task`, no `AnyCancellable`, no `sink { self … }`.** SwiftUI cancels `.task` when the screen disappears, so there are no retain cycles and no duplicated subscriptions on re-appear.
  - **Restart** a stream after an error by incrementing `loadID`.
  - **Debounce search** with `try await Task.sleep(for:)` at the start of a method driven by `.task(id: query)`.
- **Errors:** convert with `AppError(error)` and put the result in state.
  - **Field errors:** map validation codes (`AppError.validation(field:reason:)`) to localized messages with `String(localized: "<feature>.<screen>.<reason>", bundle: .module)`.
  - **Others:** keep the `AppError` and let `ErrorView` / `AppError.userMessage` describe it.
- **Navigation and events:** don't hold a router. Expose a one-shot result instead (`private(set) var createdNote: Note?`, `loggedInUser`), and the screen reacts in `.onChange`. For several outcomes, use `private(set) var event: Event?` with `func consumeEvent()`.
- **No `deinit` work is needed** because nothing is stored to cancel.

## Steps
1. **Gather what the screen needs.** Read the use cases it needs (create missing ones with `make-usecase`). Ask, or infer from the design:
   - what the screen shows
   - what the user can do
   - what happens on success or failure
2. **Pick the variant.** If you're updating an existing ViewModel, keep its variant and add intents.
3. **Write the ViewModel** following the reference for that variant:
   - **read-only:** `private(set) var state: LoadState<Value> = .loading`.
     - `start()` observes or loads; for offline-first data, it observes and refreshes concurrently (`async let`) as `NoteListViewModel` does.
     - Also add `refresh()` and `retry()`.
   - **form:**
     - Fields as `var`; clear their errors in `didSet`.
     - A computed `canSubmit`, plus `isSaving`, `error` and a result property.
     - `submit()`/`save()` guards against double taps.
     - **Edit forms:** `load(id:)` fills the fields first; keep `original` to compute `hasChanges`.
   - **list-search:** `query`, `state`, `isLoadingMore`, `search()`, `loadMoreIfNeeded(currentItem:)`, with de-duplication by `id`.
4. **KMP SDK exposes ViewModels** (`"exposes": "viewmodels"`): write a thin `@Observable` adapter that collects the SDK ViewModel's state flow through `KMPBridge` in `start()` and forwards intents. See the `kmp-bridge` skill. Don't duplicate the SDK's logic.

## Verify
- **Build.**
- **Tests:** offer ViewModel tests via `make-tests`. The reference tests construct the ViewModel with use cases over fake repositories, `await vm.start()` / `await vm.save()`, then assert on state. This works because the methods are plain `async`.
- **Quality gate** (when the project has `.tezca-quality/`): run `./quality quick` and fix what it reports with the `validate-quality` skill before you report. Most relevant: IOS-ARCH-005 (`@MainActor @Observable final class`), IOS-ARCH-006 (use cases only), IOS-ARCH-007 (no stored Tasks), IOS-ARCH-016 (no SwiftUI import).

## Output
List the state shape, the intents, how each maps to use cases, and the events the screen must handle. Next: `make-screen`.
