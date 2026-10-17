/// Every screen you can push or present, grouped by feature.
///
/// Routes live here (not in the feature modules) so a feature can navigate to another
/// feature's screen without importing it: `router.push(.notes(.detail(id: 42)))`.
/// `new-feature` adds one case per feature; `make-navigation` adds cases to each feature enum.
public enum AppRoute: Hashable, Sendable {
    // tezca-ios:app-routes
}

extension AppRoute: Identifiable {
    // Hash-based so the conformance also compiles while AppRoute has no cases yet.
    public var id: Int { hashValue }
}
