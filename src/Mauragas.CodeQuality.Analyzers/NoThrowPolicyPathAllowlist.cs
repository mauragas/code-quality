using System;
using System.Collections.Generic;
using System.Collections.Immutable;
using System.Threading;

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.Diagnostics;
using Microsoft.CodeAnalysis.Text;

namespace Mauragas.CodeQuality.Analyzers;

internal enum NoThrowPolicyDiagnosticKind
{
    Throw,
    ThrowIfNull,
}

internal sealed class NoThrowPolicyAllowlistEntry
{
    internal NoThrowPolicyAllowlistEntry(
        string pathFragment,
        NoThrowPolicyDiagnosticKind diagnosticKind,
        string reason)
    {
        // Normalize once at parse time so per-node checks never re-allocate.
        PathFragment = NoThrowPolicyAllowlist.NormalizePath(pathFragment).Trim('/', ' ');
        DiagnosticKind = diagnosticKind;
        Reason = reason;
    }

    internal string PathFragment
    {
        get;
    }

    internal NoThrowPolicyDiagnosticKind DiagnosticKind
    {
        get;
    }

    internal string Reason
    {
        get;
    }
}

// Data-driven allowlist: entries come from consumer-supplied AdditionalFiles named
// *.codequality.txt. Each non-blank, non-comment line is:
//   pathFragment|Throw-or-ThrowIfNull|reason
// The policy is opt-in: with NO config file present, MCQ002/MCQ003 report nothing.
// Once any *.codequality.txt file is present (even comment-only), the policy is active
// and the parsed entries (possibly none) form the allowlist.
internal sealed class NoThrowPolicyAllowlist
{
    internal const string ConfigFileSuffix = ".codequality.txt";

    private readonly ImmutableArray<NoThrowPolicyAllowlistEntry> _entries;
    private readonly bool _policyEnabled;

    private NoThrowPolicyAllowlist(ImmutableArray<NoThrowPolicyAllowlistEntry> entries, bool policyEnabled)
    {
        _entries = entries;
        _policyEnabled = policyEnabled;
    }

    internal static NoThrowPolicyAllowlist Parse(AnalyzerOptions options, CancellationToken cancellationToken)
    {
        List<NoThrowPolicyAllowlistEntry> parsed = [];
        bool foundConfig = false;

        foreach (AdditionalText additionalFile in options.AdditionalFiles)
        {
            if (!additionalFile.Path.EndsWith(ConfigFileSuffix, StringComparison.OrdinalIgnoreCase))
            {
                continue;
            }

            foundConfig = true;

            SourceText? text = additionalFile.GetText(cancellationToken);
            if (text is null)
            {
                continue;
            }

            foreach (TextLine textLine in text.Lines)
            {
                string line = textLine.ToString().Trim();
                if (line.Length == 0 || line.StartsWith("#", StringComparison.Ordinal))
                {
                    continue;
                }

                string[] parts = line.Split('|');
                if (parts.Length < 3)
                {
                    continue;
                }

                string pathFragment = parts[0].Trim();
                string reason = string.Join("|", parts, 2, parts.Length - 2).Trim();
                if (pathFragment.Length == 0 || reason.Length == 0)
                {
                    continue;
                }

                // Kind comparison is case-insensitive: a `throw`/`throwifnull` typo
                // must not silently discard an otherwise valid entry.
                if (string.Equals(parts[1].Trim(), "Throw", StringComparison.OrdinalIgnoreCase))
                {
                    parsed.Add(new NoThrowPolicyAllowlistEntry(pathFragment, NoThrowPolicyDiagnosticKind.Throw, reason));
                }
                else if (string.Equals(parts[1].Trim(), "ThrowIfNull", StringComparison.OrdinalIgnoreCase)
                    || string.Equals(parts[1].Trim(), "ThrowIf", StringComparison.OrdinalIgnoreCase))
                {
                    parsed.Add(new NoThrowPolicyAllowlistEntry(pathFragment, NoThrowPolicyDiagnosticKind.ThrowIfNull, reason));
                }
            }
        }

        return new NoThrowPolicyAllowlist([.. parsed], foundConfig);
    }

