import Networking

/// Every HTTP call of the workout history.
enum WorkoutsEndpoint: Endpoint {
    case list(page: Int)
    // ASSUMPTION: the create contract wasn't given. It mirrors the read contract:
    // `POST workouts` with `{id, title, duration_minutes, performed_at}` returning the saved workout,
    // and the server accepts the client-generated id.
    case create(CreateWorkoutRequest)

    var path: String {
        switch self {
        case .list, .create: "workouts"
        }
    }

    var method: HTTPVerb {
        switch self {
        case .list: .get
        case .create: .post
        }
    }

    var query: [String: String] {
        switch self {
        case let .list(page): ["page": String(page)]
        case .create: [:]
        }
    }

    var body: (any Encodable & Sendable)? {
        switch self {
        case .list: nil
        case let .create(request): request
        }
    }
}
