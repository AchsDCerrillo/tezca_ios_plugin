// tezca-arch-extract: parses Swift files with SwiftSyntax and writes the facts the
// IOS-ARCH rules need (imports, declarations, references, member accesses) as JSON.
// It makes no decisions: the rules live in .tezca-quality/bin/qlib/arch.py.
//
// Usage: tezca-arch-extract --root <repo> --output <facts.json> <relative paths...>

import Foundation
import SwiftParser
import SwiftSyntax

struct ImportFact: Encodable { let module: String; let line: Int }
struct PropertyFact: Encodable { let name: String; let type: String; let initializer: String; let attributes: [String]; let line: Int }
struct ParamFact: Encodable { let name: String; let type: String; let `default`: String; let line: Int }
struct RefFact: Encodable { let name: String; let line: Int }
struct AccessFact: Encodable { let expr: String; let line: Int }
struct UncheckedFact: Encodable { let type: String; let line: Int }
struct PublicFact: Encodable { let name: String; let kind: String; let line: Int; let topLevel: Bool }
struct LineFact: Encodable { let line: Int }

final class TypeFact: Encodable {
    let kind: String
    let name: String
    let line: Int
    let attributes: [String]
    let modifiers: [String]
    let inherits: [String]
    let parent: String?
    var storedProperties: [PropertyFact] = []
    var initParams: [ParamFact] = []

    init(kind: String, name: String, line: Int, attributes: [String], modifiers: [String], inherits: [String], parent: String?) {
        self.kind = kind
        self.name = name
        self.line = line
        self.attributes = attributes
        self.modifiers = modifiers
        self.inherits = inherits
        self.parent = parent
    }
}

struct FileFacts: Encodable {
    let path: String
    var imports: [ImportFact] = []
    var types: [TypeFact] = []
    var references: [RefFact] = []
    var memberAccesses: [AccessFact] = []
    var uncheckedSendable: [UncheckedFact] = []
    var publicDecls: [PublicFact] = []
    var containerExtensions: [LineFact] = []
}

struct Output: Encodable {
    let version: Int
    let files: [FileFacts]
}

final class FactsVisitor: SyntaxVisitor {
    private let converter: SourceLocationConverter
    private(set) var facts: FileFacts
    private var stack: [TypeFact] = []
    private var seenReferences = Set<String>()

    init(path: String, tree: SourceFileSyntax) {
        converter = SourceLocationConverter(fileName: path, tree: tree)
        facts = FileFacts(path: path)
        super.init(viewMode: .sourceAccurate)
    }

    private func line(_ node: some SyntaxProtocol) -> Int {
        node.startLocation(converter: converter).line
    }

    private func attributeNames(_ list: AttributeListSyntax) -> [String] {
        list.compactMap { element -> String? in
            if case .attribute(let attribute) = element {
                return attribute.attributeName.trimmedDescription
            }
            return nil
        }
    }

    private func modifierNames(_ list: DeclModifierListSyntax) -> [String] {
        list.map { $0.name.text }
    }

    private func enter(kind: String, name: String, node: some SyntaxProtocol, attributes: AttributeListSyntax,
                       modifiers: DeclModifierListSyntax, inheritance: InheritanceClauseSyntax?) {
        let inherits = inheritance?.inheritedTypes.map { $0.type.trimmedDescription } ?? []
        let mods = modifierNames(modifiers)
        let fact = TypeFact(kind: kind, name: name, line: line(node), attributes: attributeNames(attributes),
                            modifiers: mods, inherits: inherits, parent: stack.last?.name)
        for inherited in inherits where inherited.contains("@unchecked") && inherited.contains("Sendable") {
            facts.uncheckedSendable.append(UncheckedFact(type: name, line: line(node)))
        }
        if mods.contains("public") || mods.contains("open") {
            facts.publicDecls.append(PublicFact(name: name, kind: kind, line: line(node), topLevel: stack.isEmpty))
        }
        facts.types.append(fact)
        stack.append(fact)
    }

    private func leave() {
        _ = stack.popLast()
    }

    /// True when `node` is a direct member of the innermost type being visited.
    private func isDirectMember(_ node: some SyntaxProtocol) -> Bool {
        guard !stack.isEmpty, let item = node.parent?.as(MemberBlockItemSyntax.self) else { return false }
        return item.parent?.parent?.as(MemberBlockSyntax.self) != nil
    }

