import Database
import SwiftData
import NotesFeature
// tezca-ios:feature-imports

/// Every feature's SwiftData models. `make-database` appends `<Feature>Models.all`.
enum AppDatabaseModels {
    static var all: [any PersistentModel.Type] {
        let modules: [[any PersistentModel.Type]] = [
            NotesModels.all,
            // tezca-ios:database-models
        ]
        return modules.flatMap { $0 }
    }
}
