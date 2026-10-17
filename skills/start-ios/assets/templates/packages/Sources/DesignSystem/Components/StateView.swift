import Core
import SwiftUI

/// Renders a `LoadState`: a spinner, an error with retry, an empty state, or your content.
///
/// ```swift
/// StateView(state: viewModel.state, onRetry: { viewModel.send(.retry) }) { notes in
///     NotesList(notes: notes)
/// }
/// ```
public struct StateView<Value: Sendable, Content: View, Empty: View>: View {
    private let state: LoadState<Value>
    private let onRetry: (() -> Void)?
    private let content: (Value) -> Content
    private let empty: () -> Empty

    public init(
        state: LoadState<Value>,
        onRetry: (() -> Void)? = nil,
        @ViewBuilder content: @escaping (Value) -> Content,
        @ViewBuilder empty: @escaping () -> Empty
    ) {
        self.state = state
        self.onRetry = onRetry
        self.content = content
        self.empty = empty
    }

    public var body: some View {
        switch state {
        case .loading:
            LoadingView()
        case let .content(value):
            content(value)
        case .empty:
            empty()
        case let .error(error):
            ErrorView(error: error, onRetry: onRetry)
        }
    }
}

public extension StateView where Empty == EmptyStateView {
    init(
        state: LoadState<Value>,
        onRetry: (() -> Void)? = nil,
        @ViewBuilder content: @escaping (Value) -> Content
    ) {
        self.init(state: state, onRetry: onRetry, content: content) {
            EmptyStateView()
        }
    }
}

public struct LoadingView: View {
    @Environment(\.appTheme) private var theme
    public init() {}
    public var body: some View {
        ProgressView()
            .tint(theme.colors.primary)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}

public struct EmptyStateView: View {
    @Environment(\.appTheme) private var theme
    private let title: String
    private let systemImage: String

    public init(title: String? = nil, systemImage: String = "tray") {
        self.title = title ?? String(localized: "state.empty", bundle: .module)
        self.systemImage = systemImage
    }

    public var body: some View {
        ContentUnavailableView(title, systemImage: systemImage)
            .foregroundStyle(theme.colors.onSurfaceVariant)
    }
}

public struct ErrorView: View {
    @Environment(\.appTheme) private var theme
    private let error: AppError
    private let onRetry: (() -> Void)?

    public init(error: AppError, onRetry: (() -> Void)? = nil) {
        self.error = error
        self.onRetry = onRetry
    }

    public var body: some View {
        ContentUnavailableView {
            Label(String(localized: "error.title", bundle: .module), systemImage: error.isOffline ? "wifi.slash" : "exclamationmark.triangle")
        } description: {
            Text(error.userMessage)
        } actions: {
            if let onRetry {
                Button(String(localized: "action.retry", bundle: .module), action: onRetry)
                    .buttonStyle(.borderedProminent)
                    .tint(theme.colors.primary)
            }
        }
    }
}
