---
name: make-repository
description: Create or update a repository in a SwiftUI iOS app (tezca-ios-development). It combines the remote (Alamofire) and local (SwiftData, Core Data or GRDB) data sources behind a protocol, offline-first by default (observe the local cache, refresh from the server, write locally first and sync later through the SyncEngine outbox), with DTO/entity/domain mappers, or remote-only when the user says no offline support. Use it whenever the user wants a repository or data layer for some data, wants data to sync, cache or work offline, wants to merge API and database results, or asks for 'the data part' of a feature, even if they don't say 'repository'.
---

# make-repository: one source of truth per kind of data

The repository hides where data comes from. Use cases ask it questions and give it commands. Inside, it decides between local storage and the server and keeps them in sync. Read `../ios-architecture/SKILL.md` first, especially §6 (offline-first).

**References** (compiled and tested):
- offline-first: `../ios-architecture/assets/reference-feature/NotesFeature/Data/Repository/DefaultNotesRepository.swift` + `Data/Sync/NotesSyncHandler.swift`
- remote-only: `…/Data/Repository/DefaultNotesSearchRepository.swift`
- protocols: `…/Domain/Repository/`

## Decide the mode first

| User says / data is | Mode | Needs |
|---|---|---|
| (default) lists, details, anything the user reads again | **offline-first** | make-api + make-database |
| "no offline", "online only", "don't cache", search results, auth (login/register/refresh), payments, one-time codes | **remote-only** | make-api |
| device-only data (drafts, settings, history) | **local-only** | make-database |

- **Missing data sources:** create them first with `make-api` / `make-database`.
- **KMP mode:** the SDK already contains repositories. Don't recreate them in Swift: go to `make-usecase` and wrap the SDK use case, unless this data is native-only.
- **Update, don't duplicate.** If a repository for this data exists, add methods to it.

## Steps

1. **Protocol** in `Domain/Repository/<Name>Repository.swift`: `protocol <Name>Repository: Sendable` in domain terms only, with no DTOs or entities.
   - `observeX() -> AsyncThrowingStream<[X], any Error>` for anything the UI shows and that can change
   - `getX(id:) async throws -> X` for one-shot reads
   - `refresh() async throws` / `refresh(id:)` to pull from the server
   - commands: `create…`, `update…`, `delete…`
2. **Mappers** in `Data/Repository/<Item>Mappers.swift`: `DTO.toDomain()`, `Entity.toDomain()`, `Entity.update(from:)`, `Domain.to<Action>Request()`. Keep mapping out of data sources and ViewModels.
3. **Implementation** is `struct Default<Name>Repository: <Name>Repository`.
   - **Offline-first** (follow `DefaultNotesRepository`):
     - `observeX()` returns `local.observeX()`, so the UI always renders the cache.
     - `refresh()` runs `remote.fetch…` → map → `local.replaceSynced(with:)`, which keeps rows with `isPendingSync == true`.
     - **Commands:**
       1. Build the domain value. Use client-generated IDs (`UUID().uuidString`) so it can exist before the server knows it, and mark it `isPendingSync = true`.
       2. Run `local.upsert`.
       3. Run `syncEngine.enqueue(PendingOperation(kind: "<feature>.<action>", encoding: request))`.
       4. Return the value.
     - **Deletes:** mark the row deleted or pending, or remove it, and enqueue `"<feature>.delete"`. Don't delete locally and *then* call the API directly: if the call fails, the server keeps an item the user can't see.
     - **Sync handler:** in `Data/Sync/<Name>SyncHandler.swift`, a `struct <Name>SyncHandler: SyncHandler`, one per `kind` (or one that switches on `kind`). It decodes the payload, calls the remote, and calls `local.markSynced(...)`. Expose `public enum <Name>Sync { public static func handlers() -> [any SyncHandler] }` (or `handler()`), then register it in `AppBootstrap.initialFlow()` below `// tezca-ios:sync-handlers`: `await syncEngine.register(<Name>Sync.handler())`.
     - **Server-generated IDs:** if the server insists on generating IDs, the sync handler must replace the local row with the server's row (delete the client ID, insert the server ID) in one write. Otherwise the next refresh shows a duplicate and the old row stays pending.
     - **Give-up path:** implement `discard(_:error:)` on the handler to mark the row failed (a `syncFailed` flag the UI can show with a retry) or delete an unsent create. Otherwise a rejected write shows "syncing" forever.
     - **Paginated + offline** (compiled reference: `../ios-architecture/assets/reference-offline-paged/`): cache every fetched page with `upsert`. `refresh()` handles page 1 only and must not wipe older cached pages (ios-architecture §6.7). Expose `loadPage(_:) async throws -> Page<…>` (fetch + upsert, returning `hasMore`) for the ViewModel's `loadMoreIfNeeded`.
   - **Remote-only** (follow `DefaultNotesSearchRepository`): call `remote`, map, and return. Use `Page<T>` for pagination. No local data source and no outbox.
   - **Local-only:** delegate to `local`.
   - **Freshness:** to avoid refreshing on every screen visit, add a `lastSyncedAt` per collection and skip `refresh()` when it's newer than a TTL. Only do this when the user asks or the API is expensive.
4. **DI**, below `// tezca-ios:<feature>-repositories`, as a singleton:
   ```swift
   var <name>Repository: Factory<any <Name>Repository> {
       self { Default<Name>Repository(remote: self.<name>RemoteDataSource(), local: self.<name>LocalDataSource(), syncEngine: self.syncEngine()) }.singleton
   }
   ```

## Verify
1. **Build** the app scheme.
2. **Tests:** offer `make-tests` for the repository. The reference covers:
   - refresh writes locally
   - create offline is saved and queued
   - create online syncs and marks synced

   These use a fake remote, an in-memory database, and `SyncEngine` with `StaticConnectivityMonitor`.
3. **Quality gate** (when the project has `.tezca-quality/`): run `./quality quick` and fix what it reports with the `validate-quality` skill before you report. Most relevant: IOS-ARCH-009 (DTOs and entities are mapped here and go no further) and IOS-ARCH-012 (registrations in `DI/`).

## Output
State the mode chosen and why, the protocol's methods, and how writes sync (outbox `kind`s, and where the handler is registered). Next: `make-usecase`.
