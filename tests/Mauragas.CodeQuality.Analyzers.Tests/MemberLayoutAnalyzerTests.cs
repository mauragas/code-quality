using System.Collections.Immutable;

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.Diagnostics;

using Shouldly;

using Xunit;

namespace Mauragas.CodeQuality.Analyzers.Tests;

public sealed class MemberLayoutAnalyzerTests
{
    [Fact]
    public void Given_MemberLayoutAnalyzerDescriptor_When_CheckingDescription_Then_DescriptionReflectsExpandedOrderingPolicy()
    {
        // Arrange
        DiagnosticDescriptor descriptor = new MemberLayoutAnalyzer().SupportedDiagnostics.ShouldHaveSingleItem();

        // Act
        string description = descriptor.Description.ToString();

        // Assert
        description.ShouldContain("non-helper static members");
        description.ShouldContain("fields");
        description.ShouldContain("constructors");
        description.ShouldContain("finalizers");
        description.ShouldContain("events");
        description.ShouldContain("delegates");
        description.ShouldContain("nested types last");
    }

    [Fact]
    public async Task Given_CorrectlyOrderedTypeMembers_When_AnalyzingMemberLayout_Then_NoDiagnosticIsReported()
    {
        // Arrange
        const string source = """
            using System;

            public sealed class Sample
            {
                public const int MaximumCount = 10;

                private const string DefaultTitle = "";

                public static readonly string SharedName = string.Empty;

                private static int instanceCount;

                static Sample()
                {
                }

                public static Sample Create()
                {
                    return new Sample();
                }

                private readonly string name = string.Empty;

                public Sample()
                {
                }

                ~Sample()
                {
                }

                public event EventHandler? Saved;

                private delegate void SaveHandler();

                public string Name { get; } = string.Empty;

                internal string InternalName { get; } = string.Empty;

                private string PrivateName { get; } = string.Empty;

                public void Save()
                {
                }

                protected virtual void OnSaved()
                {
                }

                private void Build()
                {
                }

                public enum State
                {
                    Ready,
                }

                private sealed record Snapshot;
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Theory]
    [InlineData("Sample.designer.cs")]
    [InlineData("Sample.g.cs")]
    [InlineData("Sample.g.i.cs")]
    [InlineData("Sample.generated.cs")]
    public async Task Given_GeneratedFileSuffix_When_AnalyzingMemberLayout_Then_NoDiagnosticIsReported(string filePath)
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
                public void Save()
                {
                }

                public string Name { get; } = string.Empty;
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source, filePath);

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_PartialType_When_AnalyzingMemberLayout_Then_NoDiagnosticIsReported()
    {
        // Arrange
        const string source = """
            public sealed partial class Sample
            {
                public void Save()
                {
                }

                public string Name { get; } = string.Empty;
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_ExplicitInterfaceImplementationWithOutOfOrderMembers_When_AnalyzingMemberLayout_Then_NoDiagnosticIsReported()
    {
        // Arrange
        const string source = """
            public interface ISample
            {
                void Save();
            }

            public sealed class Sample : ISample
            {
                public string Name { get; } = string.Empty;

                void ISample.Save()
                {
                }

                public Sample()
                {
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_PreprocessorDirectivesInsideType_When_AnalyzingMemberLayout_Then_NoDiagnosticIsReported()
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
            #if DEBUG
                public void Save()
                {
                }
            #endif

                public string Name { get; } = string.Empty;
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Theory]
    [InlineData("public record Sample")]
    [InlineData("public struct Sample")]
    public async Task Given_OuterRecordOrStruct_When_AnalyzingMemberLayout_Then_NoDiagnosticIsReported(string typeDeclaration)
    {
        // Arrange
        string source = $$"""
            {{typeDeclaration}}
            {
                public string Name { get; } = string.Empty;

                public void Save()
                {
                }

                private void Build()
                {
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_PrivateMemberAfterPrivateNestedType_When_AnalyzingMemberLayout_Then_DiagnosticReportsPrivateMember()
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
                private sealed record Snapshot;

                private void Build()
                {
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(MemberLayoutAnalyzer.DiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("Build");
        diagnostic.GetMessage().ShouldContain("Snapshot");
    }

    [Fact]
    public async Task Given_PublicMethodsInNarrativeOrder_When_AnalyzingMemberLayout_Then_NoDiagnosticIsReported()
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
                public string Name { get; } = string.Empty;

                public void Save()
                {
                }

                public void Archive()
                {
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_PublicPropertyBeforePublicConstructor_When_AnalyzingMemberLayout_Then_DiagnosticReportsConstructor()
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

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(MemberLayoutAnalyzer.DiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("Sample()");
        diagnostic.GetMessage().ShouldContain("Name");
    }

    [Fact]
    public async Task Given_StaticFieldAfterPublicProperty_When_AnalyzingMemberLayout_Then_DiagnosticReportsStaticField()
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
                public string Name { get; } = string.Empty;

                public static readonly string SharedName = string.Empty;
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(MemberLayoutAnalyzer.DiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("SharedName");
        diagnostic.GetMessage().ShouldContain("Name");
    }

    [Fact]
    public async Task Given_StaticMethodAfterInstanceProperty_When_AnalyzingMemberLayout_Then_DiagnosticReportsStaticMethod()
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
                public string Name { get; } = string.Empty;

                public static Sample Create()
                {
                    return new Sample();
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(MemberLayoutAnalyzer.DiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("Create");
        diagnostic.GetMessage().ShouldContain("Name");
    }

    [Fact]
    public async Task Given_PrivateStaticHelperAfterPublicMethod_When_AnalyzingMemberLayout_Then_NoDiagnosticIsReported()
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
                public string Name { get; } = string.Empty;

                public string Build()
                {
                    return CreateName();
                }

                private static string CreateName()
                {
                    return string.Empty;
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_FinalizerBeforeInstanceConstructor_When_AnalyzingMemberLayout_Then_DiagnosticReportsConstructor()
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
                ~Sample()
                {
                }

                public Sample()
                {
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(MemberLayoutAnalyzer.DiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("Sample()");
        diagnostic.GetMessage().ShouldContain("~Sample()");
    }

    [Fact]
    public async Task Given_PublicDelegateAfterPublicProperty_When_AnalyzingMemberLayout_Then_DiagnosticReportsDelegate()
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
                public string Name { get; } = string.Empty;

                public delegate void SavedHandler();
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(MemberLayoutAnalyzer.DiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("SavedHandler");
        diagnostic.GetMessage().ShouldContain("Name");
    }

    [Fact]
    public async Task Given_PublicMethodsOrderedByPascalCaseWords_When_AnalyzingMemberLayout_Then_NoDiagnosticIsReported()
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
                public void GetTeamsPhoneLinksAsync()
                {
                }

                public void GetTeamsPhoneLinkScriptAsync()
                {
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_PublicEventBeforePublicConstructor_When_AnalyzingMemberLayout_Then_DiagnosticReportsConstructor()
    {
        // Arrange
        const string source = """
            using System;

            public sealed class Sample
            {
                public event EventHandler? Saved;

                public Sample()
                {
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(MemberLayoutAnalyzer.DiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("Sample()");
        diagnostic.GetMessage().ShouldContain("Saved");
    }

    [Fact]
    public async Task Given_PublicMethodBeforePublicOperator_When_AnalyzingMemberLayout_Then_DiagnosticReportsOperator()
    {
        // Arrange
        const string source = """
            public readonly struct Sample
            {
                public void Save()
                {
                }

                public static Sample operator +(Sample left, Sample right)
                {
                    return left;
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(MemberLayoutAnalyzer.DiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("operator +");
        diagnostic.GetMessage().ShouldContain("Save");
    }

    [Fact]
    public async Task Given_PublicNestedTypeBeforePublicMethod_When_AnalyzingMemberLayout_Then_DiagnosticReportsMethod()
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
                public enum State
                {
                    Ready,
                }

                public void Save()
                {
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(MemberLayoutAnalyzer.DiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("Save");
        diagnostic.GetMessage().ShouldContain("State");
    }

    [Fact]
    public async Task Given_InstancePropertyBeforeStaticProperty_When_AnalyzingMemberLayout_Then_DiagnosticReportsStaticProperty()
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
                public string Name { get; } = string.Empty;

                public static string SharedName { get; } = string.Empty;
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(MemberLayoutAnalyzer.DiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("SharedName");
        diagnostic.GetMessage().ShouldContain("Name");
    }

    [Fact]
    public async Task Given_PublicDisposeMethodAfterPublicApiMethod_When_AnalyzingMemberLayout_Then_NoDiagnosticIsReported()
    {
        // Arrange
        const string source = """
            using System;
            using System.Threading.Tasks;

            public sealed class Sample : IAsyncDisposable
            {
                public ValueTask<string> Prompt()
                {
                    return ValueTask.FromResult(string.Empty);
                }

                public ValueTask DisposeAsync()
                {
                    return ValueTask.CompletedTask;
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_InstanceConstructorBeforeStaticConstructor_When_AnalyzingMemberLayout_Then_DiagnosticReportsStaticConstructor()
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
                private Sample()
                {
                }

                static Sample()
                {
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(MemberLayoutAnalyzer.DiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("static Sample()");
        diagnostic.GetMessage().ShouldContain("Sample()");
    }

    [Fact]
    public async Task Given_RecordStructWithPrivateNestedRecordLast_When_AnalyzingMemberLayout_Then_NoDiagnosticIsReported()
    {
        // Arrange
        const string source = """
            public readonly record struct Sample
            {
                public string Name { get; init; }

                public void Save()
                {
                }

                private void Build()
                {
                }

                private readonly record struct Snapshot;
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_TypeMembersOutOfLayoutOrder_When_AnalyzingMemberLayout_Then_DiagnosticReportsFirstOutOfOrderMember()
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
                public void Save()
                {
                }

                public string Name { get; } = string.Empty;
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(MemberLayoutAnalyzer.DiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("Name");
        diagnostic.GetMessage().ShouldContain("Save");
    }

    [Fact]
    public async Task Given_ExplicitInterfaceImplementation_When_AnalyzingMemberLayout_Then_NoDiagnosticIsReported()
    {
        // Arrange
        const string source = """
            using System;

            public sealed class Sample : IDisposable
            {
                void IDisposable.Dispose()
                {
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        AssertNoDiagnostics(diagnostics);
    }

    [Fact]
    public async Task Given_InternalMemberAfterPrivateNestedType_When_AnalyzingMemberLayout_Then_DiagnosticReportsInternalMember()
    {
        // Arrange
        const string source = """
            public sealed class Sample
            {
                private sealed record Snapshot;

                internal void Load()
                {
                }
            }
            """;

        // Act
        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        // Assert
        Diagnostic diagnostic = diagnostics.ShouldHaveSingleItem();
        diagnostic.Id.ShouldBe(MemberLayoutAnalyzer.DiagnosticIdentifier);
        diagnostic.GetMessage().ShouldContain("Load");
        diagnostic.GetMessage().ShouldContain("Snapshot");
    }

    [Fact]
    public async Task Given_PrivateMemberBeforePrivateProtectedMember_When_AnalyzingMemberLayout_Then_NoDiagnosticIsReported()
    {
        // `private protected` is effectively private (most restrictive modifier wins),
        // so it must not sort into the internal/protected tier before plain private.
        const string source = """
            public sealed class Sample
            {
                private string PrivateName { get; } = string.Empty;

                private protected string PrivateProtectedName { get; } = string.Empty;
            }
            """;

        ImmutableArray<Diagnostic> diagnostics = await AnalyzeAsync(source);

        AssertNoDiagnostics(diagnostics);
    }

    private static async Task<ImmutableArray<Diagnostic>> AnalyzeAsync(string source, string filePath = "Sample.cs")
    {
        SyntaxTree syntaxTree = CSharpSyntaxTree.ParseText(source, path: filePath);
        CSharpCompilation compilation = CSharpCompilation.Create(
            "MauragasAnalyzerTests",
            [syntaxTree],
            [MetadataReference.CreateFromFile(typeof(object).Assembly.Location)],
            new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary));

        ImmutableArray<DiagnosticAnalyzer> analyzers = [new MemberLayoutAnalyzer()];
        CompilationWithAnalyzers compilationWithAnalyzers = compilation.WithAnalyzers(analyzers);

        return await compilationWithAnalyzers.GetAnalyzerDiagnosticsAsync();
    }

    private static void AssertNoDiagnostics(ImmutableArray<Diagnostic> diagnostics)
    {
        diagnostics.ShouldBeEmpty(string.Join(Environment.NewLine, diagnostics.Select(diagnostic => diagnostic.ToString())));
    }
}
