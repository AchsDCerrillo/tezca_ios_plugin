@preconcurrency import DeepDecibelsSDK
import Foundation

/// A playlist owned by the current user, as the UI needs it. Kotlin types stop here.
struct Playlist: Identifiable, Hashable, Sendable {
    let id: Int
    let name: String
    let summary: String
    let artworkURL: URL?
    let soundCount: Int
    let likes: Int
    let isPublic: Bool

    init(id: Int, name: String, summary: String, artworkURL: URL?, soundCount: Int, likes: Int, isPublic: Bool) {
        self.id = id
        self.name = name
        self.summary = summary
        self.artworkURL = artworkURL
        self.soundCount = soundCount
        self.likes = likes
        self.isPublic = isPublic
    }

    init(sdk: DeepDecibelsSDK.Playlist) {
        self.init(
            id: Int(sdk.id),
            name: sdk.name,
            summary: sdk.description_,
            artworkURL: URL(string: sdk.signedArtworkUrl ?? sdk.artworkUrl),
            soundCount: sdk.sounds.count,
            likes: Int(sdk.likes),
            isPublic: sdk.isPublic
        )
    }
}
