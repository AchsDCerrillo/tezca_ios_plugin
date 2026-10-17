import Foundation
import Network
import os

/// Tells repositories whether the device can reach the network.
public protocol ConnectivityMonitoring: Sendable {
    var isConnected: Bool { get }
    /// Emits the current value immediately, then every change.
    func updates() -> AsyncStream<Bool>
}

/// `NWPathMonitor`-backed implementation. Register it once as a singleton.
public final class NetworkConnectivityMonitor: ConnectivityMonitoring {
    private struct State {
        var isConnected = true
        var continuations: [UUID: AsyncStream<Bool>.Continuation] = [:]
    }

    private let monitor = NWPathMonitor()
    private let state = OSAllocatedUnfairLock(initialState: State())

    public init() {
        monitor.pathUpdateHandler = { [weak self] path in
            self?.publish(path.status == .satisfied)
        }
        monitor.start(queue: DispatchQueue(label: "connectivity.monitor"))
    }

    deinit { monitor.cancel() }

    public var isConnected: Bool { state.withLock { $0.isConnected } }

    public func updates() -> AsyncStream<Bool> {
        let (stream, continuation) = AsyncStream.makeStream(of: Bool.self, bufferingPolicy: .bufferingNewest(1))
        let id = UUID()
        let current = state.withLock { state in
            state.continuations[id] = continuation
            return state.isConnected
        }
        continuation.yield(current)
        continuation.onTermination = { [weak self] _ in
            self?.state.withLock { _ = $0.continuations.removeValue(forKey: id) }
        }
        return stream
    }

    private func publish(_ connected: Bool) {
        let continuations = state.withLock { state -> [AsyncStream<Bool>.Continuation] in
            guard state.isConnected != connected else { return [] }
            state.isConnected = connected
            return Array(state.continuations.values)
        }
        continuations.forEach { $0.yield(connected) }
    }
}

/// Fixed-value monitor for tests and previews.
public struct StaticConnectivityMonitor: ConnectivityMonitoring {
    public let isConnected: Bool
    public init(isConnected: Bool) { self.isConnected = isConnected }
    public func updates() -> AsyncStream<Bool> {
        AsyncStream { $0.yield(isConnected); $0.finish() }
    }
}
