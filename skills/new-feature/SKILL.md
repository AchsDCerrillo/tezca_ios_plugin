---
name: new-feature
description: Create a new feature module in a SwiftUI iOS app set up with tezca-ios-development. It adds a NameFeature target and test target to the local Swift package, a route enum in Navigation, a destinations entry point, Factory DI registrations, a String Catalog, and wires it all into AppFeature. Use it whenever the user wants a new module, a new feature area or a new 'section' of the app (onboarding with registration and login, payments, user profile, settings, any product area), or asks to split a feature into its own module, even if they just say 'start the payments part' or 'create the onboarding'. It takes the feature (module) name.
---

# new-feature: one module per product area

A feature module holds everything for one product area: its data layer, domain, ViewModels and screens. Examples:
- `Onboarding`: welcome → register → login → hand-off to home
- `Payments`: paywall, checkout, receipts
- `UserProfile`: profile, edit profile, settings

Modules never import each other, so they can be built, tested and changed independently (see `../ios-architecture/SKILL.md` §1).

## Steps

1. **Read the config.** Read `.tezca-ios.json`. If it's missing, the project hasn't been set up; run `start-ios` first.

2. **Choose the name.** Pick a short noun for the product area: `onboarding`, `payments`, `user-profile`. The script turns it into `OnboardingFeature`, `PaymentsFeature`, `UserProfileFeature`.
   - **Check existing features first.** Look at `features` in `.tezca-ios.json`. If an existing feature should own the new screens instead, say so and use `make-screen` in that feature.
   - **Signals to split.** Separate modules make sense when the parts have different owners or release cadence, or when one area is large enough to need its own tests.

3. **Run the script.** It is idempotent and never overwrites existing files:
   ```bash
   python3 <skill-dir>/scripts/add_module.py --root <project-root> --name <name> [--flow-root unauthenticated|authenticated]
   ```
   `--flow-root` makes the feature's `.root` the first screen of that flow, replacing the placeholder in `AppRoots`. Use it for `onboarding` (unauthenticated) or the home feature (authenticated).
   It creates:

   | File | Content |
   |---|---|
   | `Packages/Sources/<Name>Feature/DI/Container+<Name>.swift` | `Container` extension with the datasources / repositories / usecases markers |
   | `Packages/Sources/<Name>Feature/Navigation/<Name>Destinations.swift` | the module's public UI entry point; `.root` shows a placeholder until the first screen exists |
   | `Packages/Sources/<Name>Feature/Resources/Localizable.xcstrings` | the module's strings |
   | `Packages/Sources/Navigation/Routes/<Name>Route.swift` | `enum <Name>Route { case root }` |
   | `Packages/Tests/<Name>FeatureTests/` | an empty Swift Testing suite |

   It also wires the module in:
   - **`Package.swift`:** adds the target (with Networking / Database / GRDB / KMPBridge + SDK dependencies according to the config), the test target, and the AppFeature dependency.
   - **`AppRoute`:** adds `case <name>(<Name>Route)`.
   - **`AppDestinations`:** adds the forwarding case.
   - **`.tezca-ios.json`:** adds the name to `features`.

4. **Build** with the `<App>` scheme. The placeholder screen keeps it compiling. If a marker is missing, the script stops and names it; restore it as described in ios-architecture and run again.
   With validators installed (`.tezca-quality/`), also run `./quality quick`: the new target must respect IOS-ARCH-017 in `Package.swift` (it depends only on infrastructure, never on another feature). The new test target is picked up by `./quality test` automatically.

5. **Plan the screens with the user.** Example for onboarding:
   - Welcome (`.root`)
   - Register (form)
   - Login (form)
   - Forgot password

   Also decide which flow the feature lives in:
   - Onboarding is the root of the `.unauthenticated` flow: pass `--flow-root unauthenticated`. Once a session exists, make `AppBootstrap.initialFlow()` return `await OnboardingSession.hasSession() ? .authenticated : .unauthenticated` (see `../ios-architecture/assets/reference-auth/`).
   - Home is the root of `.authenticated`.
   - Anything else is pushed from another screen.

   Then build each screen with `make-screen`, which creates the data, domain and presentation layers it needs.

## Output

Report:
- the module name and the files created or updated
- where its routes live
- which flow it belongs to
- the screens to build next with `make-screen`, starting with the entry screen that replaces the placeholder
