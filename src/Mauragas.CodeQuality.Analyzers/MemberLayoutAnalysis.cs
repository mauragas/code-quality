using System;
using System.Collections.Generic;
using System.Collections.Immutable;
using System.IO;
using System.Linq;
using System.Threading;

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Mauragas.CodeQuality.Analyzers;

internal static class MemberLayoutAnalysis
{
    internal static bool TryFindFirstViolation(
        TypeDeclarationSyntax typeDeclaration,
        out MemberLayoutViolation violation,
        CancellationToken cancellationToken = default)
    {
        violation = default;
        if (ShouldSkipType(typeDeclaration))
        {
            return false;
        }

        // Skip the whole type when any member cannot be classified (e.g. explicit
        // interface implementations), matching the code-fix path: reporting a violation
        // across a skipped member would offer a diagnostic with no possible fix.
        if (!TryGetSupportedEntries(typeDeclaration, out ImmutableArray<MemberLayoutEntry> supportedEntries))
        {
            return false;
        }

        // Report against the immediate predecessor (not the maximum-so-far) so the
        // message names the member the current member should immediately precede.
        for (int entryIndex = 1; entryIndex < supportedEntries.Length; entryIndex++)
        {
            cancellationToken.ThrowIfCancellationRequested();
            MemberLayoutEntry currentEntry = supportedEntries[entryIndex];
            MemberLayoutEntry predecessorEntry = supportedEntries[entryIndex - 1];
            if (currentEntry.CompareLayoutTo(predecessorEntry) < 0)
            {
                violation = new MemberLayoutViolation(currentEntry, predecessorEntry);
                return true;
            }
        }

        return false;
    }

    internal static bool CanOfferCodeFix(TypeDeclarationSyntax typeDeclaration)
    {
        // Offer a fix only when reordering a movable run actually changes the order.
        // Members that cannot move safely (fields, nested types, expression-bodied
        // members, commented members) act as barriers: runs between them are sorted
        // in place, so a fix is available for a type that also contains a field as
        // long as some movable run is out of order.
        return HasMovableRunOutOfOrder(typeDeclaration);
    }

    private static bool HasMovableRunOutOfOrder(TypeDeclarationSyntax typeDeclaration)
    {
        if (!TryGetSupportedEntries(typeDeclaration, out ImmutableArray<MemberLayoutEntry> entries))
        {
            return false;
        }

        int runStartIndex = 0;
        while (runStartIndex < entries.Length)
        {
            if (!entries[runStartIndex].SupportsCodeFix)
            {
                runStartIndex++;
                continue;
            }

            int runEndIndex = runStartIndex;
            while (runEndIndex < entries.Length && entries[runEndIndex].SupportsCodeFix)
            {
                runEndIndex++;
            }

            for (int entryIndex = runStartIndex + 1; entryIndex < runEndIndex; entryIndex++)
            {
                if (entries[entryIndex].CompareLayoutTo(entries[entryIndex - 1]) < 0)
                {
                    return true;
                }
            }

            runStartIndex = runEndIndex;
        }

        return false;
    }

    internal static ImmutableArray<MemberDeclarationSyntax> GetReorderedMembers(TypeDeclarationSyntax typeDeclaration)
    {
        if (!TryGetSupportedEntries(typeDeclaration, out ImmutableArray<MemberLayoutEntry> supportedEntries))
        {
            return [];
        }

        string memberIndentation = GetMemberIndentation(typeDeclaration);
        string endOfLine = GetEndOfLine(typeDeclaration);
        ImmutableArray<MemberDeclarationSyntax>.Builder reorderedMembers = ImmutableArray.CreateBuilder<MemberDeclarationSyntax>(supportedEntries.Length);

        int entryIndex = 0;
        while (entryIndex < supportedEntries.Length)
        {
            MemberLayoutEntry entry = supportedEntries[entryIndex];
            if (!entry.SupportsCodeFix)
            {
                // Barrier member: keep it exactly in place, trivia and all.
                reorderedMembers.Add(entry.Declaration);
                entryIndex++;
                continue;
            }

            int runStartIndex = entryIndex;
            while (entryIndex < supportedEntries.Length && supportedEntries[entryIndex].SupportsCodeFix)
            {
                entryIndex++;
            }

            List<MemberLayoutEntry> movableRun = [];
            for (int runEntryIndex = runStartIndex; runEntryIndex < entryIndex; runEntryIndex++)
            {
                movableRun.Add(supportedEntries[runEntryIndex]);
            }
            movableRun.Sort(static (leftEntry, rightEntry) => leftEntry.CompareLayoutTo(rightEntry));

            for (int runMemberIndex = 0; runMemberIndex < movableRun.Count; runMemberIndex++)
            {
                bool isFirstMember = (runStartIndex + runMemberIndex) == 0;
                reorderedMembers.Add(NormalizeMemberLeadingTrivia(
                    movableRun[runMemberIndex].Declaration,
                    memberIndentation,
                    endOfLine,
                    isFirstMember));
            }
        }

        return reorderedMembers.ToImmutable();
    }

