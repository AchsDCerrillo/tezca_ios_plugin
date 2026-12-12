// swift-tools-version: 5.9
// Tezca quality: SwiftSyntax fact extractor for the IOS-ARCH rules.
// It runs on the Mac (host) toolchain, never on the iOS target. Keep swift-syntax pinned with
// `exact:` and in step with toolchain.swiftSyntax in .tezca-quality/config.json.
import PackageDescription

let package = Package(
    name: "TezcaArchExtract",
    platforms: [.macOS(.v13)],
    products: [
        .executable(name: "tezca-arch-extract", targets: ["TezcaArchExtract"]),
    ],
    dependencies: [
        .package(url: "https://github.com/swiftlang/swift-syntax.git", exact: "603.0.2"),
    ],
    targets: [
        .executableTarget(
            name: "TezcaArchExtract",
            dependencies: [
                .product(name: "SwiftSyntax", package: "swift-syntax"),
                .product(name: "SwiftParser", package: "swift-syntax"),
            ]
        ),
    ]
)
