// Bridges a SKIE-enabled Kotlin Multiplatform SDK (__SDK_MODULE__) into plain Swift.
// With SKIE, `suspend fun` is already `async throws` and `Flow<T>` is an `AsyncSequence`,
// so this file only unwraps the SDK's result wrapper and maps Kotlin errors to `AppError`.
// ViewModels never import __SDK_MODULE__; they depend on Swift use-case wrappers.
@preconcurrency import __SDK_MODULE__
import Core
import Foundation

public enum KMPBridge {
    /// Runs a SKIE `async` call and maps any thrown Kotlin exception to `AppError`.
    public static func call<Value>(_ operation: () async throws -> Value) async throws -> Value {
        do {
            return try await operation()
        } catch {
            throw map(error)
        }
    }

    /// Re-exposes a SKIE flow (any `AsyncSequence`) as an `AsyncThrowingStream`, transforming
    /// each element (e.g. unwrapping `DataResult`) and mapping errors to `AppError`.
    public static func stream<Source: AsyncSequence & Sendable, Value>(
        _ source: Source,
        transform: @escaping @Sendable (Source.Element) throws -> Value
    ) -> AsyncThrowingStream<Value, any Swift.Error> {
        AsyncThrowingStream { continuation in
            let task = Task {
                do {
                    for try await element in source {
                        continuation.yield(try transform(element))
                    }
                    continuation.finish()
                } catch {
                    continuation.finish(throwing: map(error))
                }
            }
            continuation.onTermination = { _ in task.cancel() }
        }
    }

    /// Maps SDK exceptions to `AppError`. Extend with your SDK's exception / error classes.
    public static func map(_ error: any Swift.Error) -> AppError {
        if let appError = error as? AppError { return appError }
        if error is CancellationError { return .cancelled }
        let nsError = error as NSError
        if let throwable = nsError.userInfo["KotlinException"] as? KotlinThrowable {
            if String(describing: type(of: throwable)).contains("CancellationException") { return .cancelled }
            // tezca-ios:kmp-error-mapping
            return .unknown(throwable.message ?? String(describing: throwable))
        }
        return AppError(error)
    }
}