    internal static string NormalizePath(string path)
    {
        return path.Replace('\\', '/');
    }

    internal bool ShouldAnalyze(string filePath)
    {
        return _policyEnabled && IsInAnalyzedScope(NormalizePath(filePath));
    }

    // Single normalization entry point used by both node checks: enabled, in
    // scope (a `src` path segment, case-insensitive, excluding `src/tools`),
    // and not allowlisted for this diagnostic kind. This policy intentionally
    // analyzes only files under a `src/` directory; that assumption is stated
    // in the MCQ002/MCQ003 descriptions so consumers outside that layout know
    // to rename the root or disable the rules.
    internal bool IsSuppressed(string filePath, NoThrowPolicyDiagnosticKind diagnosticKind)
    {
        if (!_policyEnabled)
        {
            return true;
        }

        string normalizedPath = NormalizePath(filePath);
        if (!IsInAnalyzedScope(normalizedPath))
        {
            return true;
        }

        return Allows(normalizedPath, diagnosticKind);
    }

    private static bool IsInAnalyzedScope(string normalizedPath)
    {
        string[] segments = normalizedPath.Split('/');
        for (int segmentIndex = 0; segmentIndex < segments.Length - 1; segmentIndex++)
        {
            if (!string.Equals(segments[segmentIndex], "src", StringComparison.OrdinalIgnoreCase))
            {
                continue;
            }

            // src/tools/** is tooling, not product code.
            if (segmentIndex + 1 < segments.Length
                && string.Equals(segments[segmentIndex + 1], "tools", StringComparison.OrdinalIgnoreCase))
            {
                return false;
            }

            return true;
        }

        return false;
    }

    internal bool Allows(string filePath, NoThrowPolicyDiagnosticKind diagnosticKind)
    {
        string normalizedPath = NormalizePath(filePath);

        foreach (NoThrowPolicyAllowlistEntry entry in _entries)
        {
            if (entry.DiagnosticKind == diagnosticKind
                && FragmentMatches(normalizedPath, entry.PathFragment))
            {
                return true;
            }
        }

        return false;
    }

    // Case-insensitive match. Single-segment fragments (a bare file name) must
    // align with whole path segments, so `ample.cs` does not allow
    // `src/Sample.cs` while `Sample.cs` does. Multi-segment fragments are
    // intentional suffixes (e.g. `Infrastructure/DependencyInjection.cs`
    // against `...Example.FlowService.Infrastructure/DependencyInjection.cs`)
    // and may suffix-match.
    private static bool FragmentMatches(string normalizedPath, string normalizedFragment)
    {
        if (normalizedFragment.Length == 0)
        {
            return false;
        }

        if (normalizedFragment.Contains("/"))
        {
            return string.Equals(normalizedPath, normalizedFragment, StringComparison.OrdinalIgnoreCase)
                || normalizedPath.EndsWith(normalizedFragment, StringComparison.OrdinalIgnoreCase)
                || normalizedPath.StartsWith(normalizedFragment + "/", StringComparison.OrdinalIgnoreCase)
                || normalizedPath.Contains("/" + normalizedFragment + "/", StringComparison.OrdinalIgnoreCase);
        }

        return string.Equals(normalizedPath, normalizedFragment, StringComparison.OrdinalIgnoreCase)
            || normalizedPath.EndsWith("/" + normalizedFragment, StringComparison.OrdinalIgnoreCase)
            || normalizedPath.StartsWith(normalizedFragment + "/", StringComparison.OrdinalIgnoreCase)
            || normalizedPath.Contains("/" + normalizedFragment + "/", StringComparison.OrdinalIgnoreCase);
    }
}
