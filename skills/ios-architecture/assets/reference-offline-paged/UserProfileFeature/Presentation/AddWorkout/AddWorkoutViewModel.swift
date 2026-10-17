import Core
import FactoryKit
import Foundation
import Observation

/// Form to log a workout. Saving works offline: the workout is stored locally and synced later.
@MainActor
@Observable
final class AddWorkoutViewModel {
    var title = "" { didSet { titleError = nil } }
    var durationMinutes = 45 { didSet { durationError = nil } }
    var performedAt: Date { didSet { performedAtError = nil } }

    private(set) var titleError: String?
    private(set) var durationError: String?
    private(set) var performedAtError: String?
    private(set) var isSaving = false
    private(set) var error: AppError?
    /// One-shot event: the screen dismisses when it becomes non-nil.
    private(set) var createdWorkout: Workout?

    var canSave: Bool { !title.trimmingCharacters(in: .whitespaces).isEmpty && !isSaving }

    private let addWorkout: AddWorkoutUseCase

    init(addWorkout: AddWorkoutUseCase = Container.shared.addWorkoutUseCase(), performedAt: Date = .now) {
        self.addWorkout = addWorkout
        self.performedAt = performedAt
    }

    func save() async {
        guard !isSaving else { return }
        isSaving = true
        error = nil
        defer { isSaving = false }
        do {
            createdWorkout = try await addWorkout(title: title, durationMinutes: durationMinutes, performedAt: performedAt)
        } catch let AppError.validation(field, reason) {
            switch field {
            case "title":
                titleError = reason == "tooLong"
                    ? String(localized: "userProfile.addWorkout.titleTooLong", bundle: .module)
                    : String(localized: "userProfile.addWorkout.titleRequired", bundle: .module)
            case "duration":
                durationError = String(localized: "userProfile.addWorkout.durationOutOfRange", bundle: .module)
            default:
                performedAtError = String(localized: "userProfile.addWorkout.dateInFuture", bundle: .module)
            }
        } catch {
            self.error = AppError(error)
        }
    }

    func dismissError() { error = nil }
}
