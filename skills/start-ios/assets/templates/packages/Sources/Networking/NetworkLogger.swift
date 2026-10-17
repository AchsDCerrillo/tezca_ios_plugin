import Alamofire
import Core
import Foundation
import OSLog

/// Logs requests and responses in non-production builds only.
final class NetworkLogger: EventMonitor {
    private let logger = AppLogger.make("Network")

    func requestDidResume(_ request: Request) {
        logger.debug("➡️ \(request.description, privacy: .public)")
    }

    func request<Value>(_ request: DataRequest, didParseResponse response: DataResponse<Value, AFError>) {
        let status = response.response?.statusCode ?? -1
        let body = response.data.flatMap { String(data: $0.prefix(2_000), encoding: .utf8) } ?? ""
        logger.debug("⬅️ \(status) \(request.request?.url?.absoluteString ?? "", privacy: .public)\n\(body, privacy: .public)")
    }
}
