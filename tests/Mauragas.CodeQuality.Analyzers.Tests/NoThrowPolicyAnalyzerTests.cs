using System.Collections.Immutable;

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.Diagnostics;
using Microsoft.CodeAnalysis.Text;

using Shouldly;

using Xunit;

namespace Mauragas.CodeQuality.Analyzers.Tests;

public sealed class NoThrowPolicyAnalyzerTests
{
    [Fact]
    public void Given_NoThrowPolicyAnalyzerDescriptors_When_CheckingSupportedDiagnostics_Then_BothPolicyRulesAreExposed()
    {
        // Arrange
        NoThrowPolicyAnalyzer analyzer = new();

        // Act
        ImmutableArray<DiagnosticDescriptor> descriptors = analyzer.SupportedDiagnostics;

        // Assert
        descriptors.Select(descriptor => descriptor.Id).ShouldBe(
            [
                NoThrowPolicyAnalyzer.ThrowDiagnosticIdentifier,
                NoThrowPolicyAnalyzer.ThrowIfNullDiagnosticIdentifier,
            ],
            ignoreOrder: true);
    }

    [Fact]
    public async Task Given_ProductSourceThrowStatement_When_AnalyzingNoThrowPolicy_Then_ThrowDiagnosticIsReported()
    {
        // Arrange
        const string source = """
            using System;

            public sealed class Sample
            {
                public void Save()
                {
                    throw new InvalidOperationException("Unexpected state.");
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(NoThrowPolicyAnalyzer.ThrowDiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("explicit throw");
    }

    [Fact]
    public async Task Given_ProductSourceThrowExpression_When_AnalyzingNoThrowPolicy_Then_ThrowDiagnosticIsReported()
    {
        // Arrange
        const string source = """
            using System;

            public sealed class Sample
            {
                public string Save(string? value)
                {
                    return value ?? throw new InvalidOperationException("Missing value.");
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(NoThrowPolicyAnalyzer.ThrowDiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("explicit throw");
    }

    [Fact]
    public async Task Given_ProductSourceArgumentNullThrowHelper_When_AnalyzingNoThrowPolicy_Then_ThrowIfNullDiagnosticIsReported()
    {
        // Arrange
        const string source = """
            using System;

            public sealed class Sample
            {
                public void Save(string value)
                {
                    ArgumentNullException.ThrowIfNull(value);
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(NoThrowPolicyAnalyzer.ThrowIfNullDiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("ArgumentNullException.ThrowIfNull");
    }

    [Theory]
    [InlineData("global::System.ArgumentNullException.ThrowIfNull(value);")]
    [InlineData("ArgumentNull.ThrowIfNull(value);")]
    [InlineData("ThrowIfNull(value);")]
    [InlineData("ArgumentException.ThrowIfNullOrWhiteSpace(value);")]
    public async Task Given_ProductSourceThrowHelperVariants_When_AnalyzingNoThrowPolicy_Then_ThrowIfNullDiagnosticIsReported(string invocation)
    {
        // Arrange
        string source = """
            using System;
            using ArgumentNull = System.ArgumentNullException;
            using static System.ArgumentNullException;

            public sealed class Sample
            {
                public void Save(string value)
                {
                    INVOCATION
                }
            }
            """.Replace("INVOCATION", invocation, StringComparison.Ordinal);

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(NoThrowPolicyAnalyzer.ThrowIfNullDiagnosticIdentifier);
    }

    [Fact]
    public async Task Given_AllowlistedJsonConverterThrowStatement_When_AnalyzingNoThrowPolicy_Then_NoDiagnosticIsReported()
    {
        // Arrange
        const string source = """
            using System.Text.Json;

            public sealed class FlowNodeDtoJsonConverter
            {
                public object Read()
                {
                    throw new JsonException("Malformed flow node payload.");
                }
            }
            """;
        string filePath = Path.Combine("src", "Example.UI", "State", "FlowNodeDtoJsonConverter.cs");

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(
            source,
            filePath,
            "FlowNodeDtoJsonConverter.cs|Throw|System.Text.Json converter boundary.");

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_NoAllowlistConfigFile_When_AnalyzingNoThrowPolicy_Then_PolicyIsInactiveAndNoDiagnosticIsReported()
    {
        // Arrange
        const string source = """
            using System;

            public sealed class Sample
            {
                public void Save()
                {
                    throw new InvalidOperationException("Unexpected state.");
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source, "src/Sample.cs", allowlistText: null, supplyConfig: false);

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_AllowlistedStartupConfigurationThrowExpression_When_AnalyzingNoThrowPolicy_Then_NoDiagnosticIsReported()
    {
        // Arrange
        const string source = """
            using System;

            public sealed class DependencyInjection
            {
                public string ReadConnectionString(string? connectionString)
                {
                    return connectionString ?? throw new InvalidOperationException("Connection string is required.");
                }
            }
            """;
        string filePath = Path.Combine(
            "src",
            "services",
            "Example.FlowService",
            "Example.FlowService.Infrastructure",
            "DependencyInjection.cs");

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(
            source,
            filePath,
            "Infrastructure/DependencyInjection.cs|Throw|Startup configuration validation.");

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_UppercaseSrcPath_When_AnalyzingNoThrowPolicy_Then_ThrowDiagnosticIsReported()
    {
        const string source = """
            using System;

            public sealed class Sample
            {
                public void Save()
                {
                    throw new InvalidOperationException("Unexpected state.");
                }
            }
            """;

        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source, "SRC/Sample.cs");

        diagnostics.ShouldHaveSingleItem().Id.ShouldBe(NoThrowPolicyAnalyzer.ThrowDiagnosticIdentifier);
    }

    [Fact]
    public async Task Given_PartialSegmentAllowlistFragment_When_AnalyzingNoThrowPolicy_Then_ThrowDiagnosticIsStillReported()
    {
        const string source = """
            using System;

            public sealed class Sample
            {
                public void Save()
                {
                    throw new InvalidOperationException("Unexpected state.");
                }
            }
            """;

        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(
            source,
            "src/Sample.cs",
            "ample.cs|Throw|Partial segment must not allowlist.");

        diagnostics.ShouldHaveSingleItem().Id.ShouldBe(NoThrowPolicyAnalyzer.ThrowDiagnosticIdentifier);
    }

    [Fact]
    public async Task Given_AllowlistedThrowIfNull_When_AnalyzingNoThrowPolicy_Then_NoDiagnosticIsReported()
    {
        const string source = """
            using System;

            public sealed class Sample
            {
                public void Save(string value)
                {
                    ArgumentNullException.ThrowIfNull(value);
                }
            }
            """;

        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(
            source,
            "src/Sample.cs",
            "Sample.cs|ThrowIfNull|Framework boundary.");

        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_ThrowAllowlistDoesNotSuppressThrowIfNull_When_AnalyzingNoThrowPolicy_Then_DiagnosticIsReported()
    {
        const string source = """
            using System;

            public sealed class Sample
            {
                public void Save(string value)
                {
                    ArgumentNullException.ThrowIfNull(value);
                }
            }
            """;

        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(
            source,
            "src/Sample.cs",
            "Sample.cs|Throw|Wrong kind must not suppress ThrowIfNull.");

        diagnostics.ShouldHaveSingleItem().Id.ShouldBe(NoThrowPolicyAnalyzer.ThrowIfNullDiagnosticIdentifier);
    }

    private static async Task<ImmutableArray<Diagnostic>> AnalyzeAsync(
        string source,
        string filePath = "src/Sample.cs",
        string? allowlistText = null,
        bool supplyConfig = true)
    {
        SyntaxTree syntaxTree = CSharpSyntaxTree.ParseText(source, path: filePath);
        CSharpCompilation compilation = CSharpCompilation.Create(
            "MauragasCodeQualityAnalyzerTests",
            [syntaxTree],
            [MetadataReference.CreateFromFile(typeof(object).Assembly.Location)],
            new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary));

        ImmutableArray<DiagnosticAnalyzer> analyzers = [new NoThrowPolicyAnalyzer()];
        ImmutableArray<AdditionalText> additionalFiles = [];
        if (supplyConfig)
        {
            string configText = allowlistText ?? "# no-throw policy active, empty allowlist";
            additionalFiles = [new InMemoryAdditionalText("NoThrowAllowlist.codequality.txt", configText)];
        }

        CompilationWithAnalyzers compilationWithAnalyzers = compilation.WithAnalyzers(
            analyzers,
            new AnalyzerOptions(additionalFiles));

        return await compilationWithAnalyzers.GetAnalyzerDiagnosticsAsync();
    }

    private sealed class InMemoryAdditionalText(string path, string text) : AdditionalText
    {
        public override string Path => path;

        public override SourceText GetText(CancellationToken cancellationToken = default)
            => SourceText.From(text);
    }

    private static void AssertNoDiagnostics(ImmutableArray<Diagnostic> diagnostics)
    {
        diagnostics.ShouldBeEmpty(string.Join(Environment.NewLine, diagnostics.Select(diagnostic => diagnostic.ToString())));
    }
}
