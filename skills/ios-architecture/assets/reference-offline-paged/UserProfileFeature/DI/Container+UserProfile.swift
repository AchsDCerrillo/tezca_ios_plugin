import Core
import Database
import FactoryKit
import Networking

// Dependency graph of the UserProfile feature. Each make-* skill adds one computed
// property per type under its marker; ViewModels resolve use cases from here through
// default init arguments, and tests override them with `Container.shared.x.register { ... }`.
extension Container {
    // MARK: Data sources
    var workoutsRemoteDataSource: Factory<any WorkoutsRemoteDataSource> {
        self { DefaultWorkoutsRemoteDataSource(client: self.apiClient()) }
    }

    var workoutsLocalDataSource: Factory<any WorkoutsLocalDataSource> {
        self { DefaultWorkoutsLocalDataSource(database: self.appDatabase()) }.singleton
    }
    // tezca-ios:userProfile-datasources

    // MARK: Repositories
    var workoutsRepository: Factory<any WorkoutsRepository> {
        self {
            DefaultWorkoutsRepository(
                remote: self.workoutsRemoteDataSource(),
                local: self.workoutsLocalDataSource(),
                syncEngine: self.syncEngine()
            )
        }.singleton
    }
    // tezca-ios:userProfile-repositories

    // MARK: Use cases
    var observeWorkoutsUseCase: Factory<ObserveWorkoutsUseCase> {
        self { ObserveWorkoutsUseCase(repository: self.workoutsRepository()) }
    }

    var refreshWorkoutsUseCase: Factory<RefreshWorkoutsUseCase> {
        self { RefreshWorkoutsUseCase(repository: self.workoutsRepository()) }
    }

    var loadMoreWorkoutsUseCase: Factory<LoadMoreWorkoutsUseCase> {
        self { LoadMoreWorkoutsUseCase(repository: self.workoutsRepository()) }
    }

    var addWorkoutUseCase: Factory<AddWorkoutUseCase> {
        self { AddWorkoutUseCase(repository: self.workoutsRepository()) }
    }
    // tezca-ios:userProfile-usecases
}
