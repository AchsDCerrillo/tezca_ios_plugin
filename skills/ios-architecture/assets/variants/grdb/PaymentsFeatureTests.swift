@testable import PaymentsFeature
import Core
import Database
import Foundation
import Testing

@Suite("Payments local data source (GRDB)")
struct PaymentsLocalDataSourceTests {
    @Test func replaceSyncedKeepsPendingRowsAndObserveEmits() async throws {
        let local = DefaultPaymentsLocalDataSource(database: .inMemory(migrations: [PaymentsMigrations.self]))
        var iterator = local.observePayments().makeAsyncIterator()
        #expect(try await iterator.next() == [])

        try await local.upsert([Payment(id: "p", amountCents: 100, concept: "Offline", paidAt: .now, isPendingSync: true)])
        #expect(try await iterator.next()?.map(\.id) == ["p"])

        try await local.replaceSynced(with: [Payment(id: "r", amountCents: 200, concept: "Remote", paidAt: .distantPast, isPendingSync: false)])
        #expect(try await iterator.next()?.map(\.id).sorted() == ["p", "r"])
    }
}
