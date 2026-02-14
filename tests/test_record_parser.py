"""Tests for the RecordParser."""

import pytest
from src.parsers.record_parser import RecordParser


SAMPLE_TEXT = """\
<problem>
Solve for x: 2x + 3 = 7
@node id=1 role=problem
</problem>

<proposer>
Subtract 3 from both sides: 2x = 4
@node id=2 role=proposer
@edge src=1 dst=2 kind=use
</proposer>

<critic>
The subtraction is correct: 7 - 3 = 4.
@node id=3 role=critic
@edge src=2 dst=3 kind=critique
@status target=2 mark=validated
</critic>

<summarizer>
x = 2
@node id=4 role=summarizer
@edge src=2 dst=4 kind=use
</summarizer>
"""


def test_parse_nodes():
    parser = RecordParser()
    result = parser.parse(SAMPLE_TEXT)
    assert len(result.nodes) == 4
    assert result.nodes[0].id == 1
    assert result.nodes[0].role == "problem"
    assert result.nodes[3].role == "summarizer"


def test_parse_edges():
    parser = RecordParser()
    result = parser.parse(SAMPLE_TEXT)
    assert len(result.edges) == 3
    assert result.edges[0].src == 1
    assert result.edges[0].dst == 2
    assert result.edges[0].kind == "use"


def test_parse_statuses():
    parser = RecordParser()
    result = parser.parse(SAMPLE_TEXT)
    assert len(result.statuses) == 1
    assert result.statuses[0].target == 2
    assert result.statuses[0].mark == "validated"


def test_acyclicity_violation_skipped():
    bad_text = "@edge src=5 dst=3 kind=use\n@node id=3 role=proposer\n@node id=5 role=critic"
    parser = RecordParser(strict=False)
    result = parser.parse(bad_text)
    assert len(result.edges) == 0
    assert len(result.warnings) == 1


def test_acyclicity_violation_strict():
    bad_text = "@edge src=5 dst=3 kind=use"
    parser = RecordParser(strict=True)
    with pytest.raises(ValueError, match="acyclicity"):
        parser.parse(bad_text)


def test_unknown_role_skipped():
    text = "@node id=1 role=unknown_role"
    parser = RecordParser()
    result = parser.parse(text)
    assert len(result.nodes) == 0
    assert len(result.warnings) == 1


def test_no_warnings_on_valid_input():
    parser = RecordParser()
    result = parser.parse(SAMPLE_TEXT)
    assert result.warnings == []
