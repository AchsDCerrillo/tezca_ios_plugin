# Rule catalog and how it's enforced

The machine-readable catalog is `.tezca-quality/rules.json` in each project (template in `assets/project/.tezca-quality/rules.json`). This page explains how each rule is checked and where the limits are.

## Contents
1. How architecture rules are checked
2. Architecture rules (IOS-ARCH)
3. UI, build, test, dependency and policy rules
4. Exceptions, public facades and the baseline
5. What is reviewed, not automated

## 1. How architecture rules are checked

`tezca-arch-extract` (a SwiftPM tool on swift-syntax, pinned with `exact:`) parses every Swift file under `layout.sourcesRoot`, `layout.testsRoot` and `layout.appSources` and writes facts: imports, type declarations (attributes, modifiers, inheritance, stored properties, init parameters with defaults), referenced type names, member-access chains, `@unchecked Sendable`, public top-level declarations and `extension Container`. `swift package dump-package` gives the target graph. The rules in `bin/qlib/arch.py` evaluate those facts; they're plain Python so they're unit-tested in the plugin without a Swift toolchain.

A file's module is the first folder under `sourcesRoot` (`Packages/Sources/NotesFeature/...` → `NotesFeature`), its layer the next one (`Data`, `Domain`, `Presentation`, `Navigation`, `DI`, ...). Feature modules end with `featureSuffix` and aren't `compositionRoot`.

## 2. Architecture rules

| ID | Fails when | Allowed |
|---|---|---|
| IOS-ARCH-001 | a feature (or its tests) imports another feature | its own module |
| IOS-ARCH-002 | an infrastructure module imports a feature | AppFeature and the app target |
| IOS-ARCH-003 | `Domain/` imports SwiftUI, UIKit, SwiftData, CoreData, GRDB, Alamofire, Networking, Database, DesignSystem, Navigation, Combine, KMPBridge or the SDK | KMP mode: `Domain/UseCase` wrappers may import the SDK and KMPBridge |
| IOS-ARCH-004 | Core, Networking, Database or KMPBridge import UI modules | — |
| IOS-ARCH-005 | a `…ViewModel` isn't `@MainActor @Observable final class` | — |
| IOS-ARCH-006 | a ViewModel stores or takes a Repository, DataSource, Dao, APIClient, Endpoint, ModelContext/Container, GRDB queue/pool, URLSession, Router or AppNavigator; resolves a non-use-case from `Container.shared`; or its file imports Alamofire, SwiftData, CoreData, GRDB, Networking, Database, KMPBridge or the SDK | use cases; KMP with `exposes: viewmodels` may import the SDK for adapters |
| IOS-ARCH-007 | a ViewModel stores a `Task` or `AnyCancellable` | — |
| IOS-ARCH-008 | `@unchecked Sendable` in non-test code | approved exceptions (internally locked types) |
| IOS-ARCH-009 | `Domain/`, `Presentation/` or `Navigation/` names a type declared in the same feature's `Data/` (DTOs, entities, records, data sources, Default…Repository) | — |
| IOS-ARCH-010 | `import SwiftData` outside `Data/Local`, the Database module or AppFeature; `@Model` outside `Data/Local`/Database; a SwiftData `…Dao` that isn't an actor; a `@Model` type used outside the data layer | tests |
| IOS-ARCH-011 | a feature declares a public top-level type other than `…Destinations`, `…Models`, `…Migrations`, `…Sync` | names in `publicFacades` |
| IOS-ARCH-012 | `extension Container` outside a `DI/` folder | AppFeature (AppBootstrap) |
| IOS-ARCH-013 | `NavigationView` | — |
| IOS-ARCH-014 | `DispatchQueue.main…` | tests |
| IOS-ARCH-015 | KMP mode: the SDK module imported outside KMPBridge, AppFeature, a feature's `Data/`, `DI/` or `Domain/UseCase` | SDK ViewModel adapters when `exposes: viewmodels` |
| IOS-ARCH-016 | a ViewModel's file imports SwiftUI | — |
| IOS-ARCH-017 | `Package.swift`: feature → feature, infrastructure → feature/AppFeature, or a feature depending on a product outside `allowedFeatureProducts` | infrastructure modules, FactoryKit, GRDB, Kingfisher, NukeUI, Lottie, the SDK |

Form ViewModels keep plain `var` fields for `$viewModel.title` bindings; none of these rules looks at that, so forms aren't penalized.

## 3. Other rules

| ID | Check | Tool |
|---|---|---|
| IOS-UI-001 | color literals and fixed font sizes in `…Feature/Presentation` | SwiftLint custom rules |
| IOS-UI-002 | `.localizedDescription` in Presentation | SwiftLint custom rule |
| IOS-FMT-001 | SwiftFormat `--lint` | SwiftFormat |
| IOS-LINT-001 | SwiftLint `--strict` (every warning fails) | SwiftLint |
| IOS-BUILD-001 | compiler warnings whose file is in the project's own sources | xcresult build results |
| IOS-TEST-001 | changed executable lines covered ≥ `gates.diffCoverageMin` (70 for mobile) | xccov per-file archive |
| IOS-TEST-002 | test failures, build errors, no tests, no result bundle | xcodebuild, xcresulttool |
| IOS-TEST-003 | mutation score = killed / (killed + survived + no-coverage) ≥ `gates.mutation.minScore` | Muter (report-only until enforced) |
| IOS-TEST-004 | snapshot mismatches; changed `__Snapshots__` references | swift-snapshot-testing, policy check |
| IOS-DEP-001 | every `.package(url:)` pinned in a committed `Package.resolved`; no branch-tracking; Dependabot covers swift and github-actions | text checks |
| IOS-POLICY-001 | any change to `protectedPaths`; anything that loosens a gate, disables or removes a rule, adds an exception or facade, grows the baseline, turns off version pinning; new inline `swiftlint:disable` / `swiftformat:disable` | git diff vs the trusted base |

The change that introduces the validators has no policy at its base to compare with, so the policy step passes it with a note (bootstrap); that PR is reviewed through CODEOWNERS like any protected change.

Differential coverage counts only lines that changed against the merge-base **and** that the compiler marked executable. A changed source file that the test run never loaded counts as fully uncovered. With no executable change the step is N/A, never 100%.

## 4. Exceptions, facades and the baseline

`.tezca-quality/exceptions.json`:

```json
{
  "publicFacades": ["OnboardingSession"],
  "exceptions": [
    {"rule": "IOS-ARCH-008", "path": "Packages/Sources/Database/CoreDataStack.swift", "symbol": "CoreDataStack",
     "reason": "serializes access to NSPersistentContainer internally", "approvedBy": "Alejandro, 2026-12-12"}
  ]
}
```

An exception without `reason` and `approvedBy` is ignored. `path` accepts globs. Adding entries is a policy change: CI fails it unless a human applies the `quality-policy-approved` label, and CODEOWNERS routes it to an owner.

`.tezca-quality/arch-baseline.json` records findings that already existed when the validators arrived (`./quality baseline --write-arch-baseline`). They match on rule + path + evidence (no line numbers, so edits don't break the match), stay visible in every report and don't block. New findings do. The baseline should only shrink; growing it is a policy change.

## 5. Reviewed, not automated

IOS-REVIEW-001…004 (one job per use case, offline-first semantics, route shape, every string in the String Catalog) need judgment. The `ios-architect` agent reviews them; repository tests from make-tests cover the offline behavior.