    private static string GetEndOfLine(TypeDeclarationSyntax typeDeclaration)
    {
        SyntaxTrivia endOfLineTrivia = typeDeclaration.Members
            .SelectMany(static memberDeclaration => memberDeclaration.GetLeadingTrivia())
            .FirstOrDefault(static syntaxTrivia => syntaxTrivia.IsKind(SyntaxKind.EndOfLineTrivia));
        return endOfLineTrivia == default ? "\n" : endOfLineTrivia.ToString();
    }

    private static string GetMemberIndentation(TypeDeclarationSyntax typeDeclaration)
    {
        foreach (MemberDeclarationSyntax memberDeclaration in typeDeclaration.Members)
        {
            string indentation = GetIndentationFromLeadingTrivia(memberDeclaration.GetLeadingTrivia());
            if (!string.IsNullOrEmpty(indentation))
            {
                return indentation;
            }
        }

        return "    ";
    }

    private static string GetIndentationFromLeadingTrivia(SyntaxTriviaList leadingTrivia)
    {
        for (int triviaIndex = leadingTrivia.Count - 1; triviaIndex >= 0; triviaIndex--)
        {
            SyntaxTrivia syntaxTrivia = leadingTrivia[triviaIndex];
            if (syntaxTrivia.IsKind(SyntaxKind.WhitespaceTrivia))
            {
                return syntaxTrivia.ToString();
            }

            if (syntaxTrivia.IsKind(SyntaxKind.EndOfLineTrivia))
            {
                break;
            }
        }

        return string.Empty;
    }

    private static MemberDeclarationSyntax NormalizeMemberLeadingTrivia(
        MemberDeclarationSyntax memberDeclaration,
        string memberIndentation,
        string endOfLine,
        bool isFirstMember)
    {
        // Preserve documentation comments: carry the original doc-comment trivia
        // over verbatim (each on its own indented line) instead of dropping it
        // when the whitespace is normalized. Other leading trivia (blank lines,
        // indentation) is replaced.
        List<SyntaxTrivia> documentationTrivia =
        [
            .. memberDeclaration.GetLeadingTrivia()
                .Where(static syntaxTrivia => syntaxTrivia.IsKind(SyntaxKind.SingleLineDocumentationCommentTrivia)
                    || syntaxTrivia.IsKind(SyntaxKind.MultiLineDocumentationCommentTrivia)),
        ];

        List<SyntaxTrivia> leadingTrivia = [];
        if (!isFirstMember)
        {
            leadingTrivia.Add(SyntaxFactory.EndOfLine(endOfLine));
        }

        foreach (SyntaxTrivia docTrivia in documentationTrivia)
        {
            leadingTrivia.Add(SyntaxFactory.Whitespace(memberIndentation));
            leadingTrivia.Add(docTrivia);
            leadingTrivia.Add(SyntaxFactory.EndOfLine(endOfLine));
        }

        leadingTrivia.Add(SyntaxFactory.Whitespace(memberIndentation));
        return memberDeclaration.WithLeadingTrivia(SyntaxFactory.TriviaList(leadingTrivia));
    }

