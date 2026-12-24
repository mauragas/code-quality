using System;
using System.Collections.Immutable;
using System.Linq;
using System.Text.RegularExpressions;
using System.Threading;

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Diagnostics;

namespace Mauragas.CodeQuality.Analyzers;

/// <summary>
/// Reports nullable suppression expressions that do not carry a nearby safety rationale.
/// </summary>
[DiagnosticAnalyzer(LanguageNames.CSharp)]
public sealed class NullForgivingRationaleAnalyzer : DiagnosticAnalyzer
{
    /// <summary>
    /// The diagnostic identifier for nullable suppression expressions without a nearby rationale.
    /// </summary>
    public const string DiagnosticIdentifier = "MCQ004";

    private const string Category = "Reliability";

    private static readonly DiagnosticDescriptor NullForgivingRule = new(
        DiagnosticIdentifier,
        "Nullable suppression requires a safety rationale",
        "Add a nearby comment explaining why this nullable suppression is safe",
        Category,
        DiagnosticSeverity.Warning,
        isEnabledByDefault: true,
        description: "Nullable suppression is permitted only when a nearby comment (including a documentation comment) explains the safety rationale using whole-word rationale terms such as 'safe', 'because', 'guaranteed', or 'initialized', except for documented framework-initialized boundary members (for example Blazor [Inject]/[Parameter]/[CascadingParameter]/[SupplyParameterFromQuery] members in the Microsoft.AspNetCore.Components namespace). The rationale comment must be within two lines before the expression or on the same line.",
        helpLinkUri: "https://github.com/mauragas/code-quality/blob/main/src/Mauragas.CodeQuality.Analyzers/README.md#mcq004-nullable-suppression-rationale");

    // Whole-word terms only: a comment containing `unsafe` must not satisfy the
    // rule via the substring `safe`, and weak terms (`created`, `provided`,
    // `required`) were removed because they pass without explaining anything.
    private static readonly Regex RationaleTermPattern = new(
        @"\b(assigned|because|before use|boundary|framework|guarantee|guaranteed|initialized|injected|lifecycle|safe)\b",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant,
        TimeSpan.FromMilliseconds(100));

    private static readonly ImmutableArray<DiagnosticDescriptor> SupportedRules = [NullForgivingRule];

    /// <inheritdoc />
    public override ImmutableArray<DiagnosticDescriptor> SupportedDiagnostics => SupportedRules;

    /// <inheritdoc />
    public override void Initialize(AnalysisContext context)
    {
        context.ConfigureGeneratedCodeAnalysis(GeneratedCodeAnalysisFlags.None);
        context.EnableConcurrentExecution();
        context.RegisterSyntaxNodeAction(AnalyzeNullForgivingExpression, SyntaxKind.SuppressNullableWarningExpression);
    }

    private static void AnalyzeNullForgivingExpression(SyntaxNodeAnalysisContext context)
    {
        PostfixUnaryExpressionSyntax expression = (PostfixUnaryExpressionSyntax)context.Node;
        if (IsFrameworkInitializedBoundary(expression, context.SemanticModel)
            || HasNearbyRationaleComment(expression, context.CancellationToken))
        {
            return;
        }

        Diagnostic diagnostic = Diagnostic.Create(NullForgivingRule, expression.GetLocation());
        context.ReportDiagnostic(diagnostic);
    }

    private static bool IsFrameworkInitializedBoundary(PostfixUnaryExpressionSyntax expression, SemanticModel semanticModel)
    {
        return IsNullOrDefaultSuppression(expression)
            && expression.Parent is EqualsValueClauseSyntax initializer
            && initializer.Parent switch
            {
                PropertyDeclarationSyntax propertyDeclaration => HasFrameworkBoundaryAttribute(propertyDeclaration.AttributeLists, semanticModel),
                VariableDeclaratorSyntax variableDeclarator when variableDeclarator.Parent?.Parent is FieldDeclarationSyntax fieldDeclaration => HasFrameworkBoundaryAttribute(fieldDeclaration.AttributeLists, semanticModel),
                _ => false,
            };
    }

    private static bool IsNullOrDefaultSuppression(PostfixUnaryExpressionSyntax expression)
    {
        return expression.Operand.IsKind(SyntaxKind.NullLiteralExpression)
            || expression.Operand.IsKind(SyntaxKind.DefaultExpression)
            || expression.Operand.IsKind(SyntaxKind.DefaultLiteralExpression);
    }

    private static bool HasFrameworkBoundaryAttribute(SyntaxList<AttributeListSyntax> attributeLists, SemanticModel semanticModel)
    {
        return attributeLists
            .SelectMany(static attributeList => attributeList.Attributes)
            .Any(attribute => IsFrameworkBoundaryAttribute(attribute, semanticModel));
    }

