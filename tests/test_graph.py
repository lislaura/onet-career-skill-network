"""Tests for CareerGraph: edge invariants, BFS, Dijkstra, and the falsification checks.

The two most important tests are ``test_bfs_matches_bruteforce`` and
``test_dijkstra_matches_bruteforce``. They compare the graph's answers with an
exhaustive search over *every* simple path on many small random graphs. They
are the checks named in the SPEC.md falsification line.
"""

import itertools
import math
import random

import pytest

from src.graph import CareerGraph, jaccard


# --------------------------------------------------------------- helpers
def all_simple_paths(graph: CareerGraph, start: str, goal: str):
    """Exhaustive DFS over every simple path. Exponential, but only used on tiny graphs."""
    if start == goal:
        yield [start]
        return
    stack = [(start, [start])]
    while stack:
        node, path = stack.pop()
        for nxt, _ in graph.neighbors(node):
            if nxt in path:
                continue
            if nxt == goal:
                yield path + [nxt]
            else:
                stack.append((nxt, path + [nxt]))


def random_graph(seed: int, n: int = 7) -> CareerGraph:
    rng = random.Random(seed)
    universe = list("abcdefghij")
    sets = {f"N{i}": frozenset(rng.sample(universe, rng.randint(1, 6))) for i in range(n)}
    return CareerGraph(sets, threshold=rng.choice([0.25, 0.3, 0.4, 0.5]))


RANDOM_SEEDS = range(40)


# --------------------------------------------------------------- fixtures
@pytest.fixture
def ladder() -> CareerGraph:
    """A and C share 2/6 skills (no edge), but both are close to B, so A-B-C is a path.

    D shares nothing with anyone and is isolated.
    """
    sets = {
        "A": frozenset("abcd"),
        "B": frozenset("bcde"),
        "C": frozenset("cdef"),
        "D": frozenset("xyz"),
    }
    return CareerGraph(sets, threshold=0.5)


@pytest.fixture
def generalist_trap() -> CareerGraph:
    """Fewest moves and least skill gap disagree.

    B is a "generalist" job adjacent to both A and E, so BFS finds A-B-E (2 moves,
    total gap 2/3 + 2/3 = 1.333). The 3-move route A-C-D-E has total gap
    1/3 + 1/2 + 1/3 = 1.167, so Dijkstra must take it instead.
    """
    sets = {
        "A": frozenset("ef"),
        "B": frozenset("adefgh"),
        "C": frozenset("efg"),
        "D": frozenset("egh"),
        "E": frozenset("gh"),
    }
    return CareerGraph(sets, threshold=0.3)


# --------------------------------------------------------------- jaccard
def test_jaccard_values():
    assert jaccard(frozenset("abcd"), frozenset("bcde")) == pytest.approx(3 / 5)
    assert jaccard(frozenset("ab"), frozenset("ab")) == 1.0
    assert jaccard(frozenset("ab"), frozenset("cd")) == 0.0


def test_jaccard_of_two_empty_sets_is_zero():
    assert jaccard(frozenset(), frozenset()) == 0.0


# --------------------------------------------------------------- construction
@pytest.mark.parametrize("bad", [0, -0.1, 1.01])
def test_threshold_must_be_in_unit_interval(bad):
    with pytest.raises(ValueError):
        CareerGraph({"A": frozenset("a")}, threshold=bad)


def test_isolated_and_empty_nodes_are_still_nodes():
    g = CareerGraph({"A": frozenset("ab"), "B": frozenset("ab"), "E": frozenset()}, threshold=0.5)
    assert g.nodes == ["A", "B", "E"]
    assert g.degree("E") == 0
    # Two empty skill sets must not be connected, even though they are "identical".
    g2 = CareerGraph({"X": frozenset(), "Y": frozenset()}, threshold=0.5)
    assert g2.edge_count() == 0


# --------------------------------------------------------------- edge invariants
@pytest.mark.parametrize("seed", RANDOM_SEEDS)
def test_edge_exists_iff_similarity_meets_threshold(seed):
    g = random_graph(seed)
    for u, v in itertools.combinations(g.nodes, 2):
        sim = jaccard(g.skill_sets[u], g.skill_sets[v])
        assert g.has_edge(u, v) == (sim >= g.threshold), (u, v, sim)
        if g.has_edge(u, v):
            assert g.weight(u, v) == pytest.approx(1 - sim)
            assert 0.0 <= g.weight(u, v) <= 1 - g.threshold + 1e-12


def test_threshold_boundary_is_inclusive(ladder):
    # J(A, B) = 3/5 = 0.6. An edge at threshold 0.6 must exist; at 0.61 it must not.
    assert CareerGraph(ladder.skill_sets, threshold=0.6).has_edge("A", "B")
    assert not CareerGraph(ladder.skill_sets, threshold=0.61).has_edge("A", "B")


@pytest.mark.parametrize("seed", RANDOM_SEEDS)
def test_graph_is_symmetric_without_self_loops(seed):
    g = random_graph(seed)
    for u in g.nodes:
        assert not g.has_edge(u, u)
        for v, sim in g.neighbors(u):
            assert g.has_edge(v, u)
            assert g.weight(u, v) == g.weight(v, u)


def test_edge_count_matches_edge_list(ladder):
    assert ladder.edge_count() == len(ladder.edges()) == 2


def test_neighbors_sorted_by_similarity_then_code():
    # J(X,P) = J(X,Q) = 3/4 (a tie), J(X,S) = 4/5, J(X,R) = 2/4.
    sets = {
        "X": frozenset("abcd"),
        "Q": frozenset("abd"),
        "P": frozenset("abc"),
        "S": frozenset("abcde"),
        "R": frozenset("ab"),
    }
    g = CareerGraph(sets, threshold=0.4)
    sims = [s for _, s in g.neighbors("X")]
    assert sims == sorted(sims, reverse=True)
    assert [c for c, _ in g.neighbors("X")] == ["S", "P", "Q", "R"]  # P/Q tie -> by code


