using System.Collections.Immutable;

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.Diagnostics;

using Shouldly;

using Xunit;

namespace Mauragas.CodeQuality.Analyzers.Tests;

public sealed class NullForgivingRationaleAnalyzerTests
{
    [Fact]
    public void Given_NullForgivingRationaleAnalyzerDescriptor_When_CheckingSupportedDiagnostics_Then_NullForgivingRuleIsExposed()
    {
        // Arrange
        NullForgivingRationaleAnalyzer analyzer = new();

        // Act
        ImmutableArray<DiagnosticDescriptor> descriptors = analyzer.SupportedDiagnostics;

        // Assert
        DiagnosticDescriptor descriptor = descriptors.ShouldHaveSingleItem();
        descriptor.Id.ShouldBe(NullForgivingRationaleAnalyzer.DiagnosticIdentifier);
        descriptor.Title.ToString().ShouldContain("nullable suppression");
    }

    [Fact]
    public async Task Given_NullForgivingExpressionWithoutRationale_When_AnalyzingSource_Then_DiagnosticIsReported()
    {
        // Arrange
        const string sourceText = """
            public sealed class Sample
            {
                public string GetName(string? name)
                {
                    return name!;
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(sourceText);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(NullForgivingRationaleAnalyzer.DiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("comment");
    }

    [Fact]
    public async Task Given_NullForgivingExpressionWithPreviousLineRationale_When_AnalyzingSource_Then_NoDiagnosticIsReported()
    {
        // Arrange
        const string sourceText = """
            public sealed class Sample
            {
                public string GetName(string? name)
                {
                    // Safe because the external validator guarantees a value before this mapper runs.
                    return name!;
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(sourceText);

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_NullForgivingExpressionWithSameLineRationale_When_AnalyzingSource_Then_NoDiagnosticIsReported()
    {
        // Arrange
        const string sourceText = """
            public sealed class Sample
            {
                public string GetName(string? name)
                {
                    return name!; // Safe because the framework callback supplies a value.
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(sourceText);

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Theory]
    [InlineData("Inject")]
    [InlineData("Parameter")]
    [InlineData("CascadingParameter")]
    [InlineData("SupplyParameterFromQuery")]
    public async Task Given_BlazorBoundaryPropertyInitializedWithDefaultSuppression_When_AnalyzingSource_Then_NoDiagnosticIsReported(
        string attributeName)
    {
        // Arrange
        string sourceText = $$"""
            using System;
            using Microsoft.AspNetCore.Components;

            public sealed class Sample
            {
                [{{attributeName}}]
                public string Value { get; set; } = default!;
            }

            namespace Microsoft.AspNetCore.Components
            {
                public sealed class InjectAttribute : Attribute;

                public sealed class ParameterAttribute : Attribute;

                public sealed class CascadingParameterAttribute : Attribute;

                public sealed class SupplyParameterFromQueryAttribute : Attribute;
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(sourceText);

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_UnattributedInitializerSuppressionWithoutRationale_When_AnalyzingSource_Then_DiagnosticIsReported()
    {
        // Arrange
        const string sourceText = """
            public sealed class Sample
            {
                public string Value { get; set; } = default!;
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(sourceText);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(NullForgivingRationaleAnalyzer.DiagnosticIdentifier);
    }

    [Fact]
    public async Task Given_RationaleTermInsideStringLiteral_When_AnalyzingSource_Then_DiagnosticIsReported()
    {
        // Arrange
        const string sourceText = """
            public sealed class Sample
            {
                public string GetName(string? name)
                {
                    string note = "https://example.invalid // safe";
                    return name! + note;
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(sourceText);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(NullForgivingRationaleAnalyzer.DiagnosticIdentifier);
    }

    [Fact]
    public async Task Given_UnsafeCommentBeforeSuppression_When_AnalyzingSource_Then_DiagnosticIsReported()
    {
        const string sourceText = """
            public sealed class Sample
            {
                public string GetName(string? name)
                {
                    // unsafe hack, do not remove
                    return name!;
                }
            }
            """;

        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(sourceText);

        diagnostics.ShouldHaveSingleItem().Id.ShouldBe(NullForgivingRationaleAnalyzer.DiagnosticIdentifier);
    }

    [Fact]
    public async Task Given_DocumentationCommentRationaleOnField_When_AnalyzingSource_Then_NoDiagnosticIsReported()
    {
        const string sourceText = """
            public sealed class Sample
            {
                /// <summary>Safe because the constructor assigns a value before use.</summary>
                private string _name = null!;
            }
            """;

        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(sourceText);

        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_FieldSuppressionWithoutRationale_When_AnalyzingSource_Then_DiagnosticIsReported()
    {
        const string sourceText = """
            public sealed class Sample
            {
                private string _name = null!;
            }
            """;

        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(sourceText);

        diagnostics.ShouldHaveSingleItem().Id.ShouldBe(NullForgivingRationaleAnalyzer.DiagnosticIdentifier);
    }

    [Fact]
    public async Task Given_FakeBoundaryAttribute_When_AnalyzingSource_Then_DiagnosticIsReported()
    {
        const string sourceText = """
            using System;

            public sealed class Sample
            {
                [Foo.Inject]
                public string Value { get; set; } = default!;
            }

            namespace Foo
            {
                public sealed class InjectAttribute : Attribute;
            }
            """;

        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(sourceText);

        diagnostics.ShouldHaveSingleItem().Id.ShouldBe(NullForgivingRationaleAnalyzer.DiagnosticIdentifier);
    }

    private static async Task<ImmutableArray<Diagnostic>> AnalyzeAsync(string sourceText, string filePath = "src/Sample.cs")
    {
        SyntaxTree syntaxTree = CSharpSyntaxTree.ParseText(sourceText, path: filePath);
        CSharpCompilation compilation = CSharpCompilation.Create(
            "MauragasAnalyzerTests",
            [syntaxTree],
            [
                MetadataReference.CreateFromFile(typeof(object).Assembly.Location),
                MetadataReference.CreateFromFile(typeof(Attribute).Assembly.Location),
            ],
            new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary));

        ImmutableArray<DiagnosticAnalyzer> analyzers = [new NullForgivingRationaleAnalyzer()];
        CompilationWithAnalyzers compilationWithAnalyzers = compilation.WithAnalyzers(analyzers);

        return await compilationWithAnalyzers.GetAnalyzerDiagnosticsAsync();
    }

    private static void AssertNoDiagnostics(ImmutableArray<Diagnostic> diagnostics)
    {
        diagnostics.ShouldBeEmpty(string.Join(Environment.NewLine, diagnostics.Select(diagnostic => diagnostic.ToString())));
    }
}
