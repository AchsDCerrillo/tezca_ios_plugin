import Foundation

extension NoteDTO {
    func toDomain() -> Note {
        Note(id: id, title: title, body: body, updatedAt: updatedAt, isPendingSync: false)
    }
}

extension NoteEntity {
    convenience init(_ note: Note) {
        self.init(id: note.id, title: note.title, body: note.body, updatedAt: note.updatedAt, isPendingSync: note.isPendingSync)
    }

    func toDomain() -> Note {
        Note(id: id, title: title, body: body, updatedAt: updatedAt, isPendingSync: isPendingSync)
    }

    func update(from note: Note) {
        title = note.title
        body = note.body
        updatedAt = note.updatedAt
        isPendingSync = note.isPendingSync
    }
}

extension Note {
    func toCreateRequest() -> CreateNoteRequest {
        CreateNoteRequest(id: id, title: title, body: body)
    }
}
