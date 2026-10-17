import Core
import FactoryKit
import Foundation
import Observation

/// Lists the user's playlists from one SDK flow that emits the cache, then the server copy, then finishes.
///
/// - An empty cache keeps the spinner until the remote value arrives (or the flow ends), so the
///   screen doesn't flash "no playlists" while online.
/// - A failure after something was shown keeps that content and sets `syncError` (banner) instead
///   of replacing the list with the error screen.
/// - If the flow never emits (no session, Firebase not configured), `firstEmissionTimeout` falls back to `.empty`.
/// - Pull-to-refresh and retry restart the flow by bumping `loadID` (the SDK has no separate refresh call).
@MainActor
@Observable
final class PlaylistListViewModel {
    private(set) var state: LoadState<[Playlist]> = .loading
    private(set) var syncError: AppError?
    private(set) var loadID = 0

    @ObservationIgnored private let observeMyPlaylists: ObserveMyPlaylistsUseCase
    @ObservationIgnored private let firstEmissionTimeout: Duration

    init(
        observeMyPlaylists: ObserveMyPlaylistsUseCase = Container.shared.observeMyPlaylistsUseCase(),
        firstEmissionTimeout: Duration = .seconds(15)
    ) {
        self.observeMyPlaylists = observeMyPlaylists
        self.firstEmissionTimeout = firstEmissionTimeout
    }

    func start() async {
        if state.value == nil { state = .loading }
        syncError = nil
        var latest: [Playlist]?

        // Local watchdog, cancelled when this method returns (also when SwiftUI cancels `.task`).
        let watchdog = Task { [weak self, firstEmissionTimeout] in
            try? await Task.sleep(for: firstEmissionTimeout)
            guard !Task.isCancelled, let self, self.state.isLoading else { return }
            self.state = .empty
        }
        defer { watchdog.cancel() }

        do {
            for try await playlists in observeMyPlaylists() {
                latest = playlists
                if !playlists.isEmpty { state = .content(playlists) }
            }
            // Flow finished (cache only when offline, cache + server when online).
            state = Self.state(for: latest ?? [])
        } catch {
            let appError = AppError(error)
            if appError == .cancelled { return }
            if let latest {
                state = Self.state(for: latest)
                syncError = appError
            } else if state.value != nil {
                syncError = appError
            } else {
                state = .error(appError)
            }
        }
    }

    /// Pull-to-refresh: restarts the flow, keeping the current list on screen meanwhile.
    func refresh() {
        loadID += 1
    }

    func retry() {
        state = .loading
        loadID += 1
    }

    func dismissSyncError() {
        syncError = nil
    }

    private static func state(for playlists: [Playlist]) -> LoadState<[Playlist]> {
        playlists.isEmpty ? .empty : .content(playlists)
    }
}