    // MARK: imports

    override func visit(_ node: ImportDeclSyntax) -> SyntaxVisitorContinueKind {
        if let first = node.path.first {
            facts.imports.append(ImportFact(module: first.name.text, line: line(node)))
        }
        return .skipChildren
    }

    // MARK: type declarations

    override func visit(_ node: ClassDeclSyntax) -> SyntaxVisitorContinueKind {
        enter(kind: "class", name: node.name.text, node: node, attributes: node.attributes, modifiers: node.modifiers,
              inheritance: node.inheritanceClause)
        return .visitChildren
    }
    override func visitPost(_ node: ClassDeclSyntax) { leave() }

    override func visit(_ node: StructDeclSyntax) -> SyntaxVisitorContinueKind {
        enter(kind: "struct", name: node.name.text, node: node, attributes: node.attributes, modifiers: node.modifiers,
              inheritance: node.inheritanceClause)
        return .visitChildren
    }
    override func visitPost(_ node: StructDeclSyntax) { leave() }

    override func visit(_ node: EnumDeclSyntax) -> SyntaxVisitorContinueKind {
        enter(kind: "enum", name: node.name.text, node: node, attributes: node.attributes, modifiers: node.modifiers,
              inheritance: node.inheritanceClause)
        return .visitChildren
    }
    override func visitPost(_ node: EnumDeclSyntax) { leave() }

    override func visit(_ node: ActorDeclSyntax) -> SyntaxVisitorContinueKind {
        enter(kind: "actor", name: node.name.text, node: node, attributes: node.attributes, modifiers: node.modifiers,
              inheritance: node.inheritanceClause)
        return .visitChildren
    }
    override func visitPost(_ node: ActorDeclSyntax) { leave() }

    override func visit(_ node: ProtocolDeclSyntax) -> SyntaxVisitorContinueKind {
        enter(kind: "protocol", name: node.name.text, node: node, attributes: node.attributes, modifiers: node.modifiers,
              inheritance: node.inheritanceClause)
        return .visitChildren
    }
    override func visitPost(_ node: ProtocolDeclSyntax) { leave() }

    override func visit(_ node: ExtensionDeclSyntax) -> SyntaxVisitorContinueKind {
        let extended = node.extendedType.trimmedDescription
        if extended == "Container" || extended.hasSuffix(".Container") {
            facts.containerExtensions.append(LineFact(line: line(node)))
        }
        enter(kind: "extension", name: extended, node: node, attributes: node.attributes, modifiers: node.modifiers,
              inheritance: node.inheritanceClause)
        return .visitChildren
    }
    override func visitPost(_ node: ExtensionDeclSyntax) { leave() }

    // MARK: members

    override func visit(_ node: VariableDeclSyntax) -> SyntaxVisitorContinueKind {
        let mods = modifierNames(node.modifiers)
        if stack.isEmpty && (mods.contains("public") || mods.contains("open")) {
            for binding in node.bindings {
                facts.publicDecls.append(PublicFact(name: binding.pattern.trimmedDescription, kind: "var", line: line(node), topLevel: true))
            }
        }
        guard isDirectMember(node), !mods.contains("static"), !mods.contains("class"), let owner = stack.last else {
            return .visitChildren
        }
        // Full attribute text without "@", so property wrappers keep their arguments:
        // `@Injected(\.notesRepository)` -> "Injected(\.notesRepository)".
        let attributes: [String] = node.attributes.compactMap { element -> String? in
            if case .attribute(let attribute) = element {
                return String(attribute.trimmedDescription.dropFirst())
            }
            return nil
        }
        for binding in node.bindings where isStored(binding) {
            let initializer = binding.initializer?.value.trimmedDescription ?? ""
            owner.storedProperties.append(PropertyFact(
                name: binding.pattern.trimmedDescription,
                type: binding.typeAnnotation?.type.trimmedDescription ?? "",
                initializer: String(initializer.prefix(120)),
                attributes: attributes,
                line: line(binding)))
        }
        return .visitChildren
    }

    private func isStored(_ binding: PatternBindingSyntax) -> Bool {
        guard let block = binding.accessorBlock else { return true }
        switch block.accessors {
        case .getter:
            return false
        case .accessors(let list):
            // Only observers (willSet/didSet) keep a property stored.
            return list.allSatisfy { ["willSet", "didSet"].contains($0.accessorSpecifier.text) }
        }
    }