    private static bool TryGetSupportedEntries(TypeDeclarationSyntax typeDeclaration, out ImmutableArray<MemberLayoutEntry> supportedEntries)
    {
        ImmutableArray<MemberLayoutEntry>.Builder entriesBuilder = ImmutableArray.CreateBuilder<MemberLayoutEntry>();
        int originalIndex = 0;

        foreach (MemberDeclarationSyntax memberDeclaration in typeDeclaration.Members)
        {
            if (!TryCreateLayoutEntry(memberDeclaration, originalIndex, out MemberLayoutEntry memberLayoutEntry))
            {
                supportedEntries = [];
                return false;
            }

            entriesBuilder.Add(memberLayoutEntry);
            originalIndex++;
        }

        supportedEntries = entriesBuilder.ToImmutable();
        return true;
    }

    private static bool ShouldSkipType(TypeDeclarationSyntax typeDeclaration)
    {
        if (typeDeclaration.Modifiers.Any(SyntaxKind.PartialKeyword))
        {
            return true;
        }

        if (IsGeneratedFile(typeDeclaration.SyntaxTree.FilePath))
        {
            return true;
        }

        // Only directives attached to the type's own member list matter: a
        // directive inside a method body must not disable layout checks for the
        // whole type, and scanning every descendant (including nested types,
        // which are checked separately) is quadratic on deep nesting.
        if (HasDirectiveTrivia(typeDeclaration.GetLeadingTrivia())
            || HasDirectiveTrivia(typeDeclaration.OpenBraceToken.TrailingTrivia)
            || HasDirectiveTrivia(typeDeclaration.CloseBraceToken.LeadingTrivia))
        {
            return true;
        }

        return typeDeclaration.Members.Any(memberDeclaration => HasDirectiveTrivia(memberDeclaration.GetLeadingTrivia()));
    }

    private static bool HasDirectiveTrivia(SyntaxTriviaList triviaList)
    {
        return triviaList.Any(static syntaxTrivia => syntaxTrivia.IsDirective);
    }

    private static bool IsGeneratedFile(string filePath)
    {
        if (string.IsNullOrWhiteSpace(filePath))
        {
            return false;
        }

        string fileName = Path.GetFileName(filePath);
        return fileName.EndsWith(".designer.cs", StringComparison.OrdinalIgnoreCase)
            || fileName.EndsWith(".g.cs", StringComparison.OrdinalIgnoreCase)
            || fileName.EndsWith(".g.i.cs", StringComparison.OrdinalIgnoreCase)
            || fileName.EndsWith(".generated.cs", StringComparison.OrdinalIgnoreCase);
    }

    private static bool TryCreateLayoutEntry(MemberDeclarationSyntax memberDeclaration, int originalIndex, out MemberLayoutEntry entry)
    {
        entry = default;

        if (IsExplicitInterfaceImplementation(memberDeclaration))
        {
            return false;
        }

        AccessibilityBucket accessibilityBucket = GetAccessibilityBucket(memberDeclaration);
        if (!TryClassifyMember(memberDeclaration, accessibilityBucket, out LayoutBucket layoutBucket, out string visibilityRank))
        {
            return false;
        }

        entry = new MemberLayoutEntry(
            layoutBucket,
            visibilityRank,
            originalIndex,
            GetDisplayName(memberDeclaration),
            memberDeclaration,
            SupportsCodeFix(memberDeclaration));

        return true;
    }

    private static bool TryClassifyMember(
        MemberDeclarationSyntax memberDeclaration,
        AccessibilityBucket accessibilityBucket,
        out LayoutBucket layoutBucket,
        out string visibilityRank)
    {
        visibilityRank = string.Empty;

        if (TryClassifyNestedType(memberDeclaration, out layoutBucket))
        {
            return true;
        }

        if (TryClassifyField(memberDeclaration, accessibilityBucket, out layoutBucket, out visibilityRank))
        {
            return true;
        }

        if (TryClassifyConstructor(memberDeclaration, accessibilityBucket, out layoutBucket, out visibilityRank))
        {
            return true;
        }

        if (TryClassifyDestructor(memberDeclaration, out layoutBucket))
        {
            return true;
        }

        if (TryClassifyEventOrDelegate(memberDeclaration, accessibilityBucket, out layoutBucket, out visibilityRank))
        {
            return true;
        }

        if (TryClassifyPropertyLike(memberDeclaration, accessibilityBucket, out layoutBucket, out visibilityRank))
        {
            return true;
        }

        if (TryClassifyOperator(memberDeclaration, out layoutBucket))
        {
            return true;
        }

        if (TryClassifyMethod(memberDeclaration, accessibilityBucket, out layoutBucket, out visibilityRank))
        {
            return true;
        }

        layoutBucket = default;
        return false;
    }

