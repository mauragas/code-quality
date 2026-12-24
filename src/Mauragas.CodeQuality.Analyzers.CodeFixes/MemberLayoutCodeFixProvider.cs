using System.Collections.Immutable;
using System.Composition;
using System.Threading;
using System.Threading.Tasks;

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CodeActions;
using Microsoft.CodeAnalysis.CodeFixes;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Mauragas.CodeQuality.Analyzers.CodeFixes;

/// <summary>
/// Reorders members for safe MCQ001 fixes when the analyzed type supports an automatic layout update.
/// </summary>
[ExportCodeFixProvider(LanguageNames.CSharp, Name = nameof(MemberLayoutCodeFixProvider)), Shared]
public sealed class MemberLayoutCodeFixProvider : CodeFixProvider
{
    private const string ReorderMembersTitle = "Reorder members to match the standard layout";

    /// <inheritdoc />
    public override ImmutableArray<string> FixableDiagnosticIds => [MemberLayoutAnalyzer.DiagnosticIdentifier];

    /// <inheritdoc />
    public override FixAllProvider GetFixAllProvider() => WellKnownFixAllProviders.BatchFixer;

    /// <inheritdoc />
    public override async Task RegisterCodeFixesAsync(CodeFixContext context)
    {
        if (await context.Document.GetSyntaxRootAsync(context.CancellationToken).ConfigureAwait(false) is not SyntaxNode root)
        {
            return;
        }

        if (context.Diagnostics.IsEmpty)
        {
            return;
        }

        Diagnostic diagnostic = context.Diagnostics[0];
        if (!TryFindContainingTypeDeclaration(root, diagnostic.Location.SourceSpan, out TypeDeclarationSyntax typeDeclaration)
            || !MemberLayoutAnalysis.CanOfferCodeFix(typeDeclaration))
        {
            return;
        }

        ImmutableArray<MemberDeclarationSyntax> reorderedMembers = MemberLayoutAnalysis.GetReorderedMembers(typeDeclaration);
        if (HasSameMemberOrder(typeDeclaration, reorderedMembers))
        {
            return;
        }

        // Capture the diagnosed member's identity so ApplyCodeFixAsync can refuse
        // to reorder a different member if the document changed in the meantime.
        string diagnosedMemberText = GetMemberTextAtSpan(root, diagnostic.Location.SourceSpan);

        context.RegisterCodeFix(
            CodeAction.Create(
                ReorderMembersTitle,
                async cancellationToken => await ApplyCodeFixAsync(context.Document, diagnostic.Location.SourceSpan, diagnosedMemberText, cancellationToken).ConfigureAwait(false),
                equivalenceKey: nameof(MemberLayoutCodeFixProvider)),
            diagnostic);
    }

    private static bool TryFindContainingTypeDeclaration(
        SyntaxNode root,
        Microsoft.CodeAnalysis.Text.TextSpan textSpan,
        out TypeDeclarationSyntax typeDeclaration)
    {
        SyntaxNode currentNode = root.FindNode(textSpan, getInnermostNodeForTie: true);
        while (true)
        {
            if (currentNode is TypeDeclarationSyntax candidateTypeDeclaration)
            {
                typeDeclaration = candidateTypeDeclaration;
                return true;
            }

            if (currentNode.Parent is not SyntaxNode parentNode)
            {
                typeDeclaration = null!;
                return false;
            }

            currentNode = parentNode;
        }
    }

    private static bool HasSameMemberOrder(TypeDeclarationSyntax typeDeclaration, ImmutableArray<MemberDeclarationSyntax> reorderedMembers)
    {
        if (typeDeclaration.Members.Count != reorderedMembers.Length)
        {
            return false;
        }

        // Trivia is normalized by the fix, so compare member identity ignoring trivia.
        for (int index = 0; index < typeDeclaration.Members.Count; index++)
        {
            if (!string.Equals(
                    typeDeclaration.Members[index].WithoutTrivia().ToString(),
                    reorderedMembers[index].WithoutTrivia().ToString(),
                    System.StringComparison.Ordinal))
            {
                return false;
            }
        }

        return true;
    }

    private static string GetMemberTextAtSpan(SyntaxNode root, Microsoft.CodeAnalysis.Text.TextSpan textSpan)
    {
        SyntaxNode? node = root.FindNode(textSpan, getInnermostNodeForTie: true);
        while (node is not null and not MemberDeclarationSyntax)
        {
            node = node.Parent;
        }

        return node?.WithoutTrivia().ToString() ?? string.Empty;
    }

    private static async Task<Document> ApplyCodeFixAsync(
        Document document,
        Microsoft.CodeAnalysis.Text.TextSpan diagnosticSpan,
        string diagnosedMemberText,
        CancellationToken cancellationToken)
    {
        if (await document.GetSyntaxRootAsync(cancellationToken).ConfigureAwait(false) is not SyntaxNode root)
        {
            return document;
        }

        // Re-find the type (and recompute the reordering) in the fresh tree: nodes captured
        // at registration time belong to an older tree and ReplaceNode would fail or graft
        // foreign-tree members if the document changed in the meantime. Refuse to apply
        // when the span no longer points at the diagnosed member.
        if (!string.Equals(GetMemberTextAtSpan(root, diagnosticSpan), diagnosedMemberText, System.StringComparison.Ordinal)
            || !TryFindContainingTypeDeclaration(root, diagnosticSpan, out TypeDeclarationSyntax typeDeclaration)
            || !MemberLayoutAnalysis.CanOfferCodeFix(typeDeclaration))
        {
            return document;
        }

        ImmutableArray<MemberDeclarationSyntax> reorderedMembers = MemberLayoutAnalysis.GetReorderedMembers(typeDeclaration);
        TypeDeclarationSyntax updatedTypeDeclaration = typeDeclaration.WithMembers(SyntaxFactory.List(reorderedMembers));
        SyntaxNode updatedRoot = root.ReplaceNode(typeDeclaration, updatedTypeDeclaration);

        return document.WithSyntaxRoot(updatedRoot);
    }
}
