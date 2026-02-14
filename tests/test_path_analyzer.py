"""Tests for the PathAnalyzer."""

from src.parsers.record_parser import RecordParser
from src.graph.dag_builder import DAGBuilder
from src.analysis.path_analyzer import PathAnalyzer


BRANCHING_TEXT = """\
@node id=1 role=problem
@node id=2 role=proposer
@node id=3 role=critic
@node id=4 role=proposer
@node id=5 role=critic
@node id=6 role=proposer
@node id=7 role=critic
@node id=8 role=summarizer
@edge src=1 dst=2 kind=use
@edge src=2 dst=3 kind=critique
@edge src=1 dst=4 kind=use
@edge src=4 dst=5 kind=critique
@edge src=4 dst=6 kind=refine
@edge src=6 dst=7 kind=critique
@edge src=2 dst=8 kind=use
@edge src=6 dst=8 kind=use
@status target=2 mark=validated
@status target=4 mark=invalidated
@status target=6 mark=validated
"""


def _build_and_analyze():
    parser = RecordParser()
    result = parser.parse(BRANCHING_TEXT)
    dag = DAGBuilder().build(result)
    analysis = PathAnalyzer().analyze(dag)
    return dag, analysis


def test_total_nodes():
    _, analysis = _build_and_analyze()
    assert analysis.total_nodes == 8


def test_validated_count():
    _, analysis = _build_and_analyze()
    assert analysis.validated_count == 2


def test_invalidated_count():
    _, analysis = _build_and_analyze()
    assert analysis.invalidated_count == 1


def test_critical_path_exists():
    _, analysis = _build_and_analyze()
    assert len(analysis.critical_path) > 0
    assert analysis.critical_path[0] == 1
    assert analysis.critical_path[-1] == 8


def test_branching_points():
    _, analysis = _build_and_analyze()
    assert 1 in analysis.branching_points  # root branches to nodes 2 and 4


def test_critique_effectiveness():
    _, analysis = _build_and_analyze()
    # 1 invalidated out of 3 marked = 1/3 ≈ 0.333
    assert abs(analysis.critique_effectiveness - 1 / 3) < 0.01
