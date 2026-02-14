"""
Reconstruct a Directed Acyclic Graph from parsed DoT records.

The DAG is the central data structure: nodes represent reasoning steps,
edges represent dependencies (use, critique, refine), and status marks
overlay validation decisions onto proposer nodes.
"""

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

from src.parsers.record_parser import (
    EdgeRecord,
    NodeRecord,
    ParseResult,
    StatusRecord,
)

logger = logging.getLogger(__name__)


@dataclass
class NodeInfo:
    """Rich metadata for a single DAG node."""
    id: int
    role: str
    status: Optional[str] = None  # "validated" | "invalidated" | None
    content: Optional[str] = None
    in_edges: List[EdgeRecord] = field(default_factory=list)
    out_edges: List[EdgeRecord] = field(default_factory=list)


@dataclass
class ReasoningDAG:
    """The fully reconstructed reasoning DAG.

    Attributes:
        nodes: Mapping from node ID to NodeInfo.
        adjacency: Forward adjacency list (node_id -> list of successor IDs).
        reverse_adjacency: Reverse adjacency list (node_id -> list of predecessor IDs).
        root_id: The problem node ID (typically 1).
        terminal_ids: IDs of summarizer nodes (leaf nodes).
        orphan_ids: Nodes with no incoming edges except the root.
    """
    nodes: Dict[int, NodeInfo] = field(default_factory=dict)
    adjacency: Dict[int, List[int]] = field(default_factory=dict)
    reverse_adjacency: Dict[int, List[int]] = field(default_factory=dict)
    root_id: Optional[int] = None
    terminal_ids: List[int] = field(default_factory=list)
    orphan_ids: List[int] = field(default_factory=list)

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def edge_count(self) -> int:
        return sum(len(succs) for succs in self.adjacency.values())

    def get_validated_nodes(self) -> List[NodeInfo]:
        """Return all nodes with status='validated'."""
        return [n for n in self.nodes.values() if n.status == "validated"]

    def get_invalidated_nodes(self) -> List[NodeInfo]:
        """Return all nodes with status='invalidated'."""
        return [n for n in self.nodes.values() if n.status == "invalidated"]

    def topological_order(self) -> List[int]:
        """Return node IDs in topological order.

        Since the DoT protocol enforces src < dst for all edges,
        sorting by node ID gives a valid topological ordering.
        """
        return sorted(self.nodes.keys())


class DAGBuilder:
    """Build a ReasoningDAG from parsed records.

    Usage::

        builder = DAGBuilder()
        dag = builder.build(parse_result)
        dag = builder.enrich_content(dag, content_map)
    """

    def build(self, parse_result: ParseResult) -> ReasoningDAG:
        """Construct a ReasoningDAG from a ParseResult.

        Args:
            parse_result: Output from RecordParser.parse().

        Returns:
            A validated ReasoningDAG.

        Raises:
            ValueError: If acyclicity constraint is violated.
        """
        dag = ReasoningDAG()

        # Register nodes
        for node in parse_result.nodes:
            dag.nodes[node.id] = NodeInfo(id=node.id, role=node.role)
            dag.adjacency.setdefault(node.id, [])
            dag.reverse_adjacency.setdefault(node.id, [])

        # Register edges
        for edge in parse_result.edges:
            if edge.src >= edge.dst:
                raise ValueError(
                    f"Acyclicity violation: edge src={edge.src} >= dst={edge.dst}"
                )
            dag.adjacency.setdefault(edge.src, []).append(edge.dst)
            dag.reverse_adjacency.setdefault(edge.dst, []).append(edge.src)

            if edge.src in dag.nodes:
                dag.nodes[edge.src].out_edges.append(edge)
            if edge.dst in dag.nodes:
                dag.nodes[edge.dst].in_edges.append(edge)

        # Apply status marks
        for status in parse_result.statuses:
            if status.target in dag.nodes:
                dag.nodes[status.target].status = status.mark
            else:
                logger.warning(
                    "Status target=%d not found in node registry", status.target
                )

        # Identify root, terminals, and orphans
        dag.root_id = self._find_root(dag)
        dag.terminal_ids = self._find_terminals(dag)
        dag.orphan_ids = self._find_orphans(dag)

        logger.info(
            "Built DAG: %d nodes, %d edges, root=%s, terminals=%s, orphans=%s",
            dag.node_count, dag.edge_count,
            dag.root_id, dag.terminal_ids, dag.orphan_ids,
        )
        return dag

    def enrich_content(
        self, dag: ReasoningDAG, content_map: Dict[int, str]
    ) -> ReasoningDAG:
        """Attach text content from XML blocks to DAG nodes.

        Args:
            dag: The DAG to enrich.
            content_map: Mapping from node ID to XML block text content.

        Returns:
            The same DAG instance with content fields populated.
        """
        for node_id, content in content_map.items():
            if node_id in dag.nodes:
                dag.nodes[node_id].content = content
        return dag

    @staticmethod
    def _find_root(dag: ReasoningDAG) -> Optional[int]:
        for nid, node in dag.nodes.items():
            if node.role == "problem":
                return nid
        # Fallback: node with no incoming edges
        for nid in dag.nodes:
            if not dag.reverse_adjacency.get(nid):
                return nid
        return None

    @staticmethod
    def _find_terminals(dag: ReasoningDAG) -> List[int]:
        terminals = []
        for nid, node in dag.nodes.items():
            if node.role == "summarizer":
                terminals.append(nid)
        if not terminals:
            # Fallback: nodes with no outgoing edges
            for nid in dag.nodes:
                if not dag.adjacency.get(nid):
                    terminals.append(nid)
        return sorted(terminals)

    @staticmethod
    def _find_orphans(dag: ReasoningDAG) -> List[int]:
        orphans = []
        for nid, node in dag.nodes.items():
            if node.role == "problem":
                continue
            if not dag.reverse_adjacency.get(nid):
                orphans.append(nid)
        return sorted(orphans)
