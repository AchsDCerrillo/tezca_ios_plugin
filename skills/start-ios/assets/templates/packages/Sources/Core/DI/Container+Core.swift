import FactoryKit
import Foundation

public extension Container {
    var appConfiguration: Factory<AppConfiguration> {
        self { AppConfiguration.fromBundle() }.singleton
    }

    var connectivityMonitor: Factory<any ConnectivityMonitoring> {
        self { NetworkConnectivityMonitor() }.singleton
    }

    var secureStore: Factory<any SecureStore> {
        self { KeychainSecureStore() }.singleton
    }

    var pendingOperationStore: Factory<any PendingOperationStore> {
        self { FilePendingOperationStore() }.singleton
    }

    var syncEngine: Factory<SyncEngine> {
        self { SyncEngine(store: self.pendingOperationStore(), connectivity: self.connectivityMonitor()) }.singleton
    }
}
