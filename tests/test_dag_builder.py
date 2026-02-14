"""Tests for the DAGBuilder."""

from src.parsers.record_parser import RecordParser
from src.graph.dag_builder import DAGBuilder


SAMPLE_TEXT = """\
@node id=1 role=problem
@node id=2 role=proposer
@node id=3 role=critic
@node id=4 role=summarizer
@edge src=1 dst=2 kind=use
@edge src=2 dst=3 kind=critique
@edge src=2 dst=4 kind=use
@status target=2 mark=validated
"""


def _build_dag():
    parser = RecordParser()
    result = parser.parse(SAMPLE_TEXT)
    builder = DAGBuilder()
    return builder.build(result)


def test_node_count():
    dag = _build_dag()
    assert dag.node_count == 4


def test_edge_count():
    dag = _build_dag()
    assert dag.edge_count == 3


def test_root_detection():
    dag = _build_dag()
    assert dag.root_id == 1


def test_terminal_detection():
    dag = _build_dag()
    assert 4 in dag.terminal_ids


def test_no_orphans():
    dag = _build_dag()
    assert dag.orphan_ids == []


def test_validated_nodes():
    dag = _build_dag()
    validated = dag.get_validated_nodes()
    assert len(validated) == 1
    assert validated[0].id == 2


def test_topological_order():
    dag = _build_dag()
    order = dag.topological_order()
    assert order == [1, 2, 3, 4]
