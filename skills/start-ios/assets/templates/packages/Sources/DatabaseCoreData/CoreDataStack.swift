import CoreData
import Core
import Foundation

/// One Core Data stack per feature module.
///
/// Each feature owns its `.xcdatamodeld` inside `Sources/<Feature>/Resources/` and builds its
/// stack with `CoreDataStack(modelName: "Notes", bundle: .module)`, so modules never share a
/// model file. Writes happen on background contexts; `changes` lets DAOs expose reactive streams.
public final class CoreDataStack: @unchecked Sendable {
    // NSPersistentContainer is thread-safe for the operations used here
    // (creating background contexts, reading viewContext on the main thread).
    public let container: NSPersistentContainer
    public let changes = ChangeSignal()

    public init(modelName: String, bundle: Bundle, inMemory: Bool = false) {
        guard let url = bundle.url(forResource: modelName, withExtension: "momd"),
              let model = NSManagedObjectModel(contentsOf: url) else {
            fatalError("Core Data model \(modelName).momd not found in \(bundle.bundlePath)")
        }
        container = NSPersistentContainer(name: modelName, managedObjectModel: model)
        if inMemory {
            container.persistentStoreDescriptions.first?.url = URL(fileURLWithPath: "/dev/null")
        }
        container.persistentStoreDescriptions.first?.shouldMigrateStoreAutomatically = true
        container.persistentStoreDescriptions.first?.shouldInferMappingModelAutomatically = true
        container.loadPersistentStores { _, error in
            if let error { fatalError("Core Data store failed to load: \(error)") }
        }
        container.viewContext.automaticallyMergesChangesFromParent = true
    }

    /// Runs `block` on a fresh background context and saves it if anything changed.
    public func write<T: Sendable>(_ block: @escaping @Sendable (NSManagedObjectContext) throws -> T) async throws -> T {
        let context = container.newBackgroundContext()
        context.mergePolicy = NSMergePolicy.mergeByPropertyObjectTrump
        let result = try await context.perform {
            let value = try block(context)
            if context.hasChanges { try context.save() }
            return value
        }
        changes.notify()
        return result
    }

    /// Runs a read-only `block` on a background context.
    public func read<T: Sendable>(_ block: @escaping @Sendable (NSManagedObjectContext) throws -> T) async throws -> T {
        let context = container.newBackgroundContext()
        return try await context.perform { try block(context) }
    }
}
