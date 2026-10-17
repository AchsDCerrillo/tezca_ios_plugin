import OSLog

/// Category-scoped loggers. Use `AppLogger.make("Onboarding")` inside a feature module.
public enum AppLogger {
    public static let subsystem = Bundle.main.bundleIdentifier ?? "app"

    public static func make(_ category: String) -> Logger {
        Logger(subsystem: subsystem, category: category)
    }

    public static let core = make("Core")
    public static let sync = make("Sync")
}
