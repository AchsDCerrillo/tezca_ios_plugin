@testable import PaymentsFeature
import Core
import Database
import Foundation
import Testing

@Suite("Payments local data source (Core Data)")
struct PaymentsLocalDataSourceTests {
    @Test func replaceSyncedKeepsPendingRowsAndObserveEmits() async throws {
        let local = DefaultPaymentsLocalDataSource(stack: CoreDataStack(modelName: "Payments", bundle: PaymentsTestBundle.bundle, inMemory: true))
        var iterator = local.observePayments().makeAsyncIterator()
        #expect(try await iterator.next() == [])

        try await local.upsert([Payment(id: "p", amountCents: 100, concept: "Offline", paidAt: .now, isPendingSync: true)])
        #expect(try await iterator.next()?.map(\.id) == ["p"])

        try await local.replaceSynced(with: [Payment(id: "r", amountCents: 200, concept: "Remote", paidAt: .distantPast, isPendingSync: false)])
        #expect(try await iterator.next()?.map(\.id).sorted() == ["p", "r"])
    }
}