    private static bool TryClassifyNestedType(
        MemberDeclarationSyntax memberDeclaration,
        out LayoutBucket layoutBucket)
    {
        layoutBucket = default;
        if (!IsNestedType(memberDeclaration))
        {
            return false;
        }

        layoutBucket = LayoutBucket.NestedType;
        return true;
    }

    private static bool TryClassifyField(
        MemberDeclarationSyntax memberDeclaration,
        AccessibilityBucket accessibilityBucket,
        out LayoutBucket layoutBucket,
        out string visibilityRank)
    {
        layoutBucket = default;
        visibilityRank = string.Empty;

        if (memberDeclaration is not FieldDeclarationSyntax fieldDeclaration)
        {
            return false;
        }

        layoutBucket = GetFieldBucket(fieldDeclaration);
        visibilityRank = GetVisibilityRank(accessibilityBucket);
        return true;
    }

    private static bool TryClassifyConstructor(
        MemberDeclarationSyntax memberDeclaration,
        AccessibilityBucket accessibilityBucket,
        out LayoutBucket layoutBucket,
        out string visibilityRank)
    {
        layoutBucket = default;
        visibilityRank = string.Empty;

        if (memberDeclaration is not ConstructorDeclarationSyntax constructorDeclaration)
        {
            return false;
        }

        layoutBucket = ContainsModifier(constructorDeclaration.Modifiers, SyntaxKind.StaticKeyword)
            ? LayoutBucket.StaticConstructor
            : LayoutBucket.InstanceConstructor;
        visibilityRank = GetVisibilityRank(accessibilityBucket);
        return true;
    }

    private static bool TryClassifyDestructor(
        MemberDeclarationSyntax memberDeclaration,
        out LayoutBucket layoutBucket)
    {
        if (memberDeclaration is not DestructorDeclarationSyntax)
        {
            layoutBucket = default;
            return false;
        }

        layoutBucket = LayoutBucket.Finalizer;
        return true;
    }

    private static bool TryClassifyEventOrDelegate(
        MemberDeclarationSyntax memberDeclaration,
        AccessibilityBucket accessibilityBucket,
        out LayoutBucket layoutBucket,
        out string visibilityRank)
    {
        visibilityRank = string.Empty;

        if (memberDeclaration is EventFieldDeclarationSyntax eventFieldDeclaration)
        {
            layoutBucket = ContainsModifier(eventFieldDeclaration.Modifiers, SyntaxKind.StaticKeyword)
                ? LayoutBucket.StaticEvent
                : LayoutBucket.EventOrDelegate;
            visibilityRank = GetVisibilityRank(accessibilityBucket);
            return true;
        }

        if (memberDeclaration is EventDeclarationSyntax eventDeclaration)
        {
            layoutBucket = ContainsModifier(eventDeclaration.Modifiers, SyntaxKind.StaticKeyword)
                ? LayoutBucket.StaticEvent
                : LayoutBucket.EventOrDelegate;
            visibilityRank = GetVisibilityRank(accessibilityBucket);
            return true;
        }

        if (memberDeclaration is DelegateDeclarationSyntax)
        {
            layoutBucket = LayoutBucket.EventOrDelegate;
            visibilityRank = GetVisibilityRank(accessibilityBucket);
            return true;
        }

        layoutBucket = default;
        return false;
    }

    private static bool TryClassifyPropertyLike(
        MemberDeclarationSyntax memberDeclaration,
        AccessibilityBucket accessibilityBucket,
        out LayoutBucket layoutBucket,
        out string visibilityRank)
    {
        layoutBucket = default;
        visibilityRank = string.Empty;

        if (!IsPropertyLike(memberDeclaration))
        {
            return false;
        }

        layoutBucket = ContainsModifier(GetModifiers(memberDeclaration), SyntaxKind.StaticKeyword)
            ? LayoutBucket.StaticProperty
            : LayoutBucket.Property;
        visibilityRank = GetVisibilityRank(accessibilityBucket);
        return true;
    }

