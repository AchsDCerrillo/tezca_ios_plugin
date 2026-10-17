extension UserDTO {
    func toDomain() -> User { User(id: id, name: name) }
}

extension LoginResponseDTO {
    func toStoredSession() -> StoredSession {
        StoredSession(accessToken: accessToken, refreshToken: refreshToken, userID: user.id, userName: user.name)
    }
}

extension StoredSession {
    func toUser() -> User { User(id: userID, name: userName) }
}
