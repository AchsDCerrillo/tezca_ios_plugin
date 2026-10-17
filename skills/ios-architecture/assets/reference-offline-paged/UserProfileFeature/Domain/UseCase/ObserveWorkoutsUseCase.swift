/// Streams the cached workout history, most recent first.
struct ObserveWorkoutsUseCase: Sendable {
    let repository: any WorkoutsRepository

    func callAsFunction() -> AsyncThrowingStream<[Workout], any Error> {
        repository.observeWorkouts()
    }
}
