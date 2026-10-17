import Foundation

/// A local write that still has to reach the server (outbox pattern).
///
/// Repositories write to the local data source first, enqueue a `PendingOperation`,
/// and the `SyncEngine` replays it against the API when the device is online.
public struct PendingOperation: Codable, Identifiable, Sendable, Equatable {
    public let id: UUID
    /// Routes the operation to the `SyncHandler` with the same `kind`, e.g. `"notes.create"`.
    public let kind: String
    /// JSON payload the handler decodes (usually the DTO to send).
    public let payload: Data
    public let createdAt: Date
    public var attempts: Int

    public init(id: UUID = UUID(), kind: String, payload: Data, createdAt: Date = .now, attempts: Int = 0) {
        self.id = id
        self.kind = kind
        self.payload = payload
        self.createdAt = createdAt
        self.attempts = attempts
    }

    public init<Payload: Encodable>(kind: String, encoding payload: Payload) throws {
        self.init(kind: kind, payload: try JSONEncoder().encode(payload))
    }

    public func decode<Payload: Decodable>(_ type: Payload.Type) throws -> Payload {
        try JSONDecoder().decode(type, from: payload)
    }
}

/// Replays one kind of pending operation against the server.
public protocol SyncHandler: Sendable {
    var kind: String { get }
    func perform(_ operation: PendingOperation) async throws
    /// Called when the engine gives up on an operation (after `maxAttempts` failures).
    /// Mark the local row as failed (or roll it back) so it doesn't stay "pending" forever.
    func discard(_ operation: PendingOperation, error: any Error) async
}

public extension SyncHandler {
    func discard(_ operation: PendingOperation, error: any Error) async {}
}

/// Persists the outbox. The default implementation stores JSON in Application Support,
/// so it works with any database choice (SwiftData, Core Data, GRDB) or none at all.
public protocol PendingOperationStore: Sendable {
    func all() async throws -> [PendingOperation]
    func append(_ operation: PendingOperation) async throws
    func update(_ operation: PendingOperation) async throws
    func remove(id: UUID) async throws
}

public actor FilePendingOperationStore: PendingOperationStore {
    private let fileURL: URL
    private var cache: [PendingOperation]?

    public init(fileName: String = "pending-operations.json", directory: URL? = nil) {
        let base = directory ?? FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        self.fileURL = base.appendingPathComponent(fileName)
    }

    public func all() throws -> [PendingOperation] {
        if let cache { return cache }
        guard FileManager.default.fileExists(atPath: fileURL.path) else { return [] }
        let loaded = try JSONDecoder().decode([PendingOperation].self, from: Data(contentsOf: fileURL))
        cache = loaded
        return loaded
    }

    public func append(_ operation: PendingOperation) throws {
        try save(all() + [operation])
    }

    public func update(_ operation: PendingOperation) throws {
        try save(all().map { $0.id == operation.id ? operation : $0 })
    }

    public func remove(id: UUID) throws {
        try save(all().filter { $0.id != id })
    }

    private func save(_ operations: [PendingOperation]) throws {
        try FileManager.default.createDirectory(at: fileURL.deletingLastPathComponent(), withIntermediateDirectories: true)
        try JSONEncoder().encode(operations).write(to: fileURL, options: .atomic)
        cache = operations
    }
}

/// In-memory store for tests and previews.
public actor InMemoryPendingOperationStore: PendingOperationStore {
    private var operations: [PendingOperation] = []
    public init() {}
    public func all() -> [PendingOperation] { operations }
    public func append(_ operation: PendingOperation) { operations.append(operation) }
    public func update(_ operation: PendingOperation) { operations = operations.map { $0.id == operation.id ? operation : $0 } }
    public func remove(id: UUID) { operations.removeAll { $0.id == id } }
}
