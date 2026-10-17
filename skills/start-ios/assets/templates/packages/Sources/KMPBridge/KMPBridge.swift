// Bridges the Kotlin Multiplatform SDK (__SDK_MODULE__) into plain Swift:
//   Kotlin Flow<__RESULT_TYPE__<T>> (via KMP-NativeCoroutines)  →  AsyncThrowingStream<T, Error>
//   KotlinThrowable                  →  AppError
// ViewModels never import __SDK_MODULE__; they depend on Swift use-case wrappers
// (see the kmp-bridge skill) that call these helpers.
// `Swift.Error` is spelled out because Kotlin SDKs often export their own `Error` class.
@preconcurrency import __SDK_MODULE__
import Core
import Foundation
import KMPNativeCoroutinesAsync
import KMPNativeCoroutinesCore

public enum KMPBridge {
    /// Streams every successful value of a KMP `Flow<__RESULT_TYPE__<T>>`, finishing with an
    /// `AppError` on the first failure.
    public static func stream<Output, Value>(
        _ flow: @escaping NativeFlow<Output, any Swift.Error, KotlinUnit>,
        as type: Value.Type = Value.self
    ) -> AsyncThrowingStream<Value, any Swift.Error> {
        stream(flow, as: Value.self) { $0 }
    }

    /// Same as `stream(_:as:)`, mapping each SDK value (e.g. SDK models → Swift domain structs).
    public static func stream<Output, Raw, Value>(
        _ flow: @escaping NativeFlow<Output, any Swift.Error, KotlinUnit>,
        as type: Raw.Type,
        transform: @escaping @Sendable (Raw) throws -> Value
    ) -> AsyncThrowingStream<Value, any Swift.Error> {
        // Kotlin flows aren't annotated Sendable, but collecting them from another thread is safe:
        // KMP-NativeCoroutines dispatches collection on the Kotlin side.
        nonisolated(unsafe) let sequence = asyncSequence(for: flow)
        return AsyncThrowingStream { continuation in
            let task = Task {
                do {
                    for try await result in sequence {
                        continuation.yield(try transform(unwrap(result, as: Raw.self)))
                    }
                    continuation.finish()
                } catch {
                    continuation.finish(throwing: map(error))
                }
            }
            continuation.onTermination = { _ in task.cancel() }
        }
    }

    /// Awaits the first emission of a KMP `Flow<__RESULT_TYPE__<T>>` (one-shot calls).
    public static func first<Output, Value>(
        _ flow: @escaping NativeFlow<Output, any Swift.Error, KotlinUnit>,
        as type: Value.Type = Value.self
    ) async throws -> Value {
        for try await value in stream(flow, as: Value.self) {
            return value
        }
        throw AppError.unknown("SDK flow finished without emitting a value")
    }

    /// Unwraps the SDK's result wrapper. Adjust the casts if your SDK names its cases differently.
    /// Kotlin generic classes arrive as Objective-C lightweight generics, hence `<AnyObject>`;
    /// drop it if your `Success` class isn't generic.
    static func unwrap<Value>(_ result: Any, as type: Value.Type) throws -> Value {
        if let success = result as? __RESULT_TYPE__Success<AnyObject> {
            if let value = success.data as? Value { return value }
            if Value.self == Void.self, let void = () as? Value { return void }
            throw AppError.decoding("Expected \(Value.self), got \(String(describing: success.data))")
        }
        if let failure = result as? __RESULT_TYPE__Failure {
            throw map(failure.exception)
        }
        throw AppError.unknown("Unknown SDK result: \(result)")
    }

    /// Maps SDK exceptions to `AppError`. Extend the switch with your SDK's exception classes.
    public static func map(_ error: (any Swift.Error)?) -> AppError {
        guard let error else { return .unknown("SDK failure without exception") }
        if let appError = error as? AppError { return appError }
        let nsError = error as NSError
        if let throwable = nsError.userInfo["KotlinException"] as? KotlinThrowable {
            return map(throwable)
        }
        return AppError(error)
    }

    public static func map(_ throwable: KotlinThrowable?) -> AppError {
        guard let throwable else { return .unknown("SDK failure without exception") }
        if String(describing: type(of: throwable)).contains("CancellationException") { return .cancelled }
        // tezca-ios:kmp-error-mapping
        return .unknown(throwable.message ?? String(describing: throwable))
    }
}
