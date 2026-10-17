import Foundation
import os

/// A tiny broadcast channel: local data sources call `notify()` after every write and
/// `observe` re-runs a query each time, giving SwiftData / Core Data DAOs reactive
/// `AsyncStream`s similar to Room's `Flow`s.
public final class ChangeSignal: Sendable {
    private let continuations = OSAllocatedUnfairLock(initialState: [UUID: AsyncStream<Void>.Continuation]())

    public init() {}

    public func notify() {
        continuations.withLock { Array($0.values) }.forEach { $0.yield() }
    }

    /// Emits once immediately, then once after every `notify()`.
    public func signals() -> AsyncStream<Void> {
        let (stream, continuation) = AsyncStream.makeStream(of: Void.self, bufferingPolicy: .bufferingNewest(1))
        let id = UUID()
        continuations.withLock { $0[id] = continuation }
        continuation.yield()
        continuation.onTermination = { [weak self] _ in
            self?.continuations.withLock { _ = $0.removeValue(forKey: id) }
        }
        return stream
    }

    /// Re-runs `query` on every change and emits its result.
    public func observe<Value: Sendable>(
        _ query: @escaping @Sendable () async throws -> Value
    ) -> AsyncThrowingStream<Value, any Error> {
        let signals = signals()
        return AsyncThrowingStream { continuation in
            let task = Task {
                do {
                    for await _ in signals {
                        continuation.yield(try await query())
                    }
                    continuation.finish()
                } catch {
                    continuation.finish(throwing: error)
                }
            }
            continuation.onTermination = { _ in task.cancel() }
        }
    }
}