    private static bool IsFrameworkBoundaryAttribute(AttributeSyntax attribute, SemanticModel semanticModel)
    {
        string attributeName = GetSimpleAttributeName(attribute.Name.ToString());
        bool isBoundaryName = string.Equals(attributeName, "Inject", StringComparison.Ordinal)
            || string.Equals(attributeName, "Parameter", StringComparison.Ordinal)
            || string.Equals(attributeName, "CascadingParameter", StringComparison.Ordinal)
            || string.Equals(attributeName, "SupplyParameterFromQuery", StringComparison.Ordinal);
        if (!isBoundaryName)
        {
            return false;
        }

        // Verify semantically when the attribute resolves: a user-defined
        // lookalike ([Foo.Inject]) must not exempt the suppression. When the
        // symbol does not resolve (e.g. the Blazor reference is missing in a
        // design-time host), fall back to requiring the fully qualified
        // Microsoft.AspNetCore.Components spelling.
        ISymbol? symbol = semanticModel.GetSymbolInfo(attribute).Symbol;
        INamedTypeSymbol? attributeType = symbol switch
        {
            INamedTypeSymbol namedType => namedType,
            IMethodSymbol methodSymbol => methodSymbol.ContainingType,
            _ => null,
        };
        if (attributeType is not null)
        {
            string? containingNamespace = attributeType.ContainingNamespace?.ToDisplayString();
            return string.Equals(containingNamespace, "Microsoft.AspNetCore.Components", StringComparison.Ordinal);
        }

        return attribute.Name.ToString().Contains("Microsoft.AspNetCore.Components", StringComparison.Ordinal);
    }

    private static string GetSimpleAttributeName(string attributeName)
    {
        int separatorIndex = attributeName.LastIndexOf('.');
        if (separatorIndex >= 0)
        {
            attributeName = attributeName.Substring(separatorIndex + 1);
        }

        const string attributeSuffix = "Attribute";
        return attributeName.EndsWith(attributeSuffix, StringComparison.Ordinal)
            ? attributeName.Substring(0, attributeName.Length - attributeSuffix.Length)
            : attributeName;
    }

    private static bool HasNearbyRationaleComment(PostfixUnaryExpressionSyntax expression, CancellationToken cancellationToken)
    {
        // Trivia-aware and span-scoped: only real comment trivia in the text span
        // covering the two lines before the expression through its end line is
        // inspected, so "// safe" inside a string literal never satisfies the
        // rationale and scanning stays proportional to the nearby lines rather
        // than the whole file per `!` expression. Documentation comments count
        // as rationale when they use a rationale term. The cancellation token
        // is honoured throughout.
        cancellationToken.ThrowIfCancellationRequested();
#pragma warning disable MA0045 // Sync syntax-tree access is required in a SyntaxNodeAction (no async context); the tree text is already loaded.
        Microsoft.CodeAnalysis.Text.SourceText sourceText = expression.SyntaxTree.GetText(cancellationToken);
#pragma warning restore MA0045
        FileLinePositionSpan lineSpan = expression.GetLocation().GetLineSpan();
        int startLineIndex = Math.Max(0, lineSpan.StartLinePosition.Line - 2);
        int endLineIndex = lineSpan.EndLinePosition.Line;

        if (endLineIndex >= sourceText.Lines.Count)
        {
            endLineIndex = sourceText.Lines.Count - 1;
        }

        Microsoft.CodeAnalysis.Text.TextSpan searchSpan = Microsoft.CodeAnalysis.Text.TextSpan.FromBounds(
            sourceText.Lines[startLineIndex].Start,
            sourceText.Lines[endLineIndex].End);

#pragma warning disable MA0045 // Sync syntax-tree access is required in a SyntaxNodeAction (no async context).
        SyntaxNode root = expression.SyntaxTree.GetRoot(cancellationToken);
#pragma warning restore MA0045
        foreach (SyntaxTrivia trivia in root.DescendantTrivia(searchSpan, descendIntoTrivia: true))
        {
            cancellationToken.ThrowIfCancellationRequested();
            if (trivia.Kind() is not SyntaxKind.SingleLineCommentTrivia
                and not SyntaxKind.MultiLineCommentTrivia
                and not SyntaxKind.SingleLineDocumentationCommentTrivia
                and not SyntaxKind.MultiLineDocumentationCommentTrivia)
            {
                continue;
            }

            if (ContainsRationaleTerm(trivia.ToString()))
            {
                return true;
            }
        }

        return false;
    }

    private static bool ContainsRationaleTerm(string commentText)
    {
        // Whole-word match (\b...\b) so `unsafe` does not trigger via `safe`.
        return RationaleTermPattern.IsMatch(commentText);
    }
}
