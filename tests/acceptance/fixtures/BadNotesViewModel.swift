// Acceptance fixture: deliberately breaks IOS-ARCH-001 (imports another feature),
// IOS-ARCH-006 (ViewModel holds a repository resolved from the container) and
// IOS-ARCH-012 (Container registration outside DI/). Copied into NotesFeature/Presentation/Bad/.
import Core
import FactoryKit
import Observation
import PaymentsFeature

@MainActor
@Observable
final class BadNotesViewModel {
    private(set) var count = 0
    private let repository: any BadNotesRepository

    init(repository: any BadNotesRepository = Container.shared.badNotesRepository()) {
        self.repository = repository
    }

    func load() async {
        count = await repository.count()
    }
}

protocol BadNotesRepository: Sendable {
    func count() async -> Int
}

struct InMemoryBadNotesRepository: BadNotesRepository {
    func count() async -> Int { 3 }
}

extension Container {
    var badNotesRepository: Factory<any BadNotesRepository> {
        self { InMemoryBadNotesRepository() }
    }
}
