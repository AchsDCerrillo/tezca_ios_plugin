import Core
import Database
import Foundation
import GRDB

protocol PaymentsLocalDataSource: Sendable {
    func observePayments() -> AsyncThrowingStream<[Payment], any Error>
    func upsert(_ payments: [Payment]) async throws
    func replaceSynced(with remote: [Payment]) async throws
}

/// GRDB DAO + local data source. `ValueObservation` re-runs the query whenever the
/// `payment` table changes, so no manual change notifications are needed.
struct DefaultPaymentsLocalDataSource: PaymentsLocalDataSource {
    let database: AppDatabase

    func observePayments() -> AsyncThrowingStream<[Payment], any Error> {
        let observation = ValueObservation.tracking { db in
            try PaymentRecord.order(PaymentRecord.Columns.paidAt.desc).fetchAll(db)
        }
        let values = observation.values(in: database.reader)
        return AsyncThrowingStream { continuation in
            let task = Task {
                do {
                    for try await records in values {
                        continuation.yield(records.map { $0.toDomain() })
                    }
                    continuation.finish()
                } catch {
                    continuation.finish(throwing: AppError.storage(String(describing: error)))
                }
            }
            continuation.onTermination = { _ in task.cancel() }
        }
    }

    func upsert(_ payments: [Payment]) async throws {
        try await write { db in
            for payment in payments { try PaymentRecord(payment).upsert(db) }
        }
    }

    func replaceSynced(with remote: [Payment]) async throws {
        try await write { db in
            let remoteIDs = remote.map(\.id)
            try PaymentRecord
                .filter(PaymentRecord.Columns.isPendingSync == false && !remoteIDs.contains(PaymentRecord.Columns.id))
                .deleteAll(db)
            let pendingIDs = try Set(String.fetchAll(db, PaymentRecord.select(PaymentRecord.Columns.id).filter(PaymentRecord.Columns.isPendingSync == true)))
            for payment in remote where !pendingIDs.contains(payment.id) {
                try PaymentRecord(payment).upsert(db)
            }
        }
    }

    private func write(_ updates: @escaping @Sendable (Database) throws -> Void) async throws {
        do {
            try await database.writer.write(updates)
        } catch {
            throw AppError.storage(String(describing: error))
        }
    }
}