    private static bool TryClassifyOperator(
        MemberDeclarationSyntax memberDeclaration,
        out LayoutBucket layoutBucket)
    {
        if (memberDeclaration is not (OperatorDeclarationSyntax or ConversionOperatorDeclarationSyntax))
        {
            layoutBucket = default;
            return false;
        }

        layoutBucket = LayoutBucket.StaticOperator;
        return true;
    }

    private static bool TryClassifyMethod(
        MemberDeclarationSyntax memberDeclaration,
        AccessibilityBucket accessibilityBucket,
        out LayoutBucket layoutBucket,
        out string visibilityRank)
    {
        layoutBucket = default;
        visibilityRank = string.Empty;

        if (memberDeclaration is not MethodDeclarationSyntax methodDeclaration)
        {
            return false;
        }

        bool isStaticNonPrivateMethod = ContainsModifier(methodDeclaration.Modifiers, SyntaxKind.StaticKeyword)
            && accessibilityBucket != AccessibilityBucket.Private;

        layoutBucket = isStaticNonPrivateMethod
            ? LayoutBucket.StaticMethod
            : LayoutBucket.Method;
        visibilityRank = GetVisibilityRank(accessibilityBucket);
        return true;
    }

    private static string GetVisibilityRank(AccessibilityBucket accessibilityBucket)
    {
        return accessibilityBucket switch
        {
            AccessibilityBucket.Public => "0",
            AccessibilityBucket.InternalOrProtected => "1",
            _ => "2",
        };
    }

    private static AccessibilityBucket GetAccessibilityBucket(MemberDeclarationSyntax memberDeclaration)
    {
        if (memberDeclaration is OperatorDeclarationSyntax or ConversionOperatorDeclarationSyntax)
        {
            return AccessibilityBucket.Public;
        }

        SyntaxTokenList modifiers = GetModifiers(memberDeclaration);
        bool isPublic = ContainsModifier(modifiers, SyntaxKind.PublicKeyword);
        bool hasPrivate = ContainsModifier(modifiers, SyntaxKind.PrivateKeyword);
        bool hasProtected = ContainsModifier(modifiers, SyntaxKind.ProtectedKeyword);
        bool hasInternal = ContainsModifier(modifiers, SyntaxKind.InternalKeyword);

        // The most restrictive modifier wins (mirroring C# accessibility-domain
        // semantics): `private protected` is effectively private, while
        // `protected internal` sits in the middle tier.
        if (isPublic)
        {
            return AccessibilityBucket.Public;
        }

        if (hasPrivate && hasProtected)
        {
            return AccessibilityBucket.Private;
        }

        if (hasInternal || hasProtected)
        {
            return AccessibilityBucket.InternalOrProtected;
        }

        return AccessibilityBucket.Private;
    }

    private static SyntaxTokenList GetModifiers(MemberDeclarationSyntax memberDeclaration)
    {
        return memberDeclaration switch
        {
            BaseFieldDeclarationSyntax baseFieldDeclaration => baseFieldDeclaration.Modifiers,
            BaseMethodDeclarationSyntax baseMethodDeclaration => baseMethodDeclaration.Modifiers,
            BasePropertyDeclarationSyntax basePropertyDeclaration => basePropertyDeclaration.Modifiers,
            BaseTypeDeclarationSyntax baseTypeDeclaration => baseTypeDeclaration.Modifiers,
            DelegateDeclarationSyntax delegateDeclaration => delegateDeclaration.Modifiers,
            _ => default,
        };
    }

    private static bool ContainsModifier(SyntaxTokenList modifiers, SyntaxKind modifierKind)
    {
        return modifiers.Any(modifierKind);
    }

    private static LayoutBucket GetFieldBucket(FieldDeclarationSyntax fieldDeclaration)
    {
        SyntaxTokenList modifiers = fieldDeclaration.Modifiers;
        if (ContainsModifier(modifiers, SyntaxKind.ConstKeyword))
        {
            return LayoutBucket.ConstantField;
        }

        if (ContainsModifier(modifiers, SyntaxKind.StaticKeyword)
            && ContainsModifier(modifiers, SyntaxKind.ReadOnlyKeyword))
        {
            return LayoutBucket.StaticReadonlyField;
        }

        bool hasStaticModifier = ContainsModifier(modifiers, SyntaxKind.StaticKeyword);
        return hasStaticModifier
            ? LayoutBucket.StaticField
            : LayoutBucket.InstanceField;
    }

