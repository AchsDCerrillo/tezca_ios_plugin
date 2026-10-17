import Foundation

/// Generic UI state for screens that load data: `loading → content | empty | error`.
///
/// ViewModels expose it as `private(set) var state: LoadState<Value>`; `StateView`
/// (DesignSystem) renders each case. Forms usually define their own state struct instead.
public enum LoadState<Value: Sendable>: Sendable {
    case loading
    case content(Value)
    case empty
    case error(AppError)

    public var isLoading: Bool {
        if case .loading = self { return true }
        return false
    }

    public var value: Value? {
        if case let .content(value) = self { return value }
        return nil
    }

    public var error: AppError? {
        if case let .error(error) = self { return error }
        return nil
    }
}

extension LoadState: Equatable where Value: Equatable {}
