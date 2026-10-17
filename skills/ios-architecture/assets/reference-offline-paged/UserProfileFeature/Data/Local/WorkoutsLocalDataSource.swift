import Core
import Database
import Foundation
import SwiftData

/// What the repository needs from local storage. Works with domain models so
/// non-Sendable SwiftData objects never leave the DAO's actor.
protocol WorkoutsLocalDataSource: Sendable {
    /// All cached workouts, most recent first. Emits now and after every write.
    func observeWorkouts() -> AsyncThrowingStream<[Workout], any Error>
    /// Caches workouts fetched from the server (any page). Rows with pending local changes are kept as they are.
    func upsertSynced(_ workouts: [Workout]) async throws
    /// Applies a fresh page 1: upserts it and deletes synced rows that are newer than its last
    /// item but missing from it (deleted on the server). Older cached pages survive.
    /// When `isLastPage` is true the page is the whole list, so every missing synced row is deleted.
    func replaceFirstPage(with workouts: [Workout], isLastPage: Bool) async throws
    /// Saves a workout created on the device (pending sync).
    func insertPending(_ workout: Workout) async throws
    /// Replaces the local row `id` with the server's version (its id may differ) and marks it synced.
    func markSynced(id: String, with workout: Workout) async throws
    /// The outbox gave up on this workout: keep it but flag it as failed.
    func markFailed(id: String) async throws
}

/// SwiftData DAO. `@ModelActor` gives it its own `ModelContext` on a background executor.
@ModelActor
actor WorkoutsDao {
    func fetchAll() throws -> [Workout] {
        let descriptor = FetchDescriptor<WorkoutEntity>(sortBy: [SortDescriptor(\.performedAt, order: .reverse)])
        return try modelContext.fetch(descriptor).map { $0.toDomain() }
    }

    func upsertSynced(_ workouts: [Workout]) throws {
        try applySynced(workouts)
        try modelContext.save()
    }

    func replaceFirstPage(with workouts: [Workout], isLastPage: Bool) throws {
        let remoteIDs = Set(workouts.map(\.id))
        let oldest = workouts.map(\.performedAt).min()
        for entity in try modelContext.fetch(FetchDescriptor<WorkoutEntity>())
        where !entity.isPendingSync && !remoteIDs.contains(entity.id) {
            // Rows older than page 1's last item belong to later pages we haven't re-fetched.
            if isLastPage || oldest.map({ entity.performedAt > $0 }) ?? true {
                modelContext.delete(entity)
            }
        }
        try applySynced(workouts)
        try modelContext.save()
    }

    func insert(_ workout: Workout) throws {
        if let existing = try entity(id: workout.id) {
            existing.update(from: workout)
        } else {
            modelContext.insert(WorkoutEntity(workout))
        }
        try modelContext.save()
    }

    func markSynced(id: String, with workout: Workout) throws {
        var synced = workout
        synced.isPendingSync = false
        synced.syncFailed = false
        // The server may assign its own id: drop the local row and store the server's in one save,
        // otherwise the next refresh would show a duplicate.
        if id != synced.id, let local = try entity(id: id) {
            modelContext.delete(local)
        }
        if let existing = try entity(id: synced.id) {
            existing.update(from: synced)
        } else {
            modelContext.insert(WorkoutEntity(synced))
        }
        try modelContext.save()
    }

    func markFailed(id: String) throws {
        guard let existing = try entity(id: id) else { return }
        existing.isPendingSync = false
        existing.syncFailed = true
        try modelContext.save()
    }

    private func applySynced(_ workouts: [Workout]) throws {
        for workout in workouts {
            if let existing = try entity(id: workout.id) {
                guard !existing.isPendingSync else { continue }
                existing.update(from: workout)
            } else {
                modelContext.insert(WorkoutEntity(workout))
            }
        }
    }

    private func entity(id: String) throws -> WorkoutEntity? {
        var descriptor = FetchDescriptor<WorkoutEntity>(predicate: #Predicate { $0.id == id })
        descriptor.fetchLimit = 1
        return try modelContext.fetch(descriptor).first
    }
}

/// Bridges the DAO to `WorkoutsLocalDataSource`, mapping errors and broadcasting changes.
struct DefaultWorkoutsLocalDataSource: WorkoutsLocalDataSource {
    let dao: WorkoutsDao
    let changes: ChangeSignal

    init(database: AppDatabase) {
        dao = WorkoutsDao(modelContainer: database.container)
        changes = database.changes
    }

    func observeWorkouts() -> AsyncThrowingStream<[Workout], any Error> {
        changes.observe { [dao] in try await dao.fetchAll() }
    }

    func upsertSynced(_ workouts: [Workout]) async throws {
        try await write { try await dao.upsertSynced(workouts) }
    }

    func replaceFirstPage(with workouts: [Workout], isLastPage: Bool) async throws {
        try await write { try await dao.replaceFirstPage(with: workouts, isLastPage: isLastPage) }
    }

    func insertPending(_ workout: Workout) async throws {
        var pending = workout
        pending.isPendingSync = true
        pending.syncFailed = false
        try await write { try await dao.insert(pending) }
    }

    func markSynced(id: String, with workout: Workout) async throws {
        try await write { try await dao.markSynced(id: id, with: workout) }
    }

    func markFailed(id: String) async throws {
        try await write { try await dao.markFailed(id: id) }
    }

    private func write(_ operation: () async throws -> Void) async throws {
        do {
            try await operation()
            changes.notify()
        } catch {
            throw AppError.storage(String(describing: error))
        }
    }
}
