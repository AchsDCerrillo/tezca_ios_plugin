import Alamofire
import Foundation

/// Adds `Authorization: Bearer <token>` and retries once after refreshing on 401.
struct AuthInterceptor: RequestInterceptor {
    let tokenProvider: any AuthTokenProvider

    func adapt(_ urlRequest: URLRequest, for session: Session, completion: @escaping @Sendable (Result<URLRequest, any Error>) -> Void) {
        Task {
            var request = urlRequest
            if let token = await tokenProvider.accessToken() {
                request.headers.add(.authorization(bearerToken: token))
            }
            completion(.success(request))
        }
    }

    func retry(_ request: Request, for session: Session, dueTo error: any Error, completion: @escaping @Sendable (RetryResult) -> Void) {
        guard request.response?.statusCode == 401, request.retryCount == 0 else {
            completion(.doNotRetry)
            return
        }
        Task {
            completion(await tokenProvider.refreshToken() ? .retry : .doNotRetry)
        }
    }
}
