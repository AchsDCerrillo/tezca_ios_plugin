import Core
import DesignSystem
import Navigation
import SwiftUI

/// The user's playlists. Owns the ViewModel; layout lives in `PlaylistListContent`.
struct PlaylistListScreen: View {
    @State private var viewModel = PlaylistListViewModel()

    var body: some View {
        PlaylistListContent(
            state: viewModel.state,
            syncError: viewModel.syncError,
            onRetry: viewModel.retry,
            onRefresh: viewModel.refresh,
            onDismissSyncError: viewModel.dismissSyncError
        )
        .task(id: viewModel.loadID) { await viewModel.start() }
    }
}

struct PlaylistListContent: View {
    @Environment(\.appTheme) private var theme
    let state: LoadState<[Playlist]>
    let syncError: AppError?
    let onRetry: () -> Void
    let onRefresh: () -> Void
    let onDismissSyncError: () -> Void

    var body: some View {
        StateView(state: state, onRetry: onRetry) { playlists in
            List {
                if let syncError {
                    SyncErrorBanner(message: syncError.userMessage, onDismiss: onDismissSyncError)
                        .listRowBackground(theme.colors.surfaceVariant)
                }
                ForEach(playlists) { playlist in
                    PlaylistRow(playlist: playlist)
                }
            }
            .listStyle(.plain)
            .refreshable { onRefresh() }
        } empty: {
            EmptyStateView(title: String(localized: "playlists.list.empty", bundle: .module), systemImage: "music.note.list")
        }
        .background(theme.colors.background)
        .navigationTitle(Text("playlists.list.title", bundle: .module))
    }
}

private struct PlaylistRow: View {
    @Environment(\.appTheme) private var theme
    let playlist: Playlist

    var body: some View {
        HStack(spacing: theme.spacing.md) {
            AsyncImage(url: playlist.artworkURL) { image in
                image.resizable().scaledToFill()
            } placeholder: {
                Image(systemName: "music.note.list")
                    .foregroundStyle(theme.colors.onSurfaceVariant)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .background(theme.colors.surfaceVariant)
            }
            .frame(width: 56, height: 56)
            .clipShape(RoundedRectangle(cornerRadius: theme.radius.sm))
            .accessibilityHidden(true)

            VStack(alignment: .leading, spacing: theme.spacing.xs) {
                Text(playlist.name)
                    .font(theme.typography.headline)
                    .foregroundStyle(theme.colors.onSurface)
                    .lineLimit(1)
                Text("playlists.list.soundCount \(playlist.soundCount)", bundle: .module)
                    .font(theme.typography.caption)
                    .foregroundStyle(theme.colors.onSurfaceVariant)
            }
            Spacer(minLength: 0)
            if !playlist.isPublic {
                Image(systemName: "lock.fill")
                    .foregroundStyle(theme.colors.onSurfaceVariant)
                    .accessibilityLabel(Text("playlists.list.private", bundle: .module))
            }
        }
        .padding(.vertical, theme.spacing.xs)
        .accessibilityElement(children: .combine)
    }
}

private struct SyncErrorBanner: View {
    @Environment(\.appTheme) private var theme
    let message: String
    let onDismiss: () -> Void

    var body: some View {
        HStack(spacing: theme.spacing.sm) {
            Image(systemName: "exclamationmark.icloud")
                .foregroundStyle(theme.colors.error)
                .accessibilityHidden(true)
            Text(message)
                .font(theme.typography.callout)
                .foregroundStyle(theme.colors.onSurface)
            Spacer(minLength: 0)
            Button(action: onDismiss) {
                Image(systemName: "xmark")
            }
            .buttonStyle(.borderless)
            .accessibilityLabel(Text("playlists.list.dismiss", bundle: .module))
        }
    }
}

#Preview("Content") {
    NavigationStack {
        PlaylistListContent(
            state: .content([
                Playlist(id: 1, name: "Deep Focus", summary: "", artworkURL: nil, soundCount: 4, likes: 12, isPublic: true),
                Playlist(id: 2, name: "Sleep", summary: "", artworkURL: nil, soundCount: 1, likes: 0, isPublic: false),
            ]),
            syncError: .network(.offline),
            onRetry: {}, onRefresh: {}, onDismissSyncError: {}
        )
    }
}

#Preview("Empty") {
    NavigationStack {
        PlaylistListContent(state: .empty, syncError: nil, onRetry: {}, onRefresh: {}, onDismissSyncError: {})
    }
}

#Preview("Error") {
    PlaylistListContent(state: .error(.network(.offline)), syncError: nil, onRetry: {}, onRefresh: {}, onDismissSyncError: {})
}
