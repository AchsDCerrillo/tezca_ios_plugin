import Core
@preconcurrency import DeepDecibelsSDK
import KMPBridge

/// Streams the current user's playlists: the local cache first, then the server copy when the
/// device is online (`emitRemoteValues`). The SDK flow finishes after the remote emission.
struct ObserveMyPlaylistsUseCase: Sendable {
    static let pageSize = 50

    /// The SDK call, behind a closure so tests can pass a fake stream (Kotlin classes can't be faked).
    var source: @Sendable (_ page: Int, _ online: Bool) -> AsyncThrowingStream<[Playlist], any Swift.Error> = { page, online in
        let sdk = PlaylistUseCasesFactory.shared.getMyPlaylistsUseCaseV2
        return KMPBridge.stream(
            sdk.invoke(page: Int32(page), pageSize: Int32(ObserveMyPlaylistsUseCase.pageSize), query: nil, sortOrder: nil,
                       startDate: nil, endDate: nil, orderBy: nil, emitLocalValues: true, emitRemoteValues: online),
            as: Pagination<DeepDecibelsSDK.Playlist>.self
        ) { ($0.data as? [DeepDecibelsSDK.Playlist] ?? []).map(Playlist.init(sdk:)) }
    }
    let connectivity: any ConnectivityMonitoring

    func callAsFunction(page: Int = 1) -> AsyncThrowingStream<[Playlist], any Swift.Error> {
        source(page, connectivity.isConnected && KMPSDK.canReachRemote)
    }
}
