"""Tests for the dictionary-of-sets baseline, and the graph-vs-baseline comparison.

These tests make the DS&A argument concrete: the baseline's top-k ranking
cannot express a multi-step career move, while the graph can. They also
cross-check the graph's BFS against the baseline's independent scan-based
search on the real data.
"""

import random

import pytest

from src.baseline import SkillIndex
from src.graph import CareerGraph

LADDER = {
    "A": frozenset("abcd"),
    "B": frozenset("bcde"),
    "C": frozenset("cdef"),
    "D": frozenset("xyz"),
}


@pytest.fixture
def index() -> SkillIndex:
    return SkillIndex(LADDER)


def test_top_k_sorted_and_excludes_self(index):
    result = index.top_k_similar("A", 3)
    assert [code for code, _ in result] == ["B", "C", "D"]
    assert [round(s, 3) for _, s in result] == [0.6, 0.333, 0.0]
    assert all(code != "A" for code, _ in result)


def test_top_k_edge_cases(index):
    assert index.top_k_similar("A", 0) == []
    assert len(index.top_k_similar("A", 100)) == 3
    with pytest.raises(KeyError):
        index.top_k_similar("nope", 3)


def test_top_k_ties_broken_by_code():
    idx = SkillIndex({"X": frozenset("ab"), "Q": frozenset("ab"), "P": frozenset("ab")})
    assert [c for c, _ in idx.top_k_similar("X", 2)] == ["P", "Q"]


def test_baseline_cannot_express_a_career_ladder_but_graph_can(index):
    """The core DS&A argument on a tiny input.

    Under the 0.5 threshold, C is not a "similar career" for A (J = 0.33), so a
    similarity ranking treats it as out of reach. The graph shows a realistic
    two-move route A -> B -> C.
    """
    graph = CareerGraph(LADDER, threshold=0.5)
    similar_to_a = [c for c, s in index.top_k_similar("A", 10) if s >= 0.5]
    assert "C" not in similar_to_a
    assert graph.bfs_path("A", "C") == ["A", "B", "C"]


def test_path_by_scanning_matches_graph_on_ladder(index):
    assert index.path_by_scanning("A", "C", 0.5) == ["A", "B", "C"]
    assert index.path_by_scanning("A", "D", 0.5) is None
    assert index.path_by_scanning("A", "A", 0.5) == ["A"]


def test_real_data_bfs_agrees_with_independent_scan(real_occupations, real_graph, real_index):
    """Two independent implementations must agree on path length (and reachability)."""
    rng = random.Random(507)
    codes = sorted(real_occupations)
    for _ in range(15):
        a, b = rng.sample(codes, 2)
        graph_path = real_graph.bfs_path(a, b)
        scan_path = real_index.path_by_scanning(a, b, real_graph.threshold)
        assert (graph_path is None) == (scan_path is None), (a, b)
        if graph_path is not None:
            assert len(graph_path) == len(scan_path), (a, b)


def test_real_data_top_k_matches_graph_neighbors(real_graph, real_index):
    """Every top-k result above the threshold must be a graph neighbor, and vice versa."""
    code = "15-2051.00"  # Data Scientists
    above = {c for c, s in real_index.top_k_similar(code, 1000) if s >= real_graph.threshold}
    assert above == {c for c, _ in real_graph.neighbors(code)}