    private static bool IsExplicitInterfaceImplementation(MemberDeclarationSyntax memberDeclaration)
    {
        return memberDeclaration switch
        {
            EventDeclarationSyntax { ExplicitInterfaceSpecifier: not null } => true,
            IndexerDeclarationSyntax { ExplicitInterfaceSpecifier: not null } => true,
            MethodDeclarationSyntax { ExplicitInterfaceSpecifier: not null } => true,
            PropertyDeclarationSyntax { ExplicitInterfaceSpecifier: not null } => true,
            _ => false,
        };
    }

    private static bool IsPropertyLike(MemberDeclarationSyntax memberDeclaration)
    {
        return memberDeclaration is PropertyDeclarationSyntax
            or IndexerDeclarationSyntax;
    }

    private static bool IsNestedType(MemberDeclarationSyntax memberDeclaration)
    {
        return memberDeclaration is BaseTypeDeclarationSyntax;
    }

    private static bool SupportsCodeFix(MemberDeclarationSyntax memberDeclaration)
    {
        if (HasUnsafeGroupingTrivia(memberDeclaration))
        {
            return false;
        }

        if (memberDeclaration is DestructorDeclarationSyntax
            or FieldDeclarationSyntax
            or EventFieldDeclarationSyntax)
        {
            return false;
        }

        bool supportsCodeFixForMemberKind = memberDeclaration switch
        {
            ConstructorDeclarationSyntax constructorDeclaration => !ContainsModifier(constructorDeclaration.Modifiers, SyntaxKind.StaticKeyword),
            ConversionOperatorDeclarationSyntax => true,
            EventDeclarationSyntax => true,
            IndexerDeclarationSyntax { ExpressionBody: null } => true,
            MethodDeclarationSyntax => true,
            OperatorDeclarationSyntax => true,
            PropertyDeclarationSyntax { ExpressionBody: null } => true,
            _ => false,
        };

        return !IsNestedType(memberDeclaration)
            && supportsCodeFixForMemberKind;
    }

    private static bool HasUnsafeGroupingTrivia(MemberDeclarationSyntax memberDeclaration)
    {
        return memberDeclaration.GetLeadingTrivia().Any(IsUnsafeGroupingTrivia)
            || memberDeclaration.GetTrailingTrivia().Any(IsUnsafeGroupingTrivia);
    }

    private static bool IsUnsafeGroupingTrivia(SyntaxTrivia syntaxTrivia)
    {
        return syntaxTrivia.Kind() is SyntaxKind.DisabledTextTrivia
            or SyntaxKind.MultiLineCommentTrivia
            or SyntaxKind.SingleLineCommentTrivia
            or SyntaxKind.SkippedTokensTrivia;
    }

    private static string GetDisplayName(MemberDeclarationSyntax memberDeclaration)
    {
        return memberDeclaration switch
        {
            ClassDeclarationSyntax classDeclaration => classDeclaration.Identifier.ValueText,
            ConstructorDeclarationSyntax constructorDeclaration => GetConstructorDisplayName(constructorDeclaration),
            ConversionOperatorDeclarationSyntax conversionOperatorDeclaration => GetConversionOperatorDisplayName(conversionOperatorDeclaration),
            DelegateDeclarationSyntax delegateDeclaration => delegateDeclaration.Identifier.ValueText,
            DestructorDeclarationSyntax destructorDeclaration => $"~{destructorDeclaration.Identifier.ValueText}()",
            EnumDeclarationSyntax enumDeclaration => enumDeclaration.Identifier.ValueText,
            EventDeclarationSyntax eventDeclaration => eventDeclaration.Identifier.ValueText,
            EventFieldDeclarationSyntax eventFieldDeclaration => GetVariableDisplayName(eventFieldDeclaration.Declaration.Variables),
            FieldDeclarationSyntax fieldDeclaration => GetVariableDisplayName(fieldDeclaration.Declaration.Variables),
            IndexerDeclarationSyntax => "this[]",
            InterfaceDeclarationSyntax interfaceDeclaration => interfaceDeclaration.Identifier.ValueText,
            MethodDeclarationSyntax methodDeclaration => methodDeclaration.Identifier.ValueText,
            OperatorDeclarationSyntax operatorDeclaration => $"operator {operatorDeclaration.OperatorToken.ValueText}",
            PropertyDeclarationSyntax propertyDeclaration => propertyDeclaration.Identifier.ValueText,
            RecordDeclarationSyntax recordDeclaration => recordDeclaration.Identifier.ValueText,
            StructDeclarationSyntax structDeclaration => structDeclaration.Identifier.ValueText,
            _ => memberDeclaration.Kind().ToString(),
        };
    }

