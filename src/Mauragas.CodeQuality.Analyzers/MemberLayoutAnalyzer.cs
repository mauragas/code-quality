using System.Collections.Immutable;

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Diagnostics;

namespace Mauragas.CodeQuality.Analyzers;

/// <summary>
/// Reports member-layout violations for C# type declarations.
/// </summary>
[DiagnosticAnalyzer(LanguageNames.CSharp)]
public sealed class MemberLayoutAnalyzer : DiagnosticAnalyzer
{
    /// <summary>
    /// The diagnostic identifier for member-layout violations.
    /// </summary>
    public const string DiagnosticIdentifier = "MCQ001";

    private const string Category = "Layout";

    private static readonly DiagnosticDescriptor MemberLayoutRule = new(
        DiagnosticIdentifier,
        "Members should follow the standard layout",
        "Member '{0}' should appear before '{1}' according to the standard member layout",
        Category,
        DiagnosticSeverity.Warning,
        isEnabledByDefault: true,
        description: "Types should keep constants and non-helper static members first, then instance fields, constructors and finalizers, events and delegates, properties and indexers, methods, and nested types last. Visibility-specific groups keep public members before internal, protected, and private members. The code fix reorders movable runs between members that cannot move safely (fields, nested types, expression-bodied members, and commented members act as barriers and stay in place), so a fix may leave a barrier violation for a follow-up manual move.",
        helpLinkUri: "https://github.com/mauragas/code-quality/blob/main/src/Mauragas.CodeQuality.Analyzers/README.md#mcq001-member-layout");

    private static readonly ImmutableArray<DiagnosticDescriptor> SupportedRules = [MemberLayoutRule];

    /// <inheritdoc />
    public override ImmutableArray<DiagnosticDescriptor> SupportedDiagnostics => SupportedRules;

    /// <inheritdoc />
    public override void Initialize(AnalysisContext context)
    {
        context.ConfigureGeneratedCodeAnalysis(GeneratedCodeAnalysisFlags.None);
        context.EnableConcurrentExecution();

        // InterfaceDeclaration is intentionally not registered: interfaces have no fields,
        // constructors, or method bodies, so the implementation-oriented layout buckets do
        // not apply to them.
        context.RegisterSyntaxNodeAction(
            AnalyzeTypeDeclaration,
            SyntaxKind.ClassDeclaration,
            SyntaxKind.RecordDeclaration,
            SyntaxKind.RecordStructDeclaration,
            SyntaxKind.StructDeclaration);
    }

    private static void AnalyzeTypeDeclaration(SyntaxNodeAnalysisContext context)
    {
        TypeDeclarationSyntax typeDeclaration = (TypeDeclarationSyntax)context.Node;
        if (!MemberLayoutAnalysis.TryFindFirstViolation(typeDeclaration, out MemberLayoutViolation violation, context.CancellationToken))
        {
            return;
        }

        Diagnostic diagnostic = Diagnostic.Create(
            MemberLayoutRule,
            violation.CurrentEntry.Declaration.GetLocation(),
            violation.CurrentEntry.DisplayName,
            violation.BlockingEntry.DisplayName);

        context.ReportDiagnostic(diagnostic);
    }
}
