import Core
import FactoryKit
import Observation

/// Searchable, paginated list.
/// - `query` is bound to `.searchable`; the screen runs `search()` in `.task(id: viewModel.query)`,
///   so SwiftUI cancels the previous search on every keystroke. `search()` sleeps 350 ms first:
///   that's the debounce, without Combine.
/// - `loadMoreIfNeeded(currentItem:)` fetches the next page when one of the last items appears.
@MainActor
@Observable
final class NoteSearchViewModel {
    var query = ""
    private(set) var state: LoadState<[Note]> = .empty
    private(set) var isLoadingMore = false

    private var page = 0
    private var hasMore = false
    private let searchNotes: SearchNotesUseCase
    private let debounce: Duration

    init(searchNotes: SearchNotesUseCase = Container.shared.searchNotesUseCase(), debounce: Duration = .milliseconds(350)) {
        self.searchNotes = searchNotes
        self.debounce = debounce
    }

    func search() async {
        let query = query
        guard !query.trimmingCharacters(in: .whitespaces).isEmpty else {
            state = .empty
            return
        }
        do {
            try await Task.sleep(for: debounce)
            state = .loading
            let result = try await searchNotes(query: query, page: 1)
            try Task.checkCancellation()
            apply(result, replacing: true)
        } catch is CancellationError {
            // A newer query replaced this one.
        } catch {
            state = .error(AppError(error))
        }
    }

    func loadMoreIfNeeded(currentItem: Note) async {
        guard hasMore, !isLoadingMore, let items = state.value,
              items.suffix(5).contains(where: { $0.id == currentItem.id }) else { return }
        isLoadingMore = true
        defer { isLoadingMore = false }
        do {
            apply(try await searchNotes(query: query, page: page + 1), replacing: false)
        } catch {
            // Keep what's on screen; the next scroll retries.
        }
    }

    private func apply(_ result: Page<Note>, replacing: Bool) {
        page = result.page
        hasMore = result.hasMore
        var items = replacing ? [] : (state.value ?? [])
        let known = Set(items.map(\.id))
        items += result.items.filter { !known.contains($0.id) }
        state = items.isEmpty ? .empty : .content(items)
    }
}