    override func visit(_ node: InitializerDeclSyntax) -> SyntaxVisitorContinueKind {
        if isDirectMember(node), let owner = stack.last {
            for param in node.signature.parameterClause.parameters {
                let name = (param.secondName ?? param.firstName).text
                owner.initParams.append(ParamFact(
                    name: name,
                    type: param.type.trimmedDescription,
                    default: param.defaultValue?.value.trimmedDescription ?? "",
                    line: line(param)))
            }
        }
        return .visitChildren
    }

    override func visit(_ node: FunctionDeclSyntax) -> SyntaxVisitorContinueKind {
        let mods = modifierNames(node.modifiers)
        if stack.isEmpty && (mods.contains("public") || mods.contains("open")) {
            facts.publicDecls.append(PublicFact(name: node.name.text, kind: "func", line: line(node), topLevel: true))
        }
        return .visitChildren
    }

    override func visit(_ node: TypeAliasDeclSyntax) -> SyntaxVisitorContinueKind {
        let mods = modifierNames(node.modifiers)
        if stack.isEmpty && (mods.contains("public") || mods.contains("open")) {
            facts.publicDecls.append(PublicFact(name: node.name.text, kind: "typealias", line: line(node), topLevel: true))
        }
        return .visitChildren
    }

    // MARK: references

    private func reference(_ name: String, _ node: some SyntaxProtocol) {
        guard let first = name.unicodeScalars.first, CharacterSet.uppercaseLetters.contains(first) else { return }
        if seenReferences.insert(name).inserted {
            facts.references.append(RefFact(name: name, line: line(node)))
        }
    }

    override func visit(_ node: IdentifierTypeSyntax) -> SyntaxVisitorContinueKind {
        reference(node.name.text, node)
        return .visitChildren
    }

    override func visit(_ node: DeclReferenceExprSyntax) -> SyntaxVisitorContinueKind {
        reference(node.baseName.text, node)
        return .visitChildren
    }

    override func visit(_ node: MemberAccessExprSyntax) -> SyntaxVisitorContinueKind {
        // Record only the outermost access of a chain: `Container.shared.notesRepository`.
        if node.parent?.as(MemberAccessExprSyntax.self) == nil {
            var parts = [node.declName.baseName.text]
            var current = node.base
            var complete = true
            while let base = current {
                if let member = base.as(MemberAccessExprSyntax.self) {
                    parts.insert(member.declName.baseName.text, at: 0)
                    current = member.base
                } else if let ref = base.as(DeclReferenceExprSyntax.self) {
                    parts.insert(ref.baseName.text, at: 0)
                    current = nil
                } else {
                    complete = false
                    current = nil
                }
            }
            facts.memberAccesses.append(AccessFact(expr: (complete ? "" : "?.") + parts.joined(separator: "."), line: line(node)))
        }
        return .visitChildren
    }
}

// MARK: - CLI

var root = FileManager.default.currentDirectoryPath
var outputPath: String?
var files: [String] = []
var args = CommandLine.arguments.dropFirst().makeIterator()
while let arg = args.next() {
    switch arg {
    case "--root": root = args.next() ?? root
    case "--output": outputPath = args.next()
    case "--help", "-h":
        print("tezca-arch-extract --root <repo> --output <facts.json> <relative paths...>")
        exit(0)
    default: files.append(arg)
    }
}

var results: [FileFacts] = []
var failures = 0
for relative in files.sorted() {
    let url = URL(fileURLWithPath: root).appendingPathComponent(relative)
    guard let source = try? String(contentsOf: url, encoding: .utf8) else {
        FileHandle.standardError.write(Data("tezca-arch-extract: cannot read \(relative)\n".utf8))
        failures += 1
        continue
    }
    let tree = Parser.parse(source: source)
    let visitor = FactsVisitor(path: relative, tree: tree)
    visitor.walk(tree)
    results.append(visitor.facts)
}

let encoder = JSONEncoder()
encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
do {
    let data = try encoder.encode(Output(version: 1, files: results))
    if let outputPath {
        try data.write(to: URL(fileURLWithPath: outputPath))
    } else {
        FileHandle.standardOutput.write(data)
    }
} catch {
    FileHandle.standardError.write(Data("tezca-arch-extract: \(error)\n".utf8))
    exit(2)
}
exit(failures == 0 ? 0 : 1)
