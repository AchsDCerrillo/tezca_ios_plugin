---
name: make-navigation
description: Add or change navigation in a SwiftUI iOS app built with tezca-ios-development. Covers typed routes per feature (AppRoute + FeatureRoute), push/pop with NavigationStack through the @Observable Router, sheets and full-screen covers, switching between launch/unauthenticated/authenticated flows (login and logout), tab bars with one stack per tab, deep links and universal links, cross-feature navigation without importing other modules, and passing results back. Use it whenever the user wants to navigate, go to, open, present, push, pop, dismiss, add tabs, handle a deep link, redirect after login/logout, or connect two screens or modules, even if they just say 'when I tap X go to Y'.
---

# make-navigation: typed routes, one Router per stack

Navigation state lives in `Navigation` (`AppRoute`, `<Feature>Route`, `Router`, `AppNavigator`, `RoutedStack`) and is rendered by `AppFeature` (`AppDestinations`, `AppRoots`, `AppRootView`). Read `../ios-architecture/SKILL.md` §7 first.

## Recipes

**Push or present a screen** (the most common case):
1. Add the route case to `Navigation/Routes/<Feature>Route.swift`, e.g. `case detail(id: String)`. Associated values must be `Hashable & Sendable`: pass IDs, not whole models, so routes stay small and restorable.
2. Map it in `<Feature>Destinations.view(for:)`: `case let .detail(id): NoteDetailScreen(id: id)`.
3. Navigate from a screen:
   - **Push:** `router.push(.<feature>(.detail(id: note.id)))`.
   - **Sheet:** `router.present(.<feature>(.create))`.
   - **Full-screen cover:** `router.presentFullScreen(...)`.
   - **Back / dismiss:** `router.pop()`, `router.dismiss()`.
   - **Reset:** `router.popToRoot()`, `router.replace(with:)`.

   ViewModels never navigate. They expose a result or event, and the screen reacts in `.onChange`.

**Cross-feature navigation:** use the same call with the other feature's route, e.g. `router.push(.payments(.paywall))`. The other module is never imported, because routes live in `Navigation`.

**Login / logout:**
- Read the navigator in the screen with `@Environment(AppNavigator.self) private var navigator`.
- **After login:** `navigator.switchTo(.authenticated)`. **On logout:** clear the session (use case), then `navigator.switchTo(.unauthenticated)`. Switching resets both routers.
- **Launch:** decide the first flow in `AppBootstrap.initialFlow()` through the session feature's public facade, e.g. `return await OnboardingSession.hasSession() ? .authenticated : .unauthenticated` (see `../ios-architecture/assets/reference-auth/`). Feature `Container` properties are internal, so AppFeature can't call them directly.
- **Expired session:** the screen that receives `AppError.unauthorized` from a refresh calls `navigator.switchTo(.unauthenticated)`, or `AppRootView` can observe a session stream.

**Tabs (one stack per tab):**
1. Add a `TabView` as the authenticated root in `AppRoots.authenticated()`, using `Tab("…", systemImage: …, value: AppTab.x) { RoutedStack(router: routers.x, destination: AppDestinations.view(for:)) { XDestinations.view(for: .root) } }`.
2. Keep `@State` routers for each tab in a small `@Observable` `TabRouters` in AppFeature, and keep the selected tab there too.
3. To jump to a tab and push, set the tab, then `routers.x.push(...)`. This matches the old `MainCoordinator` behaviour, without one method per destination.

**Deep links:**
1. Parse the URL into `[AppRoute]` in an `AppDeepLinkParser` (AppFeature, unit-testable).
2. In `AppRootView`, add `.onOpenURL { url in if let routes = AppDeepLinkParser.parse(url) { navigator.authenticatedRouter.replace(with: routes) } }`.
3. Register the URL scheme in the app target build settings, or associated domains for universal links.

**Return a result to the previous screen:**
- **Preferred:** let both screens read the same repository stream, so the list updates by itself after the create screen saves (that's how Notes works).
- **Otherwise:** pass a closure through the destination (`case pickColor` → `ColorPickerScreen(onPick: …)`), and have the presenting screen own the callback.

## Rules
- **No new switches elsewhere.** Every new route needs a case in its `<Feature>Destinations` switch; the compiler enforces it. Don't add `default:` branches.
- **No `NavigationView`** (deprecated) and no `NavigationLink(destination:)` with inline views. Use `NavigationLink(value: AppRoute)` or router calls, so all destinations stay in one place.
- **Builder for modals:** sheets and covers go through the same `AppDestinations` builder, and each gets its own `NavigationStack`, provided by `RoutedStack`.

## Verify
Build the app. For deep links or flow logic, add a unit test with `make-tests`; `Router` and `AppNavigator` are plain `@MainActor` classes.

**Quality gate** (when the project has `.tezca-quality/`): run `./quality quick` and fix what it reports with the `validate-quality` skill before you report. Most relevant: IOS-ARCH-013 (no `NavigationView`), IOS-ARCH-006 (ViewModels never hold a `Router`), IOS-ARCH-001 (navigate to another feature through its route, never by importing it).
