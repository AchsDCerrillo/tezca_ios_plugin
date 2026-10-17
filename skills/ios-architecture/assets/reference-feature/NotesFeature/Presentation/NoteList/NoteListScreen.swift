import Core
import DesignSystem
import Navigation
import SwiftUI

/// Owns the ViewModel and connects it to navigation. Layout lives in `NoteListContent`
/// so it can be previewed with any state and no dependencies.
struct NoteListScreen: View {
    @State private var viewModel = NoteListViewModel()
    @Environment(Router.self) private var router

    var body: some View {
        NoteListContent(
            state: viewModel.state,
            onRetry: viewModel.retry,
            onRefresh: { await viewModel.refresh() },
            onCreate: { router.present(.notes(.create)) }
        )
        .task(id: viewModel.loadID) { await viewModel.start() }
    }
}

struct NoteListContent: View {
    @Environment(\.appTheme) private var theme
    let state: LoadState<[Note]>
    let onRetry: () -> Void
    let onRefresh: () async -> Void
    let onCreate: () -> Void

    var body: some View {
        StateView(state: state, onRetry: onRetry) { notes in
            List(notes) { note in
                VStack(alignment: .leading, spacing: theme.spacing.xs) {
                    HStack {
                        Text(note.title).font(theme.typography.headline)
                        if note.isPendingSync {
                            Image(systemName: "icloud.and.arrow.up")
                                .foregroundStyle(theme.colors.onSurfaceVariant)
                                .accessibilityLabel(Text("notes.pendingSync", bundle: .module))
                        }
                    }
                    if !note.body.isEmpty {
                        Text(note.body)
                            .font(theme.typography.callout)
                            .foregroundStyle(theme.colors.onSurfaceVariant)
                            .lineLimit(2)
                    }
                }
            }
            .refreshable { await onRefresh() }
        } empty: {
            EmptyStateView(title: String(localized: "notes.empty", bundle: .module), systemImage: "note.text")
        }
        .navigationTitle(Text("notes.title", bundle: .module))
        .toolbar {
            Button(action: onCreate) {
                Label(String(localized: "notes.create", bundle: .module), systemImage: "plus")
            }
        }
    }
}

#Preview("Content") {
    NavigationStack {
        NoteListContent(
            state: .content([
                Note(id: "1", title: "Leg day", body: "Squats 5x5", updatedAt: .now, isPendingSync: false),
                Note(id: "2", title: "Groceries", body: "", updatedAt: .now, isPendingSync: true),
            ]),
            onRetry: {}, onRefresh: {}, onCreate: {}
        )
    }
}

#Preview("Error") {
    NoteListContent(state: .error(.network(.offline)), onRetry: {}, onRefresh: {}, onCreate: {})
}
