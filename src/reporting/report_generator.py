"""
Generate human-readable and machine-readable trace reports.

Supports three output formats:
  - text:     Plain-text summary written to stdout or a file.
  - graphviz: DOT-language graph for rendering with Graphviz.
  - json:     Structured JSON for programmatic consumption.
"""

import json
import logging
from io import StringIO
from typing import Optional

from src.analysis.path_analyzer import AnalysisResult
from src.graph.dag_builder import ReasoningDAG

logger = logging.getLogger(__name__)

# ── Color scheme for Graphviz rendering ──────────────────────────────────────
ROLE_COLORS = {
    "problem": "#4A90D9",
    "proposer": "#7CB342",
    "critic": "#EF6C00",
    "summarizer": "#AB47BC",
}
STATUS_SHAPES = {
    "validated": "box",
    "invalidated": "octagon",
    None: "ellipse",
}
EDGE_STYLES = {
    "use": "solid",
    "critique": "dashed",
    "refine": "dotted",
}


class ReportGenerator:
    """Generate trace reports from a ReasoningDAG and AnalysisResult.

    Usage::

        gen = ReportGenerator()
        text = gen.generate(dag, analysis, output_format="text")
        print(text)
    """

    def generate(
        self,
        dag: ReasoningDAG,
        analysis: AnalysisResult,
        *,
        output_format: str = "text",
        include_invalidated: bool = True,
        show_content: bool = False,
    ) -> str:
        """Render the trace report.

        Args:
            dag: The reasoning DAG.
            analysis: Analysis results from PathAnalyzer.
            output_format: One of "text", "graphviz", "json".
            include_invalidated: Whether to include invalidated branches.
            show_content: Whether to include node text content in the report.

        Returns:
            The rendered report as a string.
        """
        if output_format == "text":
            return self._render_text(dag, analysis, include_invalidated, show_content)
        elif output_format == "graphviz":
            return self._render_graphviz(dag, analysis, include_invalidated)
        elif output_format == "json":
            return self._render_json(dag, analysis, include_invalidated, show_content)
        else:
            raise ValueError(f"Unsupported output format: {output_format!r}")

    # ── Text report ──────────────────────────────────────────────────────

    def _render_text(
        self,
        dag: ReasoningDAG,
        analysis: AnalysisResult,
        include_invalidated: bool,
        show_content: bool,
    ) -> str:
        buf = StringIO()
        buf.write("=" * 60 + "\n")
        buf.write("  DoT Trace Report\n")
        buf.write("=" * 60 + "\n\n")

        # Summary statistics
        buf.write("## Summary Statistics\n\n")
        buf.write(f"  Total nodes:          {analysis.total_nodes}\n")
        buf.write(f"  Validated:            {analysis.validated_count}\n")
        buf.write(f"  Invalidated:          {analysis.invalidated_count}\n")
        buf.write(f"  Unresolved:           {analysis.unresolved_count}\n")
        buf.write(f"  Edges:                {dag.edge_count}\n")
        buf.write(f"  Reasoning depth:      {analysis.depth}\n")
        buf.write(f"  Branching points:     {len(analysis.branching_points)}\n")
        if analysis.branching_points:
            buf.write(f"  Avg branching factor: {analysis.branching_factor:.2f}\n")
        buf.write(f"  Critique effectiveness: {analysis.critique_effectiveness:.1%}\n")
        buf.write("\n")

        # Critical path
        buf.write("## Critical Path (longest root → summarizer)\n\n")
        if analysis.critical_path:
            self._write_path(buf, dag, analysis.critical_path, show_content)
        else:
            buf.write("  (no path found)\n")
        buf.write("\n")

        # Validated path
        buf.write("## Validated Path (through validated nodes only)\n\n")
        if analysis.validated_path:
            self._write_path(buf, dag, analysis.validated_path, show_content)
        else:
            buf.write("  (no validated path found)\n")
        buf.write("\n")

        # Invalidated branches
        if include_invalidated:
            invalidated = dag.get_invalidated_nodes()
            if invalidated:
                buf.write("## Invalidated Nodes\n\n")
                for node in invalidated:
                    buf.write(f"  Node {node.id} (role={node.role})")
                    if show_content and node.content:
                        buf.write(f"\n    Content: {node.content[:200]}...")
                    buf.write("\n")
                buf.write("\n")

        # Orphan warnings
        if dag.orphan_ids:
            buf.write("## Warnings\n\n")
            buf.write(f"  Orphan nodes (no incoming edges): {dag.orphan_ids}\n")
            buf.write("\n")

        buf.write("=" * 60 + "\n")
        return buf.getvalue()

    @staticmethod
    def _write_path(
        buf: StringIO,
        dag: ReasoningDAG,
        path: list,
        show_content: bool,
    ) -> None:
        for i, nid in enumerate(path):
            node = dag.nodes.get(nid)
            if node is None:
                buf.write(f"  [{nid}] ???\n")
                continue
            status_str = f" [{node.status}]" if node.status else ""
            arrow = "  → " if i > 0 else "    "
            buf.write(f"{arrow}Node {nid} ({node.role}){status_str}\n")
            if show_content and node.content:
                snippet = node.content[:120].replace("\n", " ")
                buf.write(f"      {snippet}...\n")

    # ── Graphviz DOT rendering ───────────────────────────────────────────

    def _render_graphviz(
        self,
        dag: ReasoningDAG,
        analysis: AnalysisResult,
        include_invalidated: bool,
    ) -> str:
        buf = StringIO()
        buf.write("digraph DoT_Trace {\n")
        buf.write("  rankdir=TB;\n")
        buf.write('  node [fontname="Helvetica", fontsize=10];\n')
        buf.write('  edge [fontname="Helvetica", fontsize=8];\n\n')

        # Nodes
        for nid in dag.topological_order():
            node = dag.nodes[nid]
            if not include_invalidated and node.status == "invalidated":
                continue
            color = ROLE_COLORS.get(node.role, "#999999")
            shape = STATUS_SHAPES.get(node.status, "ellipse")
            label = f"Node {nid}\\n{node.role}"
            if node.status:
                label += f"\\n[{node.status}]"
            buf.write(
                f'  n{nid} [label="{label}", shape={shape}, '
                f'style=filled, fillcolor="{color}", fontcolor=white];\n'
            )

        buf.write("\n")

        # Edges
        for nid in dag.topological_order():
            node = dag.nodes.get(nid)
            if node is None:
                continue
            for edge in node.out_edges:
                if not include_invalidated:
                    dst_node = dag.nodes.get(edge.dst)
                    if dst_node and dst_node.status == "invalidated":
                        continue
                style = EDGE_STYLES.get(edge.kind, "solid")
                buf.write(
                    f'  n{edge.src} -> n{edge.dst} '
                    f'[label="{edge.kind}", style={style}];\n'
                )

        buf.write("}\n")
        return buf.getvalue()

    # ── JSON rendering ───────────────────────────────────────────────────

    def _render_json(
        self,
        dag: ReasoningDAG,
        analysis: AnalysisResult,
        include_invalidated: bool,
        show_content: bool,
    ) -> str:
        nodes_data = []
        for nid in dag.topological_order():
            node = dag.nodes[nid]
            if not include_invalidated and node.status == "invalidated":
                continue
            entry = {"id": nid, "role": node.role, "status": node.status}
            if show_content and node.content:
                entry["content"] = node.content
            nodes_data.append(entry)

        edges_data = []
        for nid in dag.topological_order():
            node = dag.nodes.get(nid)
            if node is None:
                continue
            for edge in node.out_edges:
                if not include_invalidated:
                    dst_node = dag.nodes.get(edge.dst)
                    if dst_node and dst_node.status == "invalidated":
                        continue
                edges_data.append(
                    {"src": edge.src, "dst": edge.dst, "kind": edge.kind}
                )

        report = {
            "summary": {
                "total_nodes": analysis.total_nodes,
                "validated": analysis.validated_count,
                "invalidated": analysis.invalidated_count,
                "unresolved": analysis.unresolved_count,
                "edges": dag.edge_count,
                "depth": analysis.depth,
                "branching_points": analysis.branching_points,
                "branching_factor": round(analysis.branching_factor, 2),
                "critique_effectiveness": round(analysis.critique_effectiveness, 4),
            },
            "critical_path": analysis.critical_path,
            "validated_path": analysis.validated_path,
            "nodes": nodes_data,
            "edges": edges_data,
        }
        return json.dumps(report, indent=2)