# --------------------------------------------------------------- BFS
def test_bfs_finds_two_step_ladder(ladder):
    assert not ladder.has_edge("A", "C")
    assert ladder.bfs_path("A", "C") == ["A", "B", "C"]


def test_bfs_same_node(ladder):
    assert ladder.bfs_path("A", "A") == ["A"]


def test_bfs_unreachable_returns_none(ladder):
    assert ladder.bfs_path("A", "D") is None


def test_unknown_code_raises_key_error(ladder):
    with pytest.raises(KeyError):
        ladder.bfs_path("A", "nope")
    with pytest.raises(KeyError):
        ladder.dijkstra_path("nope", "A")


@pytest.mark.parametrize("seed", RANDOM_SEEDS)
def test_bfs_matches_bruteforce(seed):
    """FALSIFICATION CHECK: BFS must return a valid path that is as short as the shortest of ALL paths."""
    g = random_graph(seed)
    for start, goal in itertools.product(g.nodes, repeat=2):
        paths = list(all_simple_paths(g, start, goal))
        result = g.bfs_path(start, goal)
        if not paths:
            assert result is None, (start, goal)
            continue
        assert result is not None, (start, goal)
        assert result[0] == start and result[-1] == goal
        assert all(g.has_edge(u, v) for u, v in zip(result, result[1:]))
        assert len(result) == min(len(p) for p in paths), (start, goal, result)


# --------------------------------------------------------------- Dijkstra
def test_dijkstra_avoids_generalist_shortcut(generalist_trap):
    g = generalist_trap
    assert g.bfs_path("A", "E") == ["A", "B", "E"]
    path, cost = g.dijkstra_path("A", "E")
    assert path == ["A", "C", "D", "E"]
    assert cost == pytest.approx(1 / 3 + 1 / 2 + 1 / 3)
    assert cost < g.path_weight(["A", "B", "E"])


def test_dijkstra_same_node_and_unreachable(ladder):
    assert ladder.dijkstra_path("B", "B") == (["B"], 0.0)
    assert ladder.dijkstra_path("A", "D") is None


@pytest.mark.parametrize("seed", RANDOM_SEEDS)
def test_dijkstra_matches_bruteforce(seed):
    """FALSIFICATION CHECK: Dijkstra's total weight must equal the minimum over ALL paths."""
    g = random_graph(seed)
    for start, goal in itertools.product(g.nodes, repeat=2):
        paths = list(all_simple_paths(g, start, goal))
        result = g.dijkstra_path(start, goal)
        if not paths:
            assert result is None
            continue
        path, cost = result
        assert path[0] == start and path[-1] == goal
        assert cost == pytest.approx(g.path_weight(path))
        assert cost == pytest.approx(min(g.path_weight(p) for p in paths))


@pytest.mark.parametrize("seed", RANDOM_SEEDS)
def test_direct_edge_is_always_cheapest(seed):
    """1 - Jaccard is a metric, so no detour can beat a direct edge (triangle inequality)."""
    g = random_graph(seed)
    for u, v, w in g.edges():
        _, cost = g.dijkstra_path(u, v)
        assert cost == pytest.approx(w)


# --------------------------------------------------------------- skill steps / components
def test_skill_steps_partition_the_skills(ladder):
    steps = ladder.skill_steps(["A", "B", "C"])
    assert len(steps) == 2
    first = steps[0]
    assert first.carried_over == frozenset("bcd")
    assert first.to_learn == frozenset("e")
    assert first.left_behind == frozenset("a")
    assert first.similarity == pytest.approx(0.6)


def test_path_weight_rejects_non_adjacent_steps(ladder):
    with pytest.raises(KeyError):
        ladder.path_weight(["A", "C"])


def test_components(ladder):
    assert ladder.component_of("A") == {"A", "B", "C"}
    assert ladder.component_sizes() == [3, 1]


def test_cross_field_connectors_counts_other_fields_only():
    # Codes starting 15 = Computer and Mathematical, 13 = Business, 17 = Engineering.
    sets = {
        "15-0001.00": frozenset("abc"),
        "15-0002.00": frozenset("abc"),
        "13-0001.00": frozenset("abc"),
        "17-0001.00": frozenset("abc"),
    }
    g = CareerGraph(sets, threshold=0.5)
    top = dict((code, fields) for code, fields, _ in g.cross_field_connectors(10))
    assert top["15-0001.00"] == 2   # 13 and 17; its 15 neighbor does not count
    assert top["13-0001.00"] == 2   # 15 and 17
    counter, cross_edges = g.cross_field_skill_counts()
    assert cross_edges == 5          # 6 edges in K4, minus the one 15-15 edge
    assert counter["a"] == 5


# --------------------------------------------------------------- real data
def test_real_graph_invariants_hold_on_every_edge(real_graph):
    g = real_graph
    assert g.edge_count() > 0
    for u, v, w in g.edges():
        sim = jaccard(g.skill_sets[u], g.skill_sets[v])
        assert sim >= g.threshold
        assert math.isclose(w, 1 - sim)
        assert g.has_edge(v, u)


def test_real_graph_has_multi_step_paths(real_graph):
    """Data Scientists and Mechanical Engineers are not adjacent, but a path exists."""
    g = real_graph
    a, b = "15-2051.00", "17-2141.00"
    assert not g.has_edge(a, b)
    path = g.bfs_path(a, b)
    assert path is not None and len(path) >= 3
