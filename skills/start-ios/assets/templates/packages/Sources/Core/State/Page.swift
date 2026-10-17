/// One page of a paginated result.
public struct Page<Item: Sendable>: Sendable {
    public let items: [Item]
    public let page: Int
    public let hasMore: Bool

    public init(items: [Item], page: Int, hasMore: Bool) {
        self.items = items
        self.page = page
        self.hasMore = hasMore
    }
}

extension Page: Equatable where Item: Equatable {}
