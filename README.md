# DoT Trace Extraction

> Parse, reconstruct, and analyze the structured reasoning DAG from Diagram-of-Thought LLM output.

## Overview

### What is this?

When a Large Language Model reasons using the [Diagram of Thought (DoT)](https://arxiv.org/abs/2409.10038) framework, it embeds typed serialization records (`@node`, `@edge`, `@status`) directly in its text output. These records form the backbone of a Directed Acyclic Graph (DAG) that captures how the model proposed ideas, critiqued its own steps, and synthesized a final answer. This tool extracts that graph from raw text and turns it into an inspectable, analyzable structure.

### Why use this?

Without this tool you would need to manually read through interleaved XML-tagged LLM output and mentally reconstruct which reasoning steps were validated, which were rejected, and how the final conclusion was reached. This pipeline automates the entire process — parsing, graph reconstruction, path analysis, and report generation — so you get a clear picture of the model's reasoning quality in seconds.

### When to use this?

Use this after running a DoT iterative reasoning session when you need to:

- **Verify** the model's reasoning path and confirm it only synthesized from validated steps
- **Debug** unexpected conclusions by tracing back through the DAG
- **Evaluate** reasoning quality across many traces (branching factor, critique effectiveness, depth)
- **Visualize** the reasoning graph for presentations, papers, or audits

**Example use cases:**
- Post-hoc analysis of LLM reasoning for safety audits
- Automated evaluation pipelines for reasoning quality benchmarks
- Debugging incorrect answers by inspecting which propositions were validated vs. invalidated
- Generating Graphviz diagrams of reasoning traces for documentation

---

## Quick Start

### Prerequisites

- Python 3.10+
- No external dependencies required for core functionality (standard library only)
- Optional: `pytest` for running tests, `graphviz` CLI for rendering DOT files

### Installation

```bash
git clone https://github.com/leeroopedia/workflow-diagram-of-thought-diagram-of-thought-dot-trace-extraction.git
cd workflow-diagram-of-thought-diagram-of-thought-dot-trace-extraction
pip install -r requirements.txt  # optional — installs pytest and pyyaml
```

### Basic Usage

```bash
# Analyze the included sample trace
python scripts/extract_trace.py --input examples/sample_trace.txt

# Generate a Graphviz DOT file
python scripts/extract_trace.py --input examples/branching_trace.txt --format graphviz -o trace.dot

# Validate a trace for structural correctness
python scripts/validate_trace.py --input examples/sample_trace.txt
```

---

## Project Structure

```
workflow-diagram-of-thought-dot-trace-extraction/
├── README.md
├── requirements.txt
├── .gitignore
├── config/
│   └── default.yaml            # Default configuration
├── src/
│   ├── __init__.py
│   ├── parsers/                # Step 1–2: Record extraction
│   │   ├── __init__.py
│   │   ├── record_parser.py    # @node/@edge/@status regex parsing
│   │   └── xml_extractor.py    # XML role-block content extraction
│   ├── graph/                  # Step 3: DAG reconstruction
│   │   ├── __init__.py
│   │   └── dag_builder.py      # Build adjacency list, validate acyclicity
│   ├── analysis/               # Step 4: Path analysis
│   │   ├── __init__.py
│   │   └── path_analyzer.py    # Critical path, branching, critique metrics
│   └── reporting/              # Step 5: Report generation
│       ├── __init__.py
│       └── report_generator.py # Text, Graphviz, and JSON output
├── scripts/
│   ├── extract_trace.py        # Main entry point — full pipeline
│   └── validate_trace.py       # Structural validation only
├── prompts/
│   └── iterative-reasoner.md   # DoT system prompt (for generating traces)
├── examples/
│   ├── sample_trace.txt        # Simple linear trace (strawberry counting)
│   └── branching_trace.txt     # Branching trace with invalidation (15% of 240)
└── tests/
    ├── test_record_parser.py
    ├── test_dag_builder.py
    └── test_path_analyzer.py
```

**Why this structure?** The workflow is a five-step data extraction and analysis pipeline, so the code is organized by pipeline stage: `parsers/` handles ingestion (steps 1–2), `graph/` handles reconstruction (step 3), `analysis/` handles traversal (step 4), and `reporting/` handles output (step 5). Each directory maps to a distinct responsibility, making it straightforward to extend any single stage independently.

---

## Configuration

### Key Parameters

| Parameter | CLI Flag | Description | Default |
|-----------|----------|-------------|---------|
| Input file | `--input`, `-i` | Path to raw DoT output text | *(required)* |
| Output format | `--format`, `-f` | `text`, `graphviz`, or `json` | `text` |
| Output file | `--output`, `-o` | Write to file instead of stdout | stdout |
| Show content | `--show-content` | Include node text in the report | `false` |
| Hide invalidated | `--hide-invalidated` | Exclude invalidated branches | `false` |
| Strict mode | `--strict` | Error on malformed records | `false` |

---

## Detailed Usage

### Step-by-Step Guide

**1. Generate a DoT trace.** Run the DoT iterative reasoning workflow with a capable LLM using the system prompt in `prompts/iterative-reasoner.md`. Save the full output to a file.

**2. Extract and analyze the trace:**

```bash
python scripts/extract_trace.py --input my_trace.txt
```

This runs the full pipeline: parse records, build the DAG, analyze paths, and print a text report.

**3. Generate a visual graph:**

```bash
python scripts/extract_trace.py --input my_trace.txt --format graphviz -o trace.dot
dot -Tpng trace.dot -o trace.png   # requires Graphviz CLI
```

**4. Get structured JSON output** (for programmatic use):

```bash
python scripts/extract_trace.py --input my_trace.txt --format json --show-content
```

**5. Validate structural correctness** (useful in CI pipelines):

```bash
python scripts/validate_trace.py --input my_trace.txt --strict
```

### Typed Record Format

The parser expects these record patterns anywhere in the text:

```
@node id=<integer> role={problem|proposer|critic|summarizer}
@edge src=<integer> dst=<integer> kind={use|critique|refine}
@status target=<integer> mark={validated|invalidated}
```

The acyclicity constraint requires `src < dst` for all edges.

---

## Development

### Running Tests

```bash
pytest tests/ -v
```

All 20 tests cover the parser, DAG builder, and path analyzer.

### Using as a Library

```python
from src.parsers import RecordParser, XMLBlockExtractor
from src.graph import DAGBuilder
from src.analysis import PathAnalyzer
from src.reporting import ReportGenerator

raw_text = open("trace.txt").read()

# Parse
parser = RecordParser()
parse_result = parser.parse(raw_text)

# Build DAG
dag = DAGBuilder().build(parse_result)
content_map = XMLBlockExtractor().build_content_map(raw_text)
dag = DAGBuilder().enrich_content(dag, content_map)

# Analyze
analysis = PathAnalyzer().analyze(dag)

# Report
report = ReportGenerator().generate(dag, analysis, output_format="json")
print(report)
```

---

## References

- **Paper:** Zhang & Yao, *On the Diagram of Thought*, arXiv:2409.10038 — [https://arxiv.org/abs/2409.10038](https://arxiv.org/abs/2409.10038)
- **Original Repository:** [https://github.com/diagram-of-thought/diagram-of-thought](https://github.com/diagram-of-thought/diagram-of-thought)
- **Interactive Demo:** [https://chatgpt.com/g/g-oPWt6oqF0-iterative-reasoner](https://chatgpt.com/g/g-oPWt6oqF0-iterative-reasoner)

---

## License

MIT
