using System.Collections.Immutable;

using Mauragas.CodeQuality.Analyzers.CodeFixes;

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CodeActions;
using Microsoft.CodeAnalysis.CodeFixes;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.Diagnostics;
using Microsoft.CodeAnalysis.Text;

using Shouldly;

using Xunit;

namespace Mauragas.CodeQuality.Analyzers.Tests;

public sealed class MemberLayoutCodeFixTests
{
    [Fact]
    public async Task Given_PublicPropertyBeforePublicConstructor_When_ApplyingCodeFix_Then_MembersAreReordered()
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
                public string Name { get; } = string.Empty;

                public Sample()
                {
                }
            }
            """;
        const string expectedFixedSource = """
            public sealed class Sample
            {
                public Sample()
                {
                }

                public string Name { get; } = string.Empty;
            }
            """;

        // Act
        CodeFixApplicationResult codeFixApplicationResult = await ApplyCodeFixAsync(source);

        // Assert
        codeFixApplicationResult.FixedSource.ShouldBe(expectedFixedSource);
    }

    [Fact]
    public async Task Given_PublicEventBeforePublicConstructor_When_ApplyingCodeFix_Then_MembersAreReordered()
    {
        // Arrange
        const string source = """
            using System;

            public sealed class Sample
            {
                public event EventHandler? Saved
                {
                    add
                    {
                    }

                    remove
                    {
                    }
                }

                public Sample()
                {
                }
            }
            """;
        const string expectedFixedSource = """
            using System;

            public sealed class Sample
            {
                public Sample()
                {
                }

                public event EventHandler? Saved
                {
                    add
                    {
                    }

                    remove
                    {
                    }
                }
            }
            """;

        // Act
        CodeFixApplicationResult codeFixApplicationResult = await ApplyCodeFixAsync(source);

        // Assert
        codeFixApplicationResult.FixedSource.ShouldBe(expectedFixedSource);
    }

    [Fact]
    public async Task Given_FieldInitializerBarrier_When_ApplyingCodeFix_Then_NoFixIsOffered()
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
                public string Name { get; } = string.Empty;

                public static readonly string SharedName = CreateName();

                private static string CreateName()
                {
                    return string.Empty;
                }
            }
            """;

        // Act
        CodeFixApplicationResult codeFixApplicationResult = await ApplyCodeFixAsync(source);

        // Assert
        codeFixApplicationResult.FixedSource.ShouldBe(source);
        codeFixApplicationResult.HasFix.ShouldBeFalse();
    }

    [Fact]
    public async Task Given_DocumentedPropertyBeforeConstructor_When_ApplyingCodeFix_Then_DocumentationIsPreserved()
    {
        const string source = """
            public sealed class Sample
            {
                /// <summary>Gets the display name.</summary>
                public string Name { get; } = string.Empty;

                public Sample()
                {
                }
            }
            """;

        CodeFixApplicationResult codeFixApplicationResult = await ApplyCodeFixAsync(source);

        codeFixApplicationResult.HasFix.ShouldBeTrue();
        codeFixApplicationResult.FixedSource.ShouldContain("/// <summary>Gets the display name.</summary>");
        codeFixApplicationResult.FixedSource.IndexOf("public Sample()", StringComparison.Ordinal)
            .ShouldBeLessThan(codeFixApplicationResult.FixedSource.IndexOf("public string Name", StringComparison.Ordinal));
    }

    [Fact]
    public async Task Given_FieldAfterMovableRun_When_ApplyingCodeFix_Then_MovableRunIsReorderedAroundBarrier()
    {
        const string source = """
            public sealed class Sample
            {
                public string Name { get; } = string.Empty;

                public Sample()
                {
                }

                private int _counter;
            }
            """;

        CodeFixApplicationResult codeFixApplicationResult = await ApplyCodeFixAsync(source);

        codeFixApplicationResult.HasFix.ShouldBeTrue();
        codeFixApplicationResult.FixedSource.IndexOf("public Sample()", StringComparison.Ordinal)
            .ShouldBeLessThan(codeFixApplicationResult.FixedSource.IndexOf("public string Name", StringComparison.Ordinal));
        codeFixApplicationResult.FixedSource.ShouldContain("private int _counter;");
    }

    private static async Task<CodeFixApplicationResult> ApplyCodeFixAsync(string source, string filePath = "Sample.cs")
    {
        ProjectId projectIdentifier = ProjectId.CreateNewId();
        DocumentId documentIdentifier = DocumentId.CreateNewId(projectIdentifier);
        using AdhocWorkspace workspace = new();

        Solution solution = workspace.CurrentSolution
            .AddProject(projectIdentifier, "MauragasAnalyzerTests", "MauragasAnalyzerTests", LanguageNames.CSharp)
            .WithProjectCompilationOptions(projectIdentifier, new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary))
            .WithProjectParseOptions(projectIdentifier, new CSharpParseOptions(LanguageVersion.Preview))
            .AddMetadataReference(projectIdentifier, MetadataReference.CreateFromFile(typeof(object).Assembly.Location))
            .AddDocument(documentIdentifier, filePath, SourceText.From(source));

        Document document = solution.GetDocument(documentIdentifier).ShouldNotBeNull();
        Compilation compilation = (await document.Project.GetCompilationAsync()).ShouldNotBeNull();
        ImmutableArray<DiagnosticAnalyzer> analyzers = [new MemberLayoutAnalyzer()];
        CompilationWithAnalyzers compilationWithAnalyzers = compilation.WithAnalyzers(analyzers);
        ImmutableArray<Diagnostic> diagnostics = await compilationWithAnalyzers.GetAnalyzerDiagnosticsAsync();

        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        MemberLayoutCodeFixProvider codeFixProvider = new();
        List<CodeAction> codeActions = [];

        CodeFixContext codeFixContext = new(
            document,
            diagnostic,
            (codeAction, _) => codeActions.Add(codeAction),
            CancellationToken.None);

        await codeFixProvider.RegisterCodeFixesAsync(codeFixContext);

        if (codeActions.Count == 0)
        {
            return new CodeFixApplicationResult(source, false);
        }

        CodeAction codeAction = codeActions.ShouldHaveSingleItem();
        ImmutableArray<CodeActionOperation> operations = await codeAction.GetOperationsAsync(CancellationToken.None);
        ApplyChangesOperation applyChangesOperation = operations.OfType<ApplyChangesOperation>().ShouldHaveSingleItem();
        Document fixedDocument = applyChangesOperation.ChangedSolution.GetDocument(documentIdentifier).ShouldNotBeNull();
        SourceText fixedText = await fixedDocument.GetTextAsync();

        return new CodeFixApplicationResult(fixedText.ToString(), true);
    }

    private readonly record struct CodeFixApplicationResult(string FixedSource, bool HasFix);
}
