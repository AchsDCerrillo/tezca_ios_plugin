import Core
import FactoryKit

extension Container {
    var notesRepository: Factory<any NotesRepository> {
        self { FakeBackedNotesRepository() }.singleton
    }
    // tezca-ios:notes-repositories

    // tezca-ios:notes-usecases
}
