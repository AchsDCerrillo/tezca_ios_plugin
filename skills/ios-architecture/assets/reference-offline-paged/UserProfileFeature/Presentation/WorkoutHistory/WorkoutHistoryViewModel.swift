import Core
import FactoryKit
import Observation

/// Offline-first, paginated workout history.
///
/// - `start()` (run in `.task(id: loadID)`) renders the local cache right away and refreshes
///   page 1 concurrently; SwiftUI cancels the observation when the screen disappears.
/// - `refresh()` backs pull-to-refresh; errors keep the current content on screen.
/// - `loadMoreIfNeeded(currentItem:)` fetches the next page when one of the last rows appears.
///   `page` / `hasMore` come from the server's response, so offline there is nothing more to load
///   and the user scrolls through whatever pages were cached before.
@MainActor
@Observable
final class WorkoutHistoryViewModel {
    private(set) var state: LoadState<[Workout]> = .loading
    private(set) var loadID = 0
    private(set) var isLoadingMore = false
    /// True when the last refresh couldn't reach the server: the list shows cached data.
    private(set) var isShowingCachedData = false

    @ObservationIgnored private var page = 0
    @ObservationIgnored private var hasMore = false

    private let observeWorkouts: ObserveWorkoutsUseCase
    private let refreshWorkouts: RefreshWorkoutsUseCase
    private let loadMoreWorkouts: LoadMoreWorkoutsUseCase

    init(
        observeWorkouts: ObserveWorkoutsUseCase = Container.shared.observeWorkoutsUseCase(),
        refreshWorkouts: RefreshWorkoutsUseCase = Container.shared.refreshWorkoutsUseCase(),
        loadMoreWorkouts: LoadMoreWorkoutsUseCase = Container.shared.loadMoreWorkoutsUseCase()
    ) {
        self.observeWorkouts = observeWorkouts
        self.refreshWorkouts = refreshWorkouts
        self.loadMoreWorkouts = loadMoreWorkouts
    }

    func start() async {
        if state.value == nil { state = .loading }
        async let initialRefresh: AppError? = performRefresh()
        do {
            var isFirstEmission = true
            for try await workouts in observeWorkouts() {
                if workouts.isEmpty, isFirstEmission, let error = await initialRefresh {
                    // Empty cache and the first refresh failed: show the error, not "no workouts".
                    state = .error(error)
                    isFirstEmission = false
                    continue
                }
                isFirstEmission = false
                state = workouts.isEmpty ? .empty : .content(workouts)
            }
        } catch {
            state = .error(AppError(error))
        }
        _ = await initialRefresh
    }

    /// Pull-to-refresh.
    func refresh() async {
        _ = await performRefresh()
    }

    func retry() {
        state = .loading
        loadID += 1
    }

    func loadMoreIfNeeded(currentItem: Workout) async {
        guard hasMore, !isLoadingMore, let items = state.value,
              items.suffix(5).contains(where: { $0.id == currentItem.id }) else { return }
        isLoadingMore = true
        defer { isLoadingMore = false }
        do {
            let result = try await loadMoreWorkouts(page: page + 1)
            page = result.page
            hasMore = result.hasMore
        } catch {
            // Keep what's on screen; the next scroll retries. New rows arrive through the observation.
        }
    }

    private func performRefresh() async -> AppError? {
        do {
            if let first = try await refreshWorkouts() {
                page = first.page
                hasMore = first.hasMore
                isShowingCachedData = false
            } else {
                isShowingCachedData = true
            }
            return nil
        } catch {
            return AppError(error)
        }
    }
}
