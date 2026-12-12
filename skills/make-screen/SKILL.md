---
name: make-screen
description: Create or update a complete SwiftUI screen in an iOS app (tezca-ios-development) end to end. It writes every layer the screen needs (Alamofire remote data source, local DAO/data source, offline-first or remote-only repository, use cases, @Observable ViewModel) and the UI (Screen + stateless previewable Content, theme tokens, StateView, String Catalog strings), then wires the route, destinations and DI and verifies the build. Use it whenever the user asks for a screen, page, view, form, list, detail, flow step or 'the UI for X' in an iOS app, gives a Figma/screenshot/description of a screen, or wants a feature working from API to UI, even if they only describe what the user should see.
---

# make-screen: from API to pixels

This is the orchestrator. It decides which layers the screen needs, builds the missing ones with the dedicated skills, then writes the UI and wires it. Read `../ios-architecture/SKILL.md` first.

**Reference** (compiled): `../ios-architecture/assets/reference-feature/NotesFeature/`. It has three screens, each with its full stack:
- `NoteListScreen`: offline list
- `CreateNoteScreen`: form presented as a sheet
- `NoteSearchScreen`: searchable paginated list

## 1. Understand the screen
**Shortcut for login / register / session screens:** start from `../ios-architecture/assets/reference-auth/`. It's remote-only, so skip make-database and the outbox. Adapt its files to the user's contract instead of reading every make-* skill, then wire `AppBootstrap` as its `AppFeature/AppBootstrap.swift` shows: the token provider registration and `initialFlow()`. `--flow-root` only updates `AppRoots`.

- **Gather inputs.** Collect what the screen shows, user actions, the data contract (endpoint + JSON sample), offline needs, where it's reached from (push, sheet, root of a flow or tab) and where it goes next. If there's a Figma link or screenshot, use it, mapping colors and fonts to theme tokens (never to literals).
- **Check the config.** Read `.tezca-ios.json`. Pick the feature module and create it with `new-feature` if it's missing.
- **Choose the module.** If the user names a feature, use it. Otherwise put the screen in the existing feature that owns the data, or create a feature with `new-feature` when it's a new product area, and say which you chose.
- **Look for existing code.** Search for existing pieces (use cases, repository methods, DTOs) before creating new ones. An "update the X screen" request edits in place.

## 2. Build the layers (skip what exists)

| Need | Skill | Skip when |
|---|---|---|
| HTTP call | `make-api` | KMP mode with an SDK use case for it; or the data is local-only |
| local storage | `make-database` | remote-only (user said no offline, or search/auth/payments) |
| repository | `make-repository` | KMP mode (the SDK has it) |
| use case(s) | `make-usecase` | never: ViewModels only talk to use cases |
| ViewModel | `make-viewmodel` | never |

Follow each skill's steps in order: api → database → repository → usecase → viewmodel. Build after the data layer so errors surface close to their cause.

## 3. Write the UI

Create `Presentation/<Screen>/<Screen>Screen.swift` with two views plus previews (copy the shape of `NoteListScreen.swift` / `CreateNoteScreen.swift`):

```swift
struct <Screen>Screen: View {                       // owns the ViewModel, connects navigation
    @State private var viewModel = <Screen>ViewModel()
    @Environment(Router.self) private var router
    var body: some View {
        <Screen>Content(state: viewModel.state, onRetry: viewModel.retry, onSelect: { router.push(.<feature>(.detail(id: $0.id))) })
            .task(id: viewModel.loadID) { await viewModel.start() }
    }
}

struct <Screen>Content: View {                      // stateless: plain values + closures → previewable
    @Environment(\.appTheme) private var theme
    let state: LoadState<[Item]>
    let onRetry: () -> Void
    let onSelect: (Item) -> Void
    var body: some View { StateView(state: state, onRetry: onRetry) { items in … } }
}

#Preview("Content") { NavigationStack { <Screen>Content(state: .content([...]), onRetry: {}, onSelect: { _ in }) } }
#Preview("Error") { <Screen>Content(state: .error(.network(.offline)), onRetry: {}, onSelect: { _ in }) }
```

