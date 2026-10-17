import AppFeature
import SwiftUI

@main
struct __APP_NAME__App: App {
    init() {
        AppBootstrap.configure()
    }

    var body: some Scene {
        WindowGroup {
            AppRootView()
        }
    }
}
