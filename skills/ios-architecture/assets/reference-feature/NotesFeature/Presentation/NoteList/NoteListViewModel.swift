import Core
import FactoryKit
import Observation

/// Shows the cached notes immediately and refreshes them from the server.
///
/// Lifecycle: the screen runs `start()` inside `.task(id: viewModel.loadID)`, so SwiftUI
/// cancels the observation when the screen disappears (no stored Tasks, no retain cycles)
/// and `retry()` restarts it by bumping `loadID`.
@MainActor
@Observable
final class NoteListViewModel {
    private(set) var state: LoadState<[Note]> = .loading
    private(set) var loadID = 0

    private let observeNotes: ObserveNotesUseCase
    private let refreshNotes: RefreshNotesUseCase

    init(
        observeNotes: ObserveNotesUseCase = Container.shared.observeNotesUseCase(),
        refreshNotes: RefreshNotesUseCase = Container.shared.refreshNotesUseCase()
    ) {
        self.observeNotes = observeNotes
        self.refreshNotes = refreshNotes
    }

    func start() async {
        if state.value == nil { state = .loading }
        async let initialRefresh: AppError? = performRefresh()
        do {
            var isFirstEmission = true
            for try await notes in observeNotes() {
                if notes.isEmpty, isFirstEmission {
                    // Local cache is empty: wait for the first refresh before showing "empty".
                    if let error = await initialRefresh {
                        state = .error(error)
                        isFirstEmission = false
                        continue
                    }
                }
                isFirstEmission = false
                state = notes.isEmpty ? .empty : .content(notes)
            }
        } catch {
            state = .error(AppError(error))
        }
        _ = await initialRefresh
    }

    /// Pull-to-refresh. Errors keep the current content on screen.
    func refresh() async {
        _ = await performRefresh()
    }

    func retry() {
        state = .loading
        loadID += 1
    }

    private func performRefresh() async -> AppError? {
        do {
            try await refreshNotes()
            return nil
        } catch {
            return AppError(error)
        }
    }
}
