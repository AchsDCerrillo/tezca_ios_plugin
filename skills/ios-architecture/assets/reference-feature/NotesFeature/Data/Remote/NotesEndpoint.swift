import Networking

/// Every HTTP call of the Notes feature.
enum NotesEndpoint: Endpoint {
    case list(page: Int)
    case create(CreateNoteRequest)
    case search(query: String, page: Int)

    var path: String {
        switch self {
        case .list, .create: "notes"
        case .search: "notes/search"
        }
    }

    var method: HTTPVerb {
        switch self {
        case .list, .search: .get
        case .create: .post
        }
    }

    var query: [String: String] {
        switch self {
        case let .list(page): ["page": String(page)]
        case let .search(query, page): ["q": query, "page": String(page)]
        case .create: [:]
        }
    }

    var body: (any Encodable & Sendable)? {
        switch self {
        case .list, .search: nil
        case let .create(request): request
        }
    }
}