    private static string GetConstructorDisplayName(ConstructorDeclarationSyntax constructorDeclaration)
    {
        string typeName = constructorDeclaration.Identifier.ValueText;
        return ContainsModifier(constructorDeclaration.Modifiers, SyntaxKind.StaticKeyword)
            ? $"static {typeName}()"
            : $"{typeName}()";
    }

    private static string GetConversionOperatorDisplayName(ConversionOperatorDeclarationSyntax conversionOperatorDeclaration)
    {
        string conversionKind = conversionOperatorDeclaration.ImplicitOrExplicitKeyword.IsKind(SyntaxKind.ImplicitKeyword)
            ? "implicit"
            : "explicit";
        string targetTypeDisplayName = conversionOperatorDeclaration.Type.ToString();
        return $"{conversionKind} operator {targetTypeDisplayName}";
    }

    private static string GetVariableDisplayName(SeparatedSyntaxList<VariableDeclaratorSyntax> variables)
    {
        return variables.Count switch
        {
            0 => string.Empty,
            1 => variables[0].Identifier.ValueText,
            _ => string.Join(", ", variables.Select(static variable => variable.Identifier.ValueText)),
        };
    }

    private enum AccessibilityBucket
    {
        Private,
        InternalOrProtected,
        Public,
    }

    internal enum LayoutBucket
    {
        ConstantField,
        StaticReadonlyField,
        StaticField,
        StaticConstructor,
        StaticEvent,
        StaticProperty,
        StaticOperator,
        StaticMethod,
        InstanceField,
        InstanceConstructor,
        Finalizer,
        EventOrDelegate,
        Property,
        Method,
        NestedType,
    }
}

internal readonly struct MemberLayoutViolation
{
    internal MemberLayoutViolation(MemberLayoutEntry currentEntry, MemberLayoutEntry blockingEntry)
    {
        CurrentEntry = currentEntry;
        BlockingEntry = blockingEntry;
    }

    internal MemberLayoutEntry CurrentEntry
    {
        get;
    }

    internal MemberLayoutEntry BlockingEntry
    {
        get;
    }
}

internal readonly struct MemberLayoutEntry
{
    internal MemberLayoutEntry(
        MemberLayoutAnalysis.LayoutBucket bucket,
        string visibilityRank,
        int originalIndex,
        string displayName,
        MemberDeclarationSyntax declaration,
        bool supportsCodeFix)
    {
        Bucket = bucket;
        VisibilityRank = visibilityRank;
        OriginalIndex = originalIndex;
        DisplayName = displayName;
        Declaration = declaration;
        SupportsCodeFix = supportsCodeFix;
    }

    internal MemberLayoutAnalysis.LayoutBucket Bucket
    {
        get;
    }

    internal string VisibilityRank
    {
        get;
    }

    internal int OriginalIndex
    {
        get;
    }

    internal string DisplayName
    {
        get;
    }

    internal MemberDeclarationSyntax Declaration
    {
        get;
    }

    internal bool SupportsCodeFix
    {
        get;
    }

    internal int CompareLayoutTo(MemberLayoutEntry other)
    {
        int bucketComparison = Bucket.CompareTo(other.Bucket);
        if (bucketComparison != 0)
        {
            return bucketComparison;
        }

        int caseInsensitiveNameComparison = string.Compare(VisibilityRank, other.VisibilityRank, StringComparison.OrdinalIgnoreCase);
        if (caseInsensitiveNameComparison != 0)
        {
            return caseInsensitiveNameComparison;
        }

        int caseSensitiveNameComparison = string.Compare(VisibilityRank, other.VisibilityRank, StringComparison.Ordinal);
        return caseSensitiveNameComparison != 0 ? caseSensitiveNameComparison : OriginalIndex.CompareTo(other.OriginalIndex);
    }
}
