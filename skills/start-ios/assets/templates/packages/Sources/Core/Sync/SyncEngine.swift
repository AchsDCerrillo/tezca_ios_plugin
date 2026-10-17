import Foundation

/// Drains the outbox of `PendingOperation`s in order whenever the device is online.
///
/// - Operations run strictly in creation order; the first failure stops the drain so a later
///   operation (e.g. "update note") never reaches the server before an earlier one ("create note").
/// - Operations that keep failing are dropped after `maxAttempts`, logged, and handed to the
///   handler's `discard(_:error:)` so it can mark the local row as failed instead of pending.
public actor SyncEngine {
    private let store: any PendingOperationStore
    private let connectivity: any ConnectivityMonitoring
    private let maxAttempts: Int
    private var handlers: [String: any SyncHandler] = [:]
    private var isDraining = false
    private var monitorTask: Task<Void, Never>?

    public init(store: any PendingOperationStore, connectivity: any ConnectivityMonitoring, maxAttempts: Int = 5) {
        self.store = store
        self.connectivity = connectivity
        self.maxAttempts = maxAttempts
    }

    public func register(_ handler: any SyncHandler) {
        handlers[handler.kind] = handler
    }

    /// Starts draining automatically every time connectivity comes back.
    public func start() {
        guard monitorTask == nil else { return }
        let updates = connectivity.updates()
        monitorTask = Task { [weak self] in
            for await connected in updates where connected {
                await self?.drain()
            }
        }
    }

    public func stop() {
        monitorTask?.cancel()
        monitorTask = nil
    }

    /// Persists the operation, then tries to send it right away when online.
    public func enqueue(_ operation: PendingOperation) async throws {
        try await store.append(operation)
        if connectivity.isConnected { await drain() }
    }

    public func pendingCount() async -> Int {
        (try? await store.all().count) ?? 0
    }

    public func drain() async {
        guard !isDraining, connectivity.isConnected else { return }
        isDraining = true
        defer { isDraining = false }

        do {
            for var operation in try await store.all() {
                guard let handler = handlers[operation.kind] else {
                    AppLogger.sync.error("No SyncHandler registered for kind \(operation.kind, privacy: .public)")
                    return
                }
                do {
                    try await handler.perform(operation)
                    try await store.remove(id: operation.id)
                } catch {
                    operation.attempts += 1
                    if operation.attempts >= maxAttempts {
                        AppLogger.sync.error("Dropping \(operation.kind, privacy: .public) after \(operation.attempts) attempts: \(String(describing: error), privacy: .public)")
                        try await store.remove(id: operation.id)
                        await handler.discard(operation, error: error)
                    } else {
                        try await store.update(operation)
                    }
                    return
                }
            }
        } catch {
            AppLogger.sync.error("Outbox store failed: \(String(describing: error), privacy: .public)")
        }
    }
}
