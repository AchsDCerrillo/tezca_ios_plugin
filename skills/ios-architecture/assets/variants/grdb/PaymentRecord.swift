import Database
import Foundation
import GRDB

/// GRDB row for a payment. Records are plain Sendable structs, so they can cross actors.
struct PaymentRecord: Codable, FetchableRecord, PersistableRecord, Sendable {
    static let databaseTableName = "payment"

    var id: String
    var amountCents: Int
    var concept: String
    var paidAt: Date
    var isPendingSync: Bool

    enum Columns {
        static let id = Column(CodingKeys.id)
        static let paidAt = Column(CodingKeys.paidAt)
        static let isPendingSync = Column(CodingKeys.isPendingSync)
    }
}

extension PaymentRecord {
    init(_ payment: Payment) {
        self.init(id: payment.id, amountCents: payment.amountCents, concept: payment.concept, paidAt: payment.paidAt, isPendingSync: payment.isPendingSync)
    }

    func toDomain() -> Payment {
        Payment(id: id, amountCents: amountCents, concept: concept, paidAt: paidAt, isPendingSync: isPendingSync)
    }
}

/// Schema of this feature. Identifiers are prefixed with the feature name and never edited
/// once shipped — add a new migration ("payments.v2") to change the table.
public enum PaymentsMigrations: DatabaseMigrationsProvider {
    public static func register(in migrator: inout DatabaseMigrator) {
        migrator.registerMigration("payments.v1") { db in
            try db.create(table: PaymentRecord.databaseTableName) { t in
                t.primaryKey("id", .text)
                t.column("amountCents", .integer).notNull()
                t.column("concept", .text).notNull()
                t.column("paidAt", .datetime).notNull().indexed()
                t.column("isPendingSync", .boolean).notNull().defaults(to: false)
            }
        }
    }
}
