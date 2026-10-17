import Core
import DesignSystem
import Foundation
import Navigation
import SwiftUI

/// Presented as a sheet from the workout history.
struct AddWorkoutScreen: View {
    @State private var viewModel = AddWorkoutViewModel()
    @Environment(Router.self) private var router

    var body: some View {
        AddWorkoutContent(
            title: $viewModel.title,
            durationMinutes: $viewModel.durationMinutes,
            performedAt: $viewModel.performedAt,
            titleError: viewModel.titleError,
            durationError: viewModel.durationError,
            performedAtError: viewModel.performedAtError,
            isSaving: viewModel.isSaving,
            canSave: viewModel.canSave,
            onSave: { Task { await viewModel.save() } },
            onCancel: router.dismiss
        )
        .alert(
            Text("userProfile.addWorkout.failed", bundle: .module),
            isPresented: Binding(get: { viewModel.error != nil }, set: { if !$0 { viewModel.dismissError() } }),
            presenting: viewModel.error
        ) { _ in
            Button(String(localized: "userProfile.addWorkout.ok", bundle: .module), role: .cancel) {}
        } message: { error in
            Text(error.userMessage)
        }
        .onChange(of: viewModel.createdWorkout) { _, workout in
            if workout != nil { router.dismiss() }
        }
    }
}

struct AddWorkoutContent: View {
    @Environment(\.appTheme) private var theme
    @Binding var title: String
    @Binding var durationMinutes: Int
    @Binding var performedAt: Date
    let titleError: String?
    let durationError: String?
    let performedAtError: String?
    let isSaving: Bool
    let canSave: Bool
    let onSave: () -> Void
    let onCancel: () -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: theme.spacing.md) {
                AppTextField(String(localized: "userProfile.addWorkout.titleField", bundle: .module), text: $title, error: titleError)

                Stepper(value: $durationMinutes, in: AddWorkoutUseCase.durationRange, step: 5) {
                    Text(
                        String(localized: "userProfile.addWorkout.durationField", bundle: .module) + ": " +
                        Measurement(value: Double(durationMinutes), unit: UnitDuration.minutes).formatted(.measurement(width: .abbreviated))
                    )
                    .font(theme.typography.body)
                    .foregroundStyle(theme.colors.onSurface)
                }
                .padding(theme.spacing.md)
                .background(theme.colors.surfaceVariant, in: .rect(cornerRadius: theme.radius.md))
                fieldError(durationError)

                DatePicker(selection: $performedAt, in: ...Date.now) {
                    Text("userProfile.addWorkout.dateField", bundle: .module)
                        .font(theme.typography.body)
                        .foregroundStyle(theme.colors.onSurface)
                }
                .padding(theme.spacing.md)
                .background(theme.colors.surfaceVariant, in: .rect(cornerRadius: theme.radius.md))
                fieldError(performedAtError)

                PrimaryButton(String(localized: "userProfile.addWorkout.save", bundle: .module), isLoading: isSaving, action: onSave)
                    .disabled(!canSave)
            }
            .padding(theme.spacing.md)
        }
        .background(theme.colors.background)
        .navigationTitle(Text("userProfile.addWorkout.title", bundle: .module))
        .toolbar {
            ToolbarItem(placement: .cancellationAction) {
                Button(String(localized: "userProfile.addWorkout.cancel", bundle: .module), action: onCancel)
            }
        }
    }

    @ViewBuilder
    private func fieldError(_ message: String?) -> some View {
        if let message {
            Text(message)
                .font(theme.typography.caption)
                .foregroundStyle(theme.colors.error)
        }
    }
}

#Preview("Empty form") {
    NavigationStack {
        AddWorkoutContent(
            title: .constant(""), durationMinutes: .constant(45), performedAt: .constant(.now),
            titleError: nil, durationError: nil, performedAtError: nil,
            isSaving: false, canSave: false, onSave: {}, onCancel: {}
        )
    }
}

#Preview("Errors") {
    NavigationStack {
        AddWorkoutContent(
            title: .constant(""), durationMinutes: .constant(45), performedAt: .constant(.now),
            titleError: "Add a title", durationError: nil, performedAtError: "The date can't be in the future",
            isSaving: false, canSave: false, onSave: {}, onCancel: {}
        )
    }
}
