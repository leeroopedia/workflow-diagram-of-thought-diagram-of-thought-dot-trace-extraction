"""
Analyze reasoning paths within a DoT DAG.

This module performs:
  - Critical path extraction (longest path from root to summarizer)
  - Validated-path extraction (only validated nodes)
  - Branching analysis (where the proposer explored alternatives)
  - Critique effectiveness metrics
"""

import logging
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

from src.graph.dag_builder import ReasoningDAG

logger = logging.getLogger(__name__)


@dataclass
class AnalysisResult:
    """Aggregated analysis of the reasoning DAG.

    Attributes:
        all_paths: Every path from root to a terminal node (list of node ID lists).
        critical_path: The longest root-to-terminal path.
        validated_path: The longest path through only validated+problem+summarizer nodes.
        branching_points: Node IDs where more than one outgoing edge exists.
        branching_factor: Average outgoing-edge count for branching points.
        depth: Length of the critical path.
        total_nodes: Number of nodes in the DAG.
        validated_count: Number of validated nodes.
        invalidated_count: Number of invalidated nodes.
        unresolved_count: Nodes with no status mark (excluding problem/summarizer).
        critique_effectiveness: Ratio of invalidated to total marked nodes.
    """
    all_paths: List[List[int]] = field(default_factory=list)
    critical_path: List[int] = field(default_factory=list)
    validated_path: List[int] = field(default_factory=list)
    branching_points: List[int] = field(default_factory=list)
    branching_factor: float = 0.0
    depth: int = 0
    total_nodes: int = 0
    validated_count: int = 0
    invalidated_count: int = 0
    unresolved_count: int = 0
    critique_effectiveness: float = 0.0


class PathAnalyzer:
    """Analyze reasoning paths in a DoT ReasoningDAG.

    Usage::

        analyzer = PathAnalyzer()
        result = analyzer.analyze(dag)
        print(result.critical_path)
        print(result.critique_effectiveness)
    """

    def analyze(self, dag: ReasoningDAG) -> AnalysisResult:
        """Run full analysis on the DAG.

        Args:
            dag: A fully constructed ReasoningDAG.

        Returns:
            An AnalysisResult with paths, metrics, and statistics.
        """
        result = AnalysisResult()
        result.total_nodes = dag.node_count

        # Count statuses
        for node in dag.nodes.values():
            if node.status == "validated":
                result.validated_count += 1
            elif node.status == "invalidated":
                result.invalidated_count += 1
            elif node.role not in ("problem", "summarizer"):
                result.unresolved_count += 1

        # Critique effectiveness
        marked_total = result.validated_count + result.invalidated_count
        if marked_total > 0:
            result.critique_effectiveness = result.invalidated_count / marked_total

        # All paths from root to terminals
        if dag.root_id is not None and dag.terminal_ids:
            for terminal in dag.terminal_ids:
                paths = self._find_all_paths(dag, dag.root_id, terminal)
                result.all_paths.extend(paths)

        # Critical path (longest)
        if result.all_paths:
            result.critical_path = max(result.all_paths, key=len)
            result.depth = len(result.critical_path)

        # Validated path
        result.validated_path = self._find_validated_path(dag)

        # Branching analysis
        result.branching_points = self._find_branching_points(dag)
        if result.branching_points:
            total_out = sum(
                len(dag.adjacency.get(nid, [])) for nid in result.branching_points
            )
            result.branching_factor = total_out / len(result.branching_points)

        logger.info(
            "Analysis complete: depth=%d, validated=%d, invalidated=%d, "
            "branches=%d, effectiveness=%.2f",
            result.depth, result.validated_count, result.invalidated_count,
            len(result.branching_points), result.critique_effectiveness,
        )
        return result

    def _find_all_paths(
        self, dag: ReasoningDAG, start: int, end: int
    ) -> List[List[int]]:
        """Find all paths from *start* to *end* using DFS."""
        paths: List[List[int]] = []
        stack: List[List[int]] = [[start]]
        while stack:
            path = stack.pop()
            current = path[-1]
            if current == end:
                paths.append(path)
                continue
            for neighbor in dag.adjacency.get(current, []):
                if neighbor not in path:  # avoid cycles (shouldn't exist, but safe)
                    stack.append(path + [neighbor])
        return paths

    def _find_validated_path(self, dag: ReasoningDAG) -> List[int]:
        """Find the longest path through only validated / root / terminal nodes."""
        allowed: Set[int] = set()
        for nid, node in dag.nodes.items():
            if node.role in ("problem", "summarizer") or node.status == "validated":
                allowed.add(nid)

        if dag.root_id is None:
            return []

        best_path: List[int] = []
        stack: List[List[int]] = [[dag.root_id]]
        while stack:
            path = stack.pop()
            current = path[-1]
            extended = False
            for neighbor in dag.adjacency.get(current, []):
                if neighbor in allowed and neighbor not in path:
                    stack.append(path + [neighbor])
                    extended = True
            if not extended and len(path) > len(best_path):
                best_path = path
        return best_path

    @staticmethod
    def _find_branching_points(dag: ReasoningDAG) -> List[int]:
        """Return node IDs that have more than one outgoing edge."""
        return sorted(
            nid for nid, succs in dag.adjacency.items() if len(succs) > 1
        )
