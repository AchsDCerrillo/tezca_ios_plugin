// swift-tools-version: 6.0
import PackageDescription
let package = Package(name: "Modules", platforms: [.iOS(.v17)], products: [.library(name: "Home", targets: ["Home"])], targets: [.target(name: "Home"), .testTarget(name: "HomeTests", dependencies: ["Home"])])
