#!/usr/bin/env python3
"""
Validate a DoT trace for structural correctness.

Checks that the typed records form a well-structured DAG:
  - All edges satisfy src < dst (acyclicity)
  - Every edge endpoint references a declared node
  - Every status target references a declared node
  - The DAG has exactly one problem (root) node
  - At least one summarizer (terminal) node exists
  - No orphan nodes (except the root)

Usage:
    python scripts/validate_trace.py --input examples/sample_trace.txt
    python scripts/validate_trace.py --input trace.txt --strict
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.parsers.record_parser import RecordParser
from src.graph.dag_builder import DAGBuilder

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--input", "-i",
        type=Path,
        required=True,
        help="Path to a file containing raw DoT output.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        default=False,
        help="Treat warnings as errors.",
    )
    args = parser.parse_args()

    raw_text = args.input.read_text(encoding="utf-8")
    issues: list[str] = []

    # Parse records
    record_parser = RecordParser(strict=args.strict)
    parse_result = record_parser.parse(raw_text)
    issues.extend(parse_result.warnings)

    if not parse_result.nodes:
        issues.append("CRITICAL: No @node records found.")
        _report(issues)
        sys.exit(1)

    # Build DAG
    try:
        dag_builder = DAGBuilder()
        dag = dag_builder.build(parse_result)
    except ValueError as exc:
        issues.append(f"CRITICAL: {exc}")
        _report(issues)
        sys.exit(1)

    # Validate node references
    node_ids = set(dag.nodes.keys())
    for edge in parse_result.edges:
        if edge.src not in node_ids:
            issues.append(f"Edge src={edge.src} references undeclared node.")
        if edge.dst not in node_ids:
            issues.append(f"Edge dst={edge.dst} references undeclared node.")
    for status in parse_result.statuses:
        if status.target not in node_ids:
            issues.append(f"Status target={status.target} references undeclared node.")

    # Structural checks
    if dag.root_id is None:
        issues.append("No problem (root) node found.")
    problem_nodes = [n for n in dag.nodes.values() if n.role == "problem"]
    if len(problem_nodes) > 1:
        issues.append(f"Multiple problem nodes found: {[n.id for n in problem_nodes]}")
    if not dag.terminal_ids:
        issues.append("No summarizer (terminal) node found.")
    if dag.orphan_ids:
        issues.append(f"Orphan nodes (no incoming edges): {dag.orphan_ids}")

    _report(issues)
    sys.exit(1 if issues else 0)


def _report(issues: list[str]) -> None:
    if issues:
        print(f"VALIDATION FAILED — {len(issues)} issue(s):\n")
        for i, issue in enumerate(issues, 1):
            print(f"  {i}. {issue}")
    else:
        print("VALIDATION PASSED — trace is structurally correct.")


if __name__ == "__main__":
    main()
