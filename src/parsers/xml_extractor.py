"""
Extract role-tagged XML blocks (<proposer>, <critic>, <summarizer>, <problem>)
and associate their text content with the corresponding @node records.
"""

import re
import logging
from dataclasses import dataclass
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

ROLE_TAG_PATTERN = re.compile(
    r"<(problem|proposer|critic|summarizer)>(.*?)(?:</\1>|(?=<(?:problem|proposer|critic|summarizer)>))",
    re.DOTALL,
)

NODE_ID_PATTERN = re.compile(r"@node\s+id=(\d+)")


@dataclass
class XMLBlock:
    """A role-tagged block from DoT output."""
    role: str
    content: str
    node_id: Optional[int] = None


class XMLBlockExtractor:
    """Extract XML role blocks and link them to node IDs.

    Usage::

        extractor = XMLBlockExtractor()
        blocks = extractor.extract(raw_output)
        for block in blocks:
            print(block.role, block.node_id, block.content[:80])
    """

    def extract(self, text: str) -> List[XMLBlock]:
        """Extract all role-tagged blocks from *text*.

        Args:
            text: Raw DoT output string.

        Returns:
            Ordered list of XMLBlock instances.
        """
        blocks: List[XMLBlock] = []
        for match in ROLE_TAG_PATTERN.finditer(text):
            role = match.group(1)
            content = match.group(2).strip()
            node_id = self._find_node_id(content)
            blocks.append(XMLBlock(role=role, content=content, node_id=node_id))
        logger.info("Extracted %d XML blocks", len(blocks))
        return blocks

    def build_content_map(self, text: str) -> Dict[int, str]:
        """Return a mapping from node ID to the text content of its XML block.

        Args:
            text: Raw DoT output string.

        Returns:
            Dict mapping node IDs to their block content.
        """
        blocks = self.extract(text)
        content_map: Dict[int, str] = {}
        for block in blocks:
            if block.node_id is not None:
                content_map[block.node_id] = block.content
        return content_map

    @staticmethod
    def _find_node_id(content: str) -> Optional[int]:
        match = NODE_ID_PATTERN.search(content)
        if match:
            return int(match.group(1))
        return None
