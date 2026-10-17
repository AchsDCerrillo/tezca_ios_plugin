import Foundation
import os
import Security

/// Small key-value store for secrets (tokens, credentials). Never put these in UserDefaults
/// or the database. Tests and previews use `InMemorySecureStore`.
public protocol SecureStore: Sendable {
    func data(for key: String) throws -> Data?
    func set(_ data: Data?, for key: String) throws
}

public extension SecureStore {
    func value<Value: Decodable>(_ type: Value.Type, for key: String) throws -> Value? {
        try data(for: key).map { try JSONDecoder().decode(Value.self, from: $0) }
    }

    func set<Value: Encodable>(_ value: Value?, for key: String) throws {
        try set(value.map { try JSONEncoder().encode($0) }, for: key)
    }
}

/// Keychain-backed `SecureStore` (generic passwords, this-device-only, after first unlock).
public struct KeychainSecureStore: SecureStore {
    private let service: String

    public init(service: String = Bundle.main.bundleIdentifier ?? "app") {
        self.service = service
    }

    public func data(for key: String) throws -> Data? {
        var query = baseQuery(key)
        query[kSecReturnData as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne
        var result: AnyObject?
        let status = SecItemCopyMatching(query as CFDictionary, &result)
        switch status {
        case errSecSuccess: return result as? Data
        case errSecItemNotFound: return nil
        default: throw AppError.storage("Keychain read failed: \(status)")
        }
    }

    public func set(_ data: Data?, for key: String) throws {
        let query = baseQuery(key)
        SecItemDelete(query as CFDictionary)
        guard let data else { return }
        var attributes = query
        attributes[kSecValueData as String] = data
        attributes[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        let status = SecItemAdd(attributes as CFDictionary, nil)
        guard status == errSecSuccess else { throw AppError.storage("Keychain write failed: \(status)") }
    }

    private func baseQuery(_ key: String) -> [String: Any] {
        [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service, kSecAttrAccount as String: key]
    }
}

public final class InMemorySecureStore: SecureStore {
    private let values = OSAllocatedUnfairLock(initialState: [String: Data]())
    public init() {}
    public func data(for key: String) throws -> Data? { values.withLock { $0[key] } }
    public func set(_ data: Data?, for key: String) throws { values.withLock { $0[key] = data } }
}
