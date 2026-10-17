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

@Test func discardsOperationAfterMaxAttempts() async throws {
    actor AlwaysFailing: SyncHandler {
        nonisolated let kind = "test.fail"
        private(set) var discarded: [UUID] = []
        func perform(_ operation: PendingOperation) async throws { throw AppError.server(statusCode: 422, message: nil) }
        func discard(_ operation: PendingOperation, error: any Error) async { discarded.append(operation.id) }
    }
    let store = InMemoryPendingOperationStore()
    let engine = SyncEngine(store: store, connectivity: StaticConnectivityMonitor(isConnected: true), maxAttempts: 2)
    let handler = AlwaysFailing()
    await engine.register(handler)
    let operation = PendingOperation(kind: "test.fail", payload: Data())

    try await engine.enqueue(operation)
    await engine.drain()

    #expect(await engine.pendingCount() == 0)
    #expect(await handler.discarded == [operation.id])
}

@Test func configurationPrefersEnvironmentOverrides() {
    let config = AppConfiguration.fromBundle(environment: ["API_BASE_URL": "http://localhost:8080/", "APP_ENVIRONMENT": "local"])
    #expect(config.baseURL.absoluteString == "http://localhost:8080/")
    #expect(config.environment == .local)
}

@Test func secureStoreRoundTripsCodableValues() throws {
    struct Session: Codable, Equatable { let token: String }
    let store = InMemorySecureStore()
    try store.set(Session(token: "abc"), for: "session")
    #expect(try store.value(Session.self, for: "session") == Session(token: "abc"))
    try store.set(nil as Session?, for: "session")
    #expect(try store.data(for: "session") == nil)
}
