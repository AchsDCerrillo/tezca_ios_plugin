import Core
import DesignSystem
import Foundation
import Navigation
import SwiftUI

/// Owns the ViewModel and connects it to navigation. Layout lives in `WorkoutHistoryContent`.
struct WorkoutHistoryScreen: View {
    @State private var viewModel = WorkoutHistoryViewModel()
    @Environment(Router.self) private var router

    var body: some View {
        WorkoutHistoryContent(
            state: viewModel.state,
            isLoadingMore: viewModel.isLoadingMore,
            isShowingCachedData: viewModel.isShowingCachedData,
            onRetry: viewModel.retry,
            onRefresh: { await viewModel.refresh() },
            onItemAppear: { await viewModel.loadMoreIfNeeded(currentItem: $0) },
            onAdd: { router.present(.userProfile(.addWorkout)) }
        )
        .task(id: viewModel.loadID) { await viewModel.start() }
    }
}

struct WorkoutHistoryContent: View {
    @Environment(\.appTheme) private var theme
    let state: LoadState<[Workout]>
    let isLoadingMore: Bool
    let isShowingCachedData: Bool
    let onRetry: () -> Void
    let onRefresh: () async -> Void
    let onItemAppear: (Workout) async -> Void
    let onAdd: () -> Void

    var body: some View {
        StateView(state: state, onRetry: onRetry) { workouts in
            List {
                if isShowingCachedData {
                    Label(String(localized: "userProfile.workoutHistory.offline", bundle: .module), systemImage: "wifi.slash")
                        .font(theme.typography.caption)
                        .foregroundStyle(theme.colors.onSurfaceVariant)
                }
                ForEach(workouts) { workout in
                    WorkoutRow(workout: workout)
                        .task { await onItemAppear(workout) }
                }
                if isLoadingMore {
                    ProgressView().frame(maxWidth: .infinity)
                }
            }
            .refreshable { await onRefresh() }
        } empty: {
            // Wrapped in a List so pull-to-refresh also works on an empty history.
            List {
                EmptyStateView(title: String(localized: "userProfile.workoutHistory.empty", bundle: .module), systemImage: "figure.strengthtraining.traditional")
                    .listRowBackground(Color.clear)
            }
            .refreshable { await onRefresh() }
        }
        .background(theme.colors.background)
        .navigationTitle(Text("userProfile.workoutHistory.title", bundle: .module))
        .toolbar {
            Button(action: onAdd) {
                Label(String(localized: "userProfile.workoutHistory.add", bundle: .module), systemImage: "plus")
            }
        }
    }
}

private struct WorkoutRow: View {
    @Environment(\.appTheme) private var theme
    let workout: Workout

    var body: some View {
        HStack(spacing: theme.spacing.md) {
            VStack(alignment: .leading, spacing: theme.spacing.xs) {
                Text(workout.title)
                    .font(theme.typography.headline)
                    .foregroundStyle(theme.colors.onSurface)
                Text(workout.performedAt.formatted(date: .abbreviated, time: .shortened))
                    .font(theme.typography.callout)
                    .foregroundStyle(theme.colors.onSurfaceVariant)
            }
            Spacer()
            Text(Measurement(value: Double(workout.durationMinutes), unit: UnitDuration.minutes).formatted(.measurement(width: .abbreviated)))
                .font(theme.typography.callout)
                .foregroundStyle(theme.colors.onSurfaceVariant)
            if workout.syncFailed {
                Image(systemName: "exclamationmark.icloud")
                    .foregroundStyle(theme.colors.error)
                    .accessibilityLabel(Text("userProfile.workoutHistory.syncFailed", bundle: .module))
            } else if workout.isPendingSync {
                Image(systemName: "icloud.and.arrow.up")
                    .foregroundStyle(theme.colors.onSurfaceVariant)
                    .accessibilityLabel(Text("userProfile.workoutHistory.pendingSync", bundle: .module))
            }
        }
        .accessibilityElement(children: .combine)
    }
}

#Preview("Content") {
    NavigationStack {
        WorkoutHistoryContent(
            state: .content([
                Workout(id: "10", title: "Leg day", durationMinutes: 55, performedAt: .now),
                Workout(id: "11", title: "Push", durationMinutes: 40, performedAt: .now.addingTimeInterval(-86_400), isPendingSync: true),
                Workout(id: "12", title: "Run", durationMinutes: 30, performedAt: .now.addingTimeInterval(-172_800), syncFailed: true),
            ]),
            isLoadingMore: true,
            isShowingCachedData: true,
            onRetry: {}, onRefresh: {}, onItemAppear: { _ in }, onAdd: {}
        )
    }
}

#Preview("Empty") {
    NavigationStack {
        WorkoutHistoryContent(state: .empty, isLoadingMore: false, isShowingCachedData: false, onRetry: {}, onRefresh: {}, onItemAppear: { _ in }, onAdd: {})
    }
}

#Preview("Error") {
    WorkoutHistoryContent(state: .error(.network(.offline)), isLoadingMore: false, isShowingCachedData: false, onRetry: {}, onRefresh: {}, onItemAppear: { _ in }, onAdd: {})
}
