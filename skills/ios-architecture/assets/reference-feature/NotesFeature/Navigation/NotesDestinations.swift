import DesignSystem
import Navigation
import SwiftUI

/// Maps `NotesRoute` cases to screens. `AppDestinations` (AppFeature) forwards here,
/// so this is the only public entry point of the module's UI.
public enum NotesDestinations {
    @MainActor
    @ViewBuilder
    public static func view(for route: NotesRoute) -> some View {
        switch route {
        case .root:
            NoteListScreen()
        case .create:
            CreateNoteScreen()
        case .search:
            NoteSearchScreen()
        // tezca-ios:notes-destinations
        }
    }
}
