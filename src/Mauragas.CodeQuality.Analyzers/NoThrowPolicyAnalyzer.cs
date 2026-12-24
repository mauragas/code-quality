using System.Collections.Immutable;

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Diagnostics;

namespace Mauragas.CodeQuality.Analyzers;

/// <summary>
/// Reports default no-throw policy violations for product C# source.
/// </summary>
[DiagnosticAnalyzer(LanguageNames.CSharp)]
public sealed class NoThrowPolicyAnalyzer : DiagnosticAnalyzer
{
    /// <summary>
    /// The diagnostic identifier for explicit throw statements and throw expressions outside reviewed boundaries.
    /// </summary>
    public const string ThrowDiagnosticIdentifier = "MCQ002";

    /// <summary>
    /// The diagnostic identifier for ArgumentNullException.ThrowIfNull calls outside reviewed boundaries.
    /// </summary>
    public const string ThrowIfNullDiagnosticIdentifier = "MCQ003";

    private const string Category = "Reliability";

    private static readonly DiagnosticDescriptor ThrowRule = new(
        ThrowDiagnosticIdentifier,
        "Avoid explicit throw outside reviewed boundaries",
        "Avoid explicit throw statements and throw expressions outside the central no-throw policy allowlist",
        Category,
        DiagnosticSeverity.Warning,
        isEnabledByDefault: true,
        description: "Explicit throw statements and throw expressions are only allowed at reviewed framework, parser, startup, adapter, and invariant boundaries listed in the consumer no-throw allowlist (*.codequality.txt AdditionalFiles). The policy is opt-in (active only when a *.codequality.txt file is present) and analyzes only files under a src/ directory (excluding src/tools/). Expected flow should use return values, typed results, or assertions instead.",
        helpLinkUri: "https://github.com/mauragas/code-quality/blob/main/src/Mauragas.CodeQuality.Analyzers/README.md#mcq002mcq003-no-throw-policy");

    private static readonly DiagnosticDescriptor ThrowIfNullRule = new(
        ThrowIfNullDiagnosticIdentifier,
        "Avoid ThrowIf* helpers outside reviewed boundaries",
        "Avoid ArgumentException.ThrowIf* helpers (including ArgumentNullException.ThrowIfNull) outside the central no-throw policy allowlist",
        Category,
        DiagnosticSeverity.Warning,
        isEnabledByDefault: true,
        description: "ArgumentException.ThrowIf* helpers (ArgumentNullException.ThrowIfNull and relatives such as ThrowIfNullOrWhiteSpace, plus ObjectDisposedException.ThrowIf) conflict with the default no-throw policy outside reviewed framework, startup, adapter, and invariant boundaries listed in the consumer no-throw allowlist (*.codequality.txt AdditionalFiles). The policy is opt-in and analyzes only files under a src/ directory (excluding src/tools/).",
        helpLinkUri: "https://github.com/mauragas/code-quality/blob/main/src/Mauragas.CodeQuality.Analyzers/README.md#mcq002mcq003-no-throw-policy");

    private static readonly ImmutableArray<DiagnosticDescriptor> SupportedRules = [ThrowRule, ThrowIfNullRule];

    /// <inheritdoc />
    public override ImmutableArray<DiagnosticDescriptor> SupportedDiagnostics => SupportedRules;

    /// <inheritdoc />
    public override void Initialize(AnalysisContext context)
    {
        context.ConfigureGeneratedCodeAnalysis(GeneratedCodeAnalysisFlags.None);
        context.EnableConcurrentExecution();
        context.RegisterCompilationStartAction(compilationStartContext =>
        {
            NoThrowPolicyAllowlist allowlist = NoThrowPolicyAllowlist.Parse(
                compilationStartContext.Options,
                compilationStartContext.CancellationToken);
            compilationStartContext.RegisterSyntaxNodeAction(
                syntaxContext => AnalyzeThrowSyntax(syntaxContext, allowlist),
                SyntaxKind.ThrowStatement,
                SyntaxKind.ThrowExpression);
            compilationStartContext.RegisterSyntaxNodeAction(
                syntaxContext => AnalyzeInvocation(syntaxContext, allowlist),
                SyntaxKind.InvocationExpression);
        });
    }

