// Acceptance fixture: an async Swift Testing case that must fail first (wrong expectation),
// so the run shows IOS-TEST-002 with a file:line.
import Testing
@testable import NotesFeature

@Suite("Acceptance")
struct AsyncCountTests {
    @Test func countsNotes() async {
        let repository = InMemoryBadNotesRepository()
        #expect(await repository.count() == 4)  // deliberately wrong
    }
}
