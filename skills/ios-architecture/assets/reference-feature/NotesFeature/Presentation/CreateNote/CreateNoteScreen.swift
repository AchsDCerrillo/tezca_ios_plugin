import Core
import DesignSystem
import Navigation
import SwiftUI

struct CreateNoteScreen: View {
    @State private var viewModel = CreateNoteViewModel()
    @Environment(Router.self) private var router

    var body: some View {
        CreateNoteContent(
            title: $viewModel.title,
            text: $viewModel.text,
            titleError: viewModel.titleError,
            isSaving: viewModel.isSaving,
            canSave: viewModel.canSave,
            onSave: { Task { await viewModel.save() } },
            onCancel: router.dismiss
        )
        .alert(
            Text("notes.create.failed", bundle: .module),
            isPresented: Binding(get: { viewModel.error != nil }, set: { if !$0 { viewModel.dismissError() } }),
            presenting: viewModel.error
        ) { _ in
            Button("OK", role: .cancel) {}
        } message: { error in
            Text(error.userMessage)
        }
        .onChange(of: viewModel.createdNote) { _, note in
            if note != nil { router.dismiss() }
        }
    }
}

struct CreateNoteContent: View {
    @Environment(\.appTheme) private var theme
    @Binding var title: String
    // Not called `body`: that name belongs to `View.body`.
    @Binding var text: String
    let titleError: String?
    let isSaving: Bool
    let canSave: Bool
    let onSave: () -> Void
    let onCancel: () -> Void

    var body: some View {
        ScrollView {
            VStack(spacing: theme.spacing.md) {
                AppTextField(String(localized: "notes.create.titleField", bundle: .module), text: $title, error: titleError)
                TextEditor(text: $text)
                    .frame(minHeight: 160)
                    .padding(theme.spacing.sm)
                    .background(theme.colors.surfaceVariant, in: .rect(cornerRadius: theme.radius.md))
                PrimaryButton(String(localized: "notes.create.save", bundle: .module), isLoading: isSaving, action: onSave)
                    .disabled(!canSave)
            }
            .padding(theme.spacing.md)
        }
        .background(theme.colors.background)
        .navigationTitle(Text("notes.create", bundle: .module))
        .toolbar {
            ToolbarItem(placement: .cancellationAction) {
                Button(String(localized: "notes.create.cancel", bundle: .module), action: onCancel)
            }
        }
    }
}

#Preview {
    NavigationStack {
        CreateNoteContent(title: .constant(""), text: .constant(""), titleError: "Add a title", isSaving: false, canSave: false, onSave: {}, onCancel: {})
    }
}
