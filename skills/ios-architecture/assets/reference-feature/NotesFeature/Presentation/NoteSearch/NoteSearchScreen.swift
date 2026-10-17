import Core
import DesignSystem
import SwiftUI

struct NoteSearchScreen: View {
    @State private var viewModel = NoteSearchViewModel()

    var body: some View {
        NoteSearchContent(
            state: viewModel.state,
            isLoadingMore: viewModel.isLoadingMore,
            onItemAppear: { note in await viewModel.loadMoreIfNeeded(currentItem: note) }
        )
        .searchable(text: $viewModel.query)
        .task(id: viewModel.query) { await viewModel.search() }
    }
}

struct NoteSearchContent: View {
    @Environment(\.appTheme) private var theme
    let state: LoadState<[Note]>
    let isLoadingMore: Bool
    let onItemAppear: (Note) async -> Void

    var body: some View {
        StateView(state: state) { notes in
            List {
                ForEach(notes) { note in
                    Text(note.title)
                        .font(theme.typography.body)
                        .task { await onItemAppear(note) }
                }
                if isLoadingMore {
                    ProgressView().frame(maxWidth: .infinity)
                }
            }
        } empty: {
            ContentUnavailableView.search
        }
    }
}

#Preview {
    NavigationStack {
        NoteSearchContent(
            state: .content([Note(id: "1", title: "Leg day", body: "", updatedAt: .now, isPendingSync: false)]),
            isLoadingMore: true,
            onItemAppear: { _ in }
        )
    }
}
