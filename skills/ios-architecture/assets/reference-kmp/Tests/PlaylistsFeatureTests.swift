@testable import PlaylistsFeature
import Core
import Testing

@Suite("PlaylistListViewModel")
@MainActor
struct PlaylistListViewModelTests {
    private let sample = [
        Playlist(id: 1, name: "Focus", summary: "", artworkURL: nil, soundCount: 3, likes: 0, isPublic: true),
    ]

    private func makeViewModel(
        _ emissions: [[Playlist]], failure: AppError? = nil, timeout: Duration = .seconds(5)
    ) -> PlaylistListViewModel {
        let useCase = ObserveMyPlaylistsUseCase(
            source: { _, _ in
                AsyncThrowingStream { continuation in
                    for value in emissions { continuation.yield(value) }
                    continuation.finish(throwing: failure)
                }
            },
            connectivity: StaticConnectivityMonitor(isConnected: true)
        )
        return PlaylistListViewModel(observeMyPlaylists: useCase, firstEmissionTimeout: timeout)
    }

    @Test func cacheThenRemoteShowsRemoteContent() async {
        let vm = makeViewModel([[], sample])
        await vm.start()
        #expect(vm.state == .content(sample))
        #expect(vm.syncError == nil)
    }

    @Test func emptyEverywhereShowsEmpty() async {
        let vm = makeViewModel([[], []])
        await vm.start()
        #expect(vm.state == .empty)
    }

    @Test func remoteFailureAfterCacheKeepsContentAndShowsBanner() async {
        let vm = makeViewModel([sample], failure: .network(.offline))
        await vm.start()
        #expect(vm.state == .content(sample))
        #expect(vm.syncError == .network(.offline))
    }

    @Test func failureBeforeAnyEmissionShowsError() async {
        let vm = makeViewModel([], failure: .unauthorized)
        await vm.start()
        #expect(vm.state == .error(.unauthorized))
    }

    @Test func retryRestartsLoading() async {
        let vm = makeViewModel([], failure: .unauthorized)
        await vm.start()
        vm.retry()
        #expect(vm.state == .loading)
        #expect(vm.loadID == 1)
    }
}
