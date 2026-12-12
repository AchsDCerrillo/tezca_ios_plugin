---
name: make-database
description: Create or update local storage for a feature in a SwiftUI iOS app (tezca-ios-development). It writes the entity, the DAO and the a NameLocalDataSource with reactive AsyncStream observation, using whichever database the project picked (SwiftData @Model with @ModelActor DAOs, Core Data .xcdatamodeld with CoreDataStack, or GRDB records with migrations and ValueObservation), and registers models or migrations with the app. Use it whenever the user wants to save, cache, persist or store data on the device, add a table, entity or model, change a schema or migration, make a screen work offline, or query local data in an iOS app, even if they don't name the database.
---

# make-database: the local data source

Local storage is the app's single source of truth for anything that should survive offline. Repositories observe it, and refreshes write into it. Read `../ios-architecture/SKILL.md` first, especially §4 (concurrency) and §6 (offline-first).

## Before you start
1. **Read the config.** Read `.tezca-ios.json` → `database`.
   - **`none`:** ask which database to add, then add the `Database` target from `start-ios`'s templates (`assets/templates/packages/Sources/Database<Kind>`), register it in AppBootstrap like `scaffold.py` does, and update the config.
   - **Small preferences** (flags, last-selected tab, onboarding-seen): suggest `@AppStorage` / `UserDefaults` behind a small protocol instead of a table.
   - **Secrets** (tokens, passwords): use the Keychain, never the database.
2. **Decide the entity's fields.** Mirror the domain model, plus local-only fields:
   - `isPendingSync` (an unsent local change, needed for offline writes)
   - optionally `lastSyncedAt` for freshness rules
3. **Update, don't duplicate.** If the feature already has an entity or DAO for this data, extend it.

## Steps (by database)

**SwiftData** (reference: `../ios-architecture/assets/reference-feature/NotesFeature/Data/Local/`):
1. **Entity:** `Data/Local/<Item>Entity.swift` is a `@Model final class <Item>Entity` with `@Attribute(.unique) var id`. Add a convenience `init(_ domain:)`, plus `toDomain()` / `update(from:)` mappers (they can live in `Data/Repository/<Item>Mappers.swift`).
2. **Model list:** in the same file (or `<Name>Models.swift`), `public enum <Name>Models { public static var all: [any PersistentModel.Type] { [<Item>Entity.self, …] } }`. Add new entities to the existing list.
3. **DAO:** `@ModelActor actor <Name>Dao` with `fetchAll`, `upsert`, `replaceSynced(with:)`, `delete(id:)` and similar.
   - It works on `modelContext` and **returns domain structs**: `@Model` objects aren't Sendable and must never leave the actor.
   - Call `try modelContext.save()` after writes.
4. **Local data source:** a `protocol <Name>LocalDataSource: Sendable` plus `struct Default<Name>LocalDataSource(database: AppDatabase)`.
   - It creates the DAO with `database.container`.
   - `observeX()` = `changes.observe { try await dao.fetchAll() }`.
   - Every write goes through a helper that calls `changes.notify()` and maps errors to `AppError.storage`.
5. **Register with the app:** in `AppFeature/AppDatabaseModels.swift`, add `import <Name>Feature` and `<Name>Models.all,` below `// tezca-ios:database-models`.
6. **Schema changes:** SwiftData migrates lightweight changes automatically (new optional or defaulted properties, new entities). For renames or type changes, add a `VersionedSchema` + `SchemaMigrationPlan` and explain why it's needed.

**GRDB** (reference: `../ios-architecture/assets/variants/grdb/`):
1. **Record:** `struct <Item>Record: Codable, FetchableRecord, PersistableRecord, Sendable`, with `databaseTableName` and a `Columns` enum.
2. **Migrations:** `public enum <Name>Migrations: DatabaseMigrationsProvider` registers `"<feature>.v1"`, `"<feature>.v2"`, …
   - **Never edit a migration that has shipped. Always add a new one.** (`eraseDatabaseOnSchemaChange` is on in DEBUG only.)
   - Add `<Name>Migrations.self,` below `// tezca-ios:database-migrations` in `AppDatabaseModels.swift`.
3. **Local data source** takes `database: AppDatabase`:
   - **Observe:** `ValueObservation.tracking { … }.values(in: database.reader)`, wrapped into an `AsyncThrowingStream` that maps to domain models.
   - **Write:** `try await database.writer.write { db in … }`, with errors mapped to `.storage`.

**Core Data** (reference: `../ios-architecture/assets/variants/coredata/`):
1. **Model file:** `Resources/<Name>.xcdatamodeld/<Name>.xcdatamodel/contents` (XML). Use entity names ending in `Entity`, `codeGenerationType="class"`, and a uniqueness constraint on `id`.
   - **Model changes:** for anything beyond lightweight changes, add a new model version and set it as current. Explain that to the user.
2. **Stack:** each feature has its own `CoreDataStack(modelName: "<Name>", bundle: .module)` (a singleton in DI). Expose an internal `<Name>TestBundle` so tests can build an in-memory stack.
3. **Local data source:** `stack.read { context in … }` / `stack.write { context in … }`.
   - Managed objects stay inside those closures and only domain structs come out.
   - `stack.changes.observe { … }` gives the stream.

## DI

Below `// tezca-ios:<feature>-datasources` in `DI/Container+<Name>.swift`:
```swift
var <name>LocalDataSource: Factory<any <Name>LocalDataSource> {
    self { Default<Name>LocalDataSource(database: self.appDatabase()) }.singleton   // SwiftData / GRDB
    // Core Data: self { Default<Name>LocalDataSource(stack: CoreDataStack(modelName: "<Name>", bundle: .module)) }.singleton
}
```
Add `import Database` if it's missing.

## Verify
1. **Build** the app scheme.
2. **Tests:** the reference tests show the two that matter most: "observe emits after writes" and "refresh keeps pending rows". Use an in-memory store: `AppDatabase.inMemory(<Name>Models.all)` / `.inMemory(migrations:)` / `CoreDataStack(…, inMemory: true)`. Offer to add them via `make-tests`.
3. **Quality gate** (when the project has `.tezca-quality/`): run `./quality quick` and fix what it reports with the `validate-quality` skill before you report. Most relevant: IOS-ARCH-010 (SwiftData only in `Data/Local`, DAOs are `@ModelActor actor`), IOS-ARCH-009 (entities never leave the data layer), IOS-ARCH-008 (no `@unchecked Sendable`).

## Output
Name the entity, its fields (marking local-only ones), the DAO and data source methods, and where it's registered. Next step: `make-repository` to combine it with the remote data source.