    private static void AnalyzeThrowSyntax(SyntaxNodeAnalysisContext context, NoThrowPolicyAllowlist allowlist)
    {
        if (allowlist.IsSuppressed(context.Node.SyntaxTree.FilePath, NoThrowPolicyDiagnosticKind.Throw))
        {
            return;
        }

        Diagnostic diagnostic = Diagnostic.Create(ThrowRule, context.Node.GetLocation());
        context.ReportDiagnostic(diagnostic);
    }

    private static void AnalyzeInvocation(SyntaxNodeAnalysisContext context, NoThrowPolicyAllowlist allowlist)
    {
        InvocationExpressionSyntax invocationExpression = (InvocationExpressionSyntax)context.Node;

        // Cheap syntactic pre-filter before any semantic lookup or path
        // normalization: only invocations whose simple name starts with
        // `ThrowIf` can be MCQ003 helpers.
        if (!HasThrowIfName(invocationExpression))
        {
            return;
        }

        if (allowlist.IsSuppressed(context.Node.SyntaxTree.FilePath, NoThrowPolicyDiagnosticKind.ThrowIfNull))
        {
            return;
        }

        if (!IsArgumentNullExceptionThrowIfNullInvocation(context, invocationExpression))
        {
            return;
        }

        Diagnostic diagnostic = Diagnostic.Create(ThrowIfNullRule, invocationExpression.GetLocation());
        context.ReportDiagnostic(diagnostic);
    }

    private static bool HasThrowIfName(InvocationExpressionSyntax invocationExpression)
    {
        string? simpleName = invocationExpression.Expression switch
        {
            MemberAccessExpressionSyntax memberAccess => memberAccess.Name.Identifier.ValueText,
            IdentifierNameSyntax identifierName => identifierName.Identifier.ValueText,
            _ => null,
        };
        return simpleName is not null && simpleName.StartsWith("ThrowIf", System.StringComparison.Ordinal);
    }

    private static bool IsArgumentNullExceptionThrowIfNullInvocation(SyntaxNodeAnalysisContext context, InvocationExpressionSyntax invocationExpression)
    {
        // Resolve semantically so global::System.ArgumentNullException, using aliases, and
        // using-static imports are all recognised — syntactic receiver text missed those forms.
        // The whole ArgumentException.ThrowIf* family is covered (ThrowIfNull,
        // ThrowIfNullOrWhiteSpace, ThrowIfNullOrEmpty, ...) under the same MCQ003 rule.
        ISymbol? symbol = context.SemanticModel.GetSymbolInfo(invocationExpression, context.CancellationToken).Symbol;
        return symbol is IMethodSymbol methodSymbol
            && methodSymbol.IsStatic
            && methodSymbol.Name.StartsWith("ThrowIf", System.StringComparison.Ordinal)
            && methodSymbol.ContainingType is { } containingType
            && (IsArgumentExceptionType(containingType, "System.ArgumentNullException")
                || IsArgumentExceptionType(containingType, "System.ArgumentException")
                || IsArgumentExceptionType(containingType, "System.ArgumentOutOfRangeException")
                || (string.Equals(methodSymbol.Name, "ThrowIf", System.StringComparison.Ordinal)
                    && IsArgumentExceptionType(containingType, "System.ObjectDisposedException")));
    }

    private static bool IsArgumentExceptionType(INamedTypeSymbol type, string fullyQualifiedName)
        => string.Equals(type.ToDisplayString(SymbolDisplayFormat.FullyQualifiedFormat), fullyQualifiedName, System.StringComparison.Ordinal)
            || string.Equals(type.ToDisplayString(), fullyQualifiedName, System.StringComparison.Ordinal);
}
