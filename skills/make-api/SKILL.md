---
name: make-api
description: Create or update API calls in a SwiftUI iOS app (tezca-ios-development) as the remote data source of a feature. It uses Alamofire through the shared APIClient, with an Endpoint enum per feature, Codable DTOs (snake_case JSON, ISO-8601 dates), a a NameRemoteDataSource protocol and implementation, auth and refresh, pagination and multipart, and errors mapped to AppError. Use it whenever the user gives an endpoint, a JSON sample, a curl, a Postman/OpenAPI spec or a backend contract, or wants to call, consume, fetch, post or integrate a REST API or HTTP service in an iOS app, add a new request or change an existing one, even if they don't say 'data source' or 'Alamofire'.
---

# make-api: the remote data source

The remote data source is the only code that knows URLs and JSON shapes. Everything above it works with domain models and `AppError`. Read `../ios-architecture/SKILL.md` first.

**Reference** (compiled): `../ios-architecture/assets/reference-feature/NotesFeature/Data/Remote/`, which has `NotesEndpoint.swift`, `NoteDTO.swift` and `NotesRemoteDataSource.swift`.

## Before you start
1. **Find the feature module.** Read `.tezca-ios.json` and find `Packages/Sources/<Name>Feature`. If the feature doesn't exist yet, run `new-feature`.
   - In KMP mode, check whether the SDK already offers this call. If it does, use `make-usecase` / `kmp-bridge` instead of duplicating the request in Swift.
   - If `"networking": false`, the Networking module is missing. Add it the way `start-ios` does (Alamofire dependency + `Networking` target from its templates) and add `"Networking"` to the feature target.
2. **Collect the contract.** You need the method, the path (relative to the flavor's base URL), the query, the body, a response JSON sample, error responses, and whether auth is needed. If the user only described it loosely, ask for a sample response. Guessing field names produces DTOs that fail at runtime.
   - **If you can't ask** (e.g. a write endpoint wasn't described), use the REST convention that mirrors the read contract, e.g. `POST <collection>` with the item's fields returning the item. Mark it with a `// ASSUMPTION:` comment on the endpoint case, and list it in your output.
3. **Update, don't duplicate.** If `<Name>Endpoint.swift` / `<Name>RemoteDataSource.swift` already exist, add cases and methods to them instead of creating new files.

## Steps

1. **DTOs** go in `Data/Remote/<Name>DTO.swift` (several DTOs can share a file):
   - **Types:** `struct … : Codable, Sendable` (or `Decodable` for responses only), with property names in camelCase. `JSONCoders` converts snake_case keys and ISO-8601 dates automatically.
   - **Custom keys and dates:** add `CodingKeys` only for keys that aren't plain snake_case. Use a custom `init(from:)` for other date formats.
   - **Optionality:** mark a field optional only when the API can omit it or send null. A wrong non-optional gives a `.decoding` error that names the field, which is easy to fix.
   - **Wrappers:** model envelopes (`{ "data": …, "page": 1 }`) as their own DTO and unwrap them in the data source.
   - **Request bodies:** these are DTOs too, named `<Action>Request`.
2. **Endpoint** in `Data/Remote/<Name>Endpoint.swift`: an `enum <Name>Endpoint: Endpoint` with one case per call, and associated values for path IDs, query and body.
   - Implement `path` (no leading slash, e.g. `"notes/\(id)"`), `method`, and, when needed, `query`, `body`, `headers`.
   - Set `requiresAuth` to `false` for public endpoints such as login, register, forgot-password and app config. The default is `true`, which sends the bearer token and retries once after a refresh on 401.
3. **Data source** in `Data/Remote/<Name>RemoteDataSource.swift`:
   - A `protocol <Name>RemoteDataSource: Sendable` with `async throws` methods that return DTOs.
   - `struct Default<Name>RemoteDataSource` holding `let client: any APIClient`. Each method is one line: `try await client.request(<Name>Endpoint.x, as: XDTO.self)`, or `try await client.send(...)` for empty responses. Unwrap envelopes here.
   - Don't catch errors here. `AlamofireAPIClient` already maps them: 401 → `.unauthorized`, 404 → `.notFound`, other 4xx/5xx → `.server(statusCode:message:)` (message read from `{"message": …}`), offline → `.network(.offline)`.
   - If the backend's error body has another shape, adapt `ServerErrorBody` in Networking once, for the whole app.
4. **DI:** in `DI/Container+<Name>.swift` below `// tezca-ios:<feature>-datasources`, add:
   ```swift
   var <name>RemoteDataSource: Factory<any <Name>RemoteDataSource> {
       self { Default<Name>RemoteDataSource(client: self.apiClient()) }
   }
   ```
   Add `import Networking` to that file if it's missing.

## Special cases
- **Login / session:** follow `../ios-architecture/assets/reference-auth/` (compiled and tested). The feature that owns the session (usually Onboarding):
  - stores it with a local data source over Core's `SecureStore` (Keychain)
  - implements `AuthTokenProvider` reading that local data source **directly**: going through the repository creates an `apiClient → tokenProvider → repository → apiClient` cycle that crashes at launch
  - exposes a public facade (`OnboardingSession.hasSession()`, `.tokenProvider()`)
  - is registered in `AppBootstrap.configure()` with `container.authTokenProvider.register { OnboardingSession.tokenProvider() }` (no `.singleton`; the scope comes from Networking)
  - `refreshToken()` calls a refresh endpoint with `requiresAuth == false`, or returns `false` when the API has none
- **Pagination:** return a `Page<Item>` (Core) from the repository. The DTO carries `page`, `totalPages` or `next`.
- **Multipart upload:** add a dedicated method to `APIClient` and `AlamofireAPIClient` that uses `session.upload(multipartFormData:)`, and keep the same error mapping. Don't build URLRequests by hand in features.
- **Non-JSON or binary responses:** download to a file with Alamofire's `download` API, in a new `APIClient` method.

## Verify
- **Build** the `<App>` scheme.
- **Test:** offer a test with `make-tests` that uses `FakeAPIClient` (see `reference-feature/Tests/NotesFakes.swift`) and a decoding test with the user's real JSON sample. A decoding test catches contract mistakes before any UI exists.
- **Quality gate** (when the project has `.tezca-quality/`): run `./quality quick` and fix what it reports with the `validate-quality` skill before you report. The rules this skill most often trips: IOS-ARCH-009 (DTOs stay in `Data/`, mapped in the repository) and IOS-ARCH-001 (endpoints of another feature).

## Output
List the endpoints added, their DTOs, and the data source methods. Then suggest `make-repository` (or `make-usecase` for a remote-only action).
