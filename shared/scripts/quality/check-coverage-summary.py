#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def normalize_assembly_name(assembly_name: str | None) -> str:
    if assembly_name is None:
        return ""

    segments = [segment.lower() for segment in str(assembly_name).split(".") if segment]
    return ".".join(segments)


class CoverageInputError(ValueError):
    """Raised when the summary or policy input is missing or malformed (exit 2)."""


def build_normalized_name_lookup(items: dict[str, dict[str, object]]) -> dict[str, dict[str, object]]:
    normalized_lookup: dict[str, dict[str, object]] = {}
    for item_name, item in items.items():
        normalized_name = normalize_assembly_name(item_name)
        if not normalized_name:
            continue
        if normalized_name in normalized_lookup:
            print(
                f"Warning: assembly names collide after normalization ('{item_name}' vs earlier entry); "
                "keeping the first.",
                file=sys.stderr,
            )
            continue
        normalized_lookup[normalized_name] = item

    return normalized_lookup


def build_normalized_policy_lookup(policy_assemblies: list[dict[str, object]]) -> dict[str, dict[str, object]]:
    normalized_lookup: dict[str, dict[str, object]] = {}
    for assembly_policy in policy_assemblies:
        assembly_name = str(assembly_policy["name"])
        normalized_name = normalize_assembly_name(assembly_name)
        if normalized_name and normalized_name not in normalized_lookup:
            normalized_lookup[normalized_name] = assembly_policy

    return normalized_lookup


def format_percentage(value: float | int) -> str:
    return f"{float(value):.1f}%"


def add_floor_violation(
    violations: list[str],
    label: str,
    actual_percentage: float | int | None,
    minimum_percentage: float | int,
) -> None:
    if actual_percentage is None:
        violations.append(
            f"{label} does not report the required coverage metric, but the policy requires at least {format_percentage(minimum_percentage)}.")
        return

    if actual_percentage < minimum_percentage:
        violations.append(
            f"{label} {format_percentage(actual_percentage)} is below the required floor of {format_percentage(minimum_percentage)}.")


def add_informational_message(
    informational_messages: list[str],
    label: str,
    actual_percentage: float | int | None,
    minimum_percentage: float | int,
) -> None:
    if actual_percentage is None:
        informational_messages.append(
            f"Informational: {label} does not report the required coverage metric, but the policy requires at least {format_percentage(minimum_percentage)}.")
        return

    if actual_percentage < minimum_percentage:
        informational_messages.append(
            f"Informational: {label} {format_percentage(actual_percentage)} is below the required floor of {format_percentage(minimum_percentage)}.")


def validate_overall_coverage(
    summary_root: dict[str, float | int],
    policy_document: dict[str, object],
    violations: list[str],
    informational_messages: list[str],
) -> None:
    """Validate overall floors. They gate (violations) unless the policy
    explicitly sets ``"overallIsGate": false`` -- the shipped policy gates,
    so a 0% summary can never pass out of the box."""
    overall_policy = policy_document["overall"]
    if overall_policy.get("overallIsGate", True):
        add_floor_violation(
            violations,
            "Overall line coverage",
            summary_root.get("linecoverage"),
            overall_policy["minimumLineCoverage"],
        )
        add_floor_violation(
            violations,
            "Overall branch coverage",
            summary_root.get("branchcoverage"),
            overall_policy["minimumBranchCoverage"],
        )
        return

    add_informational_message(
        informational_messages,
        "Overall line coverage",
        summary_root.get("linecoverage"),
        overall_policy["minimumLineCoverage"],
    )
    add_informational_message(
        informational_messages,
        "Overall branch coverage",
        summary_root.get("branchcoverage"),
        overall_policy["minimumBranchCoverage"],
    )


def validate_assembly_coverage(assembly_map: dict[str, dict[str, object]], policy_document: dict[str, object], violations: list[str]) -> None:
    normalized_assembly_map = build_normalized_name_lookup(assembly_map)

    for assembly_policy in policy_document["assemblies"]:
        assembly_name = str(assembly_policy["name"])
        normalized_assembly_name = normalize_assembly_name(assembly_name)
        assembly_summary = normalized_assembly_map.get(normalized_assembly_name)
        if assembly_summary is None:
            violations.append(f"Coverage summary does not contain the required assembly '{assembly_name}'.")
            continue

        add_floor_violation(
            violations,
            f"{assembly_name} line coverage",
            assembly_summary.get("coverage"),
            assembly_policy["minimumLineCoverage"],
        )

        minimum_branch_coverage = assembly_policy.get("minimumBranchCoverage")
        if minimum_branch_coverage is None:
            continue

        add_floor_violation(
            violations,
            f"{assembly_name} branch coverage",
            assembly_summary.get("branchcoverage"),
            minimum_branch_coverage,
        )


def is_aggregate_class(class_name: str) -> bool:
    """Return True when the class leaf name is or ends with PascalCase ``Aggregate``.

    Case-sensitive on purpose: ``Myaggregate`` does not gate, ``OrderAggregate``
    and a class literally named ``Aggregate`` do. ``AggregateRoot`` does not.
    """
    leaf_name = class_name.rsplit(".", 1)[-1] if class_name else ""
    return leaf_name == "Aggregate" or leaf_name.endswith("Aggregate")


def get_aggregate_validation_thresholds(assembly_policy: dict[str, object] | None, overall_policy: dict[str, object]) -> tuple[float | int, float | int | None]:
    minimum_line_coverage = overall_policy["minimumLineCoverage"]
    minimum_branch_coverage = overall_policy.get("minimumBranchCoverage")

    if assembly_policy is None:
        return minimum_line_coverage, minimum_branch_coverage

    minimum_line_coverage = assembly_policy["minimumLineCoverage"]
    minimum_branch_coverage = assembly_policy.get("minimumBranchCoverage", minimum_branch_coverage)
    return minimum_line_coverage, minimum_branch_coverage