**Screen parameters.** If the screen needs input (e.g. an id), pass it from the route: `case detail(id: String)` → `<Screen>Screen(id: id)` → `@State private var viewModel: <Screen>ViewModel`, initialized in `init(id:)` as `_viewModel = State(initialValue: <Screen>ViewModel(id: id))`.

**UI rules:**
- **Theme:** use `theme.colors/spacing/typography/radius` only. Reuse `StateView`, `EmptyStateView`, `PrimaryButton` and `AppTextField`. Add a component to DesignSystem only if two features will use it.
- **Forms:** read `@Environment(AppNavigator.self) private var navigator` for flow switches and `@Environment(Router.self) private var router` for push/dismiss. Use `$viewModel.field` bindings, `.disabled(!viewModel.canSubmit)`, and `PrimaryButton(isLoading:)`. Show errors with `.alert(…, presenting: viewModel.error)`. React to the result with `.onChange(of: viewModel.result)` (dismiss, push, or `navigator.switchTo(.authenticated)` after login).
- **Lists:** use `List`/`LazyVStack` with stable `id`s, `.refreshable` for pull-to-refresh, and `.searchable(text: $viewModel.query)` + `.task(id: viewModel.query)` for search.
- **Accessibility:** icon-only buttons get a `Label` or `.accessibilityLabel`. Support Dynamic Type through theme fonts, and avoid fixed heights for text.
- **Naming:** don't name a property `body` in a View; use `text` or `content`.

**Strings.** Add every visible string to `Resources/Localizable.xcstrings` as `<feature>.<screen>.<element>`, with `en` plus every language already present in the app (check the other catalogs; DesignSystem ships `en` + `es`). Use `Text("key", bundle: .module)` / `String(localized: "key", bundle: .module)`.

## 4. Wire it
1. **Route:** add a case to `Packages/Sources/Navigation/Routes/<Feature>Route.swift` above `// tezca-ios:<feature>-routes`. Associated values must be `Hashable & Sendable`, e.g. `case detail(id: String)`.
2. **Destination:** add a case in `<Feature>Destinations.view(for:)` above `// tezca-ios:<feature>-destinations`.
   - **Entry screen:** if this is the feature's entry screen, point `.root` at it and **delete `<Feature>PlaceholderScreen`**.
   - **Other screens:** if it isn't the entry screen and `.root` is still a placeholder, keep the placeholder, add its own route, and make it reachable: push it from an existing screen, or (only when there's no other entry point yet) show it as the flow root in `AppRoots`. Say which you chose.
3. **Flow root (if needed):** replace the placeholder in `AppFeature/AppRoots.swift` with `<Feature>Destinations.view(for: .root)`, plus `import <Feature>Feature` at the `// tezca-ios:feature-imports` marker.
4. **DI:** check that every new data source, repository and use case is registered in `DI/Container+<Feature>.swift`.
5. **App-wide wiring:** if the screen introduced sync handlers or database models, check they're registered in `AppBootstrap` / `AppDatabaseModels`.

## 5. Verify
Run these and fix everything before reporting:
```bash
xcodebuild -project <App>.xcodeproj -scheme <App> -destination 'platform=iOS Simulator,id=<SIM_ID>' build
xcodebuild -project <App>.xcodeproj -scheme <Feature>FeatureTests -destination 'platform=iOS Simulator,id=<SIM_ID>' test
```
Offer `make-tests` for the new ViewModel and use cases if none were written.

**Quality gate** (when the project has `.tezca-quality/`): run `./quality check`, which adds format, lint, the IOS-ARCH rules, differential coverage of what you changed and the policy check to the build and tests above. Fix findings with `validate-quality` (architecture, lint) and `validate-tests` (tests, coverage), at most two rounds, then report what still fails instead of calling the screen done.

## Output
- **Layers:** list each one created or updated (with its file), noting what was reused.
- **Navigation:** how to navigate to the screen (`router.push(.<feature>(.x))`).
- **Strings:** which strings were added.
- **Follow-ups:** anything the user must supply, such as real endpoint details or missing designs.
