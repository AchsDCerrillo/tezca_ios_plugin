@preconcurrency import DeepDecibelsSDK
import FirebaseCore
import Foundation

/// One-time SDK start-up, called from `AppBootstrap.configure()`.
///
/// DeepDecibelsSDK uses Firebase Auth/Remote Config, so Firebase must be configured before the SDK
/// makes its first remote call. `FirebaseApp.configure()` crashes without a
/// `GoogleService-Info.plist`, so it only runs when the app bundle contains one.
public enum KMPSDK {
    @MainActor
    public static func initialize(baseURL: URL, bundle: Bundle = .main) {
        if FirebaseApp.app() == nil, bundle.path(forResource: "GoogleService-Info", ofType: "plist") != nil {
            FirebaseApp.configure()
        }
        // The SDK expects the host without a trailing slash (it appends "/path" itself).
        let base = baseURL.absoluteString.trimmingCharacters(in: CharacterSet(charactersIn: "/"))
        SDKInitializer.shared.initialize(configuration: SdkConfiguration(baseUrl: base))
    }

    /// True when Firebase was configured, i.e. the SDK can reach the network.
    public static var canReachRemote: Bool { FirebaseApp.app() != nil }
}
