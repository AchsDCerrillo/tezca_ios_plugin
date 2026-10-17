import Core
import Foundation
import Testing

private actor RecordingHandler: SyncHandler {
    nonisolated let kind = "test.op"
    private(set) var performed: [UUID] = []
    var failNext = false

    func setFailNext(_ value: Bool) { failNext = value }

    func perform(_ operation: PendingOperation) async throws {
        if failNext { failNext = false; throw AppError.network(.offline) }
        performed.append(operation.id)
    }
}

@Suite("SyncEngine")
struct SyncEngineTests {
    @Test func drainsOperationsInOrderWhenOnline() async throws {
        let store = InMemoryPendingOperationStore()
        let engine = SyncEngine(store: store, connectivity: StaticConnectivityMonitor(isConnected: true))
        let handler = RecordingHandler()
        await engine.register(handler)

        let first = PendingOperation(kind: "test.op", payload: Data())
        let second = PendingOperation(kind: "test.op", payload: Data())
        try await engine.enqueue(first)
        try await engine.enqueue(second)

        #expect(await handler.performed == [first.id, second.id])
        #expect(await engine.pendingCount() == 0)
    }

    @Test func keepsOperationWhenOffline() async throws {
        let store = InMemoryPendingOperationStore()
        let engine = SyncEngine(store: store, connectivity: StaticConnectivityMonitor(isConnected: false))
        await engine.register(RecordingHandler())

        try await engine.enqueue(PendingOperation(kind: "test.op", payload: Data()))

        #expect(await engine.pendingCount() == 1)
    }

    @Test func failedOperationStaysQueuedWithAttemptCount() async throws {
        let store = InMemoryPendingOperationStore()
        let engine = SyncEngine(store: store, connectivity: StaticConnectivityMonitor(isConnected: true))
        let handler = RecordingHandler()
        await handler.setFailNext(true)
        await engine.register(handler)

        try await engine.enqueue(PendingOperation(kind: "test.op", payload: Data()))

        let pending = try await store.all()
        #expect(pending.count == 1)
        #expect(pending.first?.attempts == 1)
    }
}

@Test func appErrorWrapsURLErrors() {
    #expect(AppError(URLError(.notConnectedToInternet)) == .network(.offline))
    #expect(AppError(URLError(.timedOut)) == .network(.timeout))
    #expect(AppError(CancellationError()) == .cancelled)
}
