#!/usr/bin/env python3
"""
Extract and analyze a DoT reasoning trace.

This is the main entry point for the DoT Trace Extraction workflow.
It reads raw DoT output, parses the typed records, reconstructs the
reasoning DAG, analyzes paths, and generates a report.

Usage:
    python scripts/extract_trace.py --input examples/sample_trace.txt
    python scripts/extract_trace.py --input trace.txt --format graphviz -o trace.dot
    python scripts/extract_trace.py --input trace.txt --format json --show-content
    python scripts/extract_trace.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

# Allow running from the repo root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.parsers.record_parser import RecordParser
from src.parsers.xml_extractor import XMLBlockExtractor
from src.graph.dag_builder import DAGBuilder
from src.analysis.path_analyzer import PathAnalyzer
from src.reporting.report_generator import ReportGenerator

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
        "--format", "-f",
        choices=["text", "graphviz", "json"],
        default="text",
        help="Output report format (default: text).",
    )
    parser.add_argument(
        "--output", "-o",
        type=Path,
        default=None,
        help="Write report to this file instead of stdout.",
    )
    parser.add_argument(
        "--show-content",
        action="store_true",
        default=False,
        help="Include node text content in the report.",
    )
    parser.add_argument(
        "--hide-invalidated",
        action="store_true",
        default=False,
        help="Exclude invalidated branches from the report.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        default=False,
        help="Raise errors on malformed records instead of skipping.",
    )
    args = parser.parse_args()

    # Step 1: Collect raw DoT output
    logger.info("Reading DoT output from %s", args.input)
    raw_text = args.input.read_text(encoding="utf-8")
    if not raw_text.strip():
        logger.error("Input file is empty.")
        sys.exit(1)

    # Step 2: Parse typed records
    logger.info("Parsing typed records...")
    record_parser = RecordParser(strict=args.strict)
    parse_result = record_parser.parse(raw_text)

    if not parse_result.nodes:
        logger.error("No @node records found in the input. Is this a valid DoT trace?")
        sys.exit(1)

    # Extract XML block content
    xml_extractor = XMLBlockExtractor()
    content_map = xml_extractor.build_content_map(raw_text)

    # Step 3: Reconstruct the DAG
    logger.info("Reconstructing the reasoning DAG...")
    dag_builder = DAGBuilder()
    dag = dag_builder.build(parse_result)
    dag = dag_builder.enrich_content(dag, content_map)

    # Step 4: Analyze reasoning paths
    logger.info("Analyzing reasoning paths...")
    analyzer = PathAnalyzer()
    analysis = analyzer.analyze(dag)

    # Step 5: Generate trace report
    logger.info("Generating %s report...", args.format)
    reporter = ReportGenerator()
    report = reporter.generate(
        dag,
        analysis,
        output_format=args.format,
        include_invalidated=not args.hide_invalidated,
        show_content=args.show_content,
    )

    if args.output:
        args.output.write_text(report, encoding="utf-8")
        logger.info("Report written to %s", args.output)
    else:
        print(report)

    logger.info("Trace extraction completed successfully.")


if __name__ == "__main__":
    main()