def validate_aggregate_class_entry(
    violations: list[str],
    assembly_name: str,
    class_entry: dict[str, object],
    minimum_line_coverage: float | int,
    minimum_branch_coverage: float | int | None,
) -> None:
    add_floor_violation(
        violations,
        f"{assembly_name} aggregate line coverage",
        class_entry.get("coverage"),
        minimum_line_coverage,
    )

    if minimum_branch_coverage is None:
        return

    add_floor_violation(
        violations,
        f"{assembly_name} aggregate branch coverage",
        class_entry.get("branchcoverage"),
        minimum_branch_coverage,
    )


def get_aggregate_class_entries(assembly_name: str, assembly_summary: dict[str, object]) -> list[dict[str, object]]:
    classes_in_assembly = assembly_summary.get("classesinassembly")
    if isinstance(classes_in_assembly, list):
        return [
            class_entry
            for class_entry in classes_in_assembly
            if isinstance(class_entry, dict)
            and is_aggregate_class(str(class_entry.get("name", "")))
        ]

    return []


def validate_aggregate_coverage(assembly_map: dict[str, dict[str, object]], policy_document: dict[str, object], violations: list[str]) -> None:
    normalized_policy_lookup = build_normalized_policy_lookup(policy_document["assemblies"])
    overall_policy = policy_document["overall"]

    for assembly_name, assembly_summary in assembly_map.items():
        aggregate_class_entries = get_aggregate_class_entries(assembly_name, assembly_summary)
        if not aggregate_class_entries:
            continue

        assembly_policy = normalized_policy_lookup.get(normalize_assembly_name(assembly_name))
        minimum_line_coverage, minimum_branch_coverage = get_aggregate_validation_thresholds(assembly_policy, overall_policy)

        for class_entry in aggregate_class_entries:
            validate_aggregate_class_entry(
                violations,
                assembly_name,
                class_entry,
                minimum_line_coverage,
                minimum_branch_coverage,
            )


def load_json_document(path: Path, label: str) -> dict[str, object]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise CoverageInputError(f"{label} file could not be read: {path}: {error}") from error
    except json.JSONDecodeError as error:
        raise CoverageInputError(f"{label} file is not valid JSON: {path}: {error}") from error
    if not isinstance(document, dict):
        raise CoverageInputError(f"{label} file must contain a JSON object: {path}")
    return document


def require_object(document: dict[str, object], key: str, label: str) -> dict[str, object]:
    value = document.get(key)
    if not isinstance(value, dict):
        raise CoverageInputError(f"{label} is missing required object '{key}'.")
    return value


def require_list(document: dict[str, object], key: str, label: str) -> list[object]:
    value = document.get(key)
    if not isinstance(value, list):
        raise CoverageInputError(f"{label} is missing required list '{key}'.")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate a ReportGenerator Summary.json against a checked-in policy. "
                    "Cobertura/OpenCover XML is not accepted directly; convert to Summary.json first.")
    parser.add_argument("--summary", required=True, help="Path to ReportGenerator Summary.json")
    parser.add_argument("--policy", required=True, help="Path to the checked-in coverage policy JSON file")
    arguments = parser.parse_args()

    summary_path = Path(arguments.summary)
    policy_path = Path(arguments.policy)

    try:
        summary_document = load_json_document(summary_path, "Coverage summary")
        policy_document = load_json_document(policy_path, "Coverage policy")

        summary_root = require_object(summary_document, "summary", "Coverage summary")
        coverage_section = require_object(summary_document, "coverage", "Coverage summary")
        assemblies = require_list(coverage_section, "assemblies", "Coverage summary 'coverage' section")
        assembly_map: dict[str, dict[str, object]] = {}
        for assembly in assemblies:
            if not isinstance(assembly, dict) or not isinstance(assembly.get("name"), str):
                raise CoverageInputError("Coverage summary assemblies must be objects with a string 'name'.")
            assembly_map[assembly["name"]] = assembly

        overall_policy = require_object(policy_document, "overall", "Coverage policy")
        for floor_key in ("minimumLineCoverage", "minimumBranchCoverage"):
            if not isinstance(overall_policy.get(floor_key), (int, float)):
                raise CoverageInputError(f"Coverage policy 'overall' must define numeric '{floor_key}'.")
        require_list(policy_document, "assemblies", "Coverage policy")
    except CoverageInputError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    violations: list[str] = []
    informational_messages: list[str] = []

    validate_overall_coverage(summary_root, policy_document, violations, informational_messages)
    validate_assembly_coverage(assembly_map, policy_document, violations)
    validate_aggregate_coverage(assembly_map, policy_document, violations)

    if informational_messages:
        print("Coverage policy informational notices:")
        for informational_message in informational_messages:
            print(f" - {informational_message}")

    if violations:
        print("Coverage policy violations detected:")
        for violation in violations:
            print(f" - {violation}")
        return 1

    print("Coverage policy passed.")
    overall_line_coverage = summary_root.get("linecoverage")
    overall_branch_coverage = summary_root.get("branchcoverage")
    print(f"Overall line coverage: {format_percentage(overall_line_coverage) if overall_line_coverage is not None else 'not reported'}")
    print(f"Overall branch coverage: {format_percentage(overall_branch_coverage) if overall_branch_coverage is not None else 'not reported'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
