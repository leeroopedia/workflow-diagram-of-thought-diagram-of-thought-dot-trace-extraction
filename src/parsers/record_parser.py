"""
Parse typed serialization records (@node, @edge, @status) from raw DoT output.

The DoT protocol embeds three kinds of typed records in the LLM text stream:
  - @node id=<n> role={problem|proposer|critic|summarizer}
  - @edge src=<i> dst=<n> kind={use|critique|refine}
  - @status target=<i> mark={validated|invalidated}

This module extracts these records into structured Python objects.
"""

import re
import logging
from dataclasses import dataclass, field
from typing import List

logger = logging.getLogger(__name__)

# ── Typed record data classes ────────────────────────────────────────────────

VALID_ROLES = {"problem", "proposer", "critic", "summarizer"}
VALID_EDGE_KINDS = {"use", "critique", "refine"}
VALID_STATUS_MARKS = {"validated", "invalidated"}


@dataclass
class NodeRecord:
    """A reasoning step in the DoT DAG."""
    id: int
    role: str  # one of VALID_ROLES


@dataclass
class EdgeRecord:
    """A dependency between two reasoning steps."""
    src: int
    dst: int
    kind: str  # one of VALID_EDGE_KINDS


@dataclass
class StatusRecord:
    """A validation verdict on a node."""
    target: int
    mark: str  # one of VALID_STATUS_MARKS


@dataclass
class ParseResult:
    """Aggregated parse output."""
    nodes: List[NodeRecord] = field(default_factory=list)
    edges: List[EdgeRecord] = field(default_factory=list)
    statuses: List[StatusRecord] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


# ── Regex patterns ───────────────────────────────────────────────────────────

NODE_PATTERN = re.compile(r"@node\s+id=(\d+)\s+role=(\w+)")
EDGE_PATTERN = re.compile(r"@edge\s+src=(\d+)\s+dst=(\d+)\s+kind=(\w+)")
STATUS_PATTERN = re.compile(r"@status\s+target=(\d+)\s+mark=(\w+)")


class RecordParser:
    """Extract typed serialization records from raw DoT text.

    Usage::

        parser = RecordParser()
        result = parser.parse(raw_dot_output)
        print(result.nodes)   # list of NodeRecord
        print(result.edges)   # list of EdgeRecord
        print(result.statuses)  # list of StatusRecord
    """

    def __init__(self, *, strict: bool = False) -> None:
        """
        Args:
            strict: If True, raise ValueError on invalid records instead of
                    logging a warning and skipping.
        """
        self.strict = strict

    def parse(self, text: str) -> ParseResult:
        """Parse all @node, @edge, and @status records from *text*.

        Args:
            text: Raw DoT output string.

        Returns:
            A ParseResult containing all extracted records and any warnings.
        """
        result = ParseResult()
        self._parse_nodes(text, result)
        self._parse_edges(text, result)
        self._parse_statuses(text, result)
        logger.info(
            "Parsed %d nodes, %d edges, %d statuses (%d warnings)",
            len(result.nodes), len(result.edges),
            len(result.statuses), len(result.warnings),
        )
        return result

    # ── Internal helpers ─────────────────────────────────────────────────

    def _parse_nodes(self, text: str, result: ParseResult) -> None:
        for match in NODE_PATTERN.finditer(text):
            node_id = int(match.group(1))
            role = match.group(2)
            if role not in VALID_ROLES:
                msg = f"Unknown node role '{role}' for node id={node_id}"
                self._handle_warning(msg, result)
                continue
            result.nodes.append(NodeRecord(id=node_id, role=role))

    def _parse_edges(self, text: str, result: ParseResult) -> None:
        for match in EDGE_PATTERN.finditer(text):
            src = int(match.group(1))
            dst = int(match.group(2))
            kind = match.group(3)
            if kind not in VALID_EDGE_KINDS:
                msg = f"Unknown edge kind '{kind}' for edge src={src} dst={dst}"
                self._handle_warning(msg, result)
                continue
            if src >= dst:
                msg = (
                    f"Edge src={src} dst={dst} violates acyclicity constraint "
                    f"(src must be < dst)"
                )
                self._handle_warning(msg, result)
                continue
            result.edges.append(EdgeRecord(src=src, dst=dst, kind=kind))

    def _parse_statuses(self, text: str, result: ParseResult) -> None:
        for match in STATUS_PATTERN.finditer(text):
            target = int(match.group(1))
            mark = match.group(2)
            if mark not in VALID_STATUS_MARKS:
                msg = f"Unknown status mark '{mark}' for target={target}"
                self._handle_warning(msg, result)
                continue
            result.statuses.append(StatusRecord(target=target, mark=mark))

    def _handle_warning(self, msg: str, result: ParseResult) -> None:
        if self.strict:
            raise ValueError(msg)
        logger.warning(msg)
        result.warnings.append(msg)
