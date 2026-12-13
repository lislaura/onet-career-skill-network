"""The career skill graph: the core data structure of the project.

Nodes are occupations. Each occupation is reduced to the *set* of skills it
rates as important (importance >= ``min_importance``). Two occupations are
joined by an undirected edge when the Jaccard similarity of their skill sets is
at least ``threshold``::

    J(A, B) = |A ∩ B| / |A ∪ B|        edge weight w(A, B) = 1 - J(A, B)

The edge is a "realistic career move": the two jobs share most of their
important skills. A *path* is then a sequence of such moves. The graph answers
questions that a flat similarity ranking cannot:

* ``bfs_path``: the fewest career moves from one occupation to another.
* ``dijkstra_path``: the route with the least total skill gap (sum of 1 - J).
* ``skill_steps``: for each move, which skills carry over and which are new.

The graph is stored as an adjacency list (``dict[str, dict[str, float]]``),
which is built once in O(n^2 * k) time (n occupations, k skills) and then
answers each path query in O(V + E) (BFS) or O(E log V) (Dijkstra).
"""

from __future__ import annotations

import heapq
import itertools
from collections import Counter, deque
from dataclasses import dataclass

from src.models import DEFAULT_IMPORTANCE_THRESHOLD, Occupation, field_of

DEFAULT_SIMILARITY_THRESHOLD = 0.7


def jaccard(a: frozenset[str], b: frozenset[str]) -> float:
    """Jaccard similarity |a ∩ b| / |a ∪ b| of two skill sets.

    Two empty sets have similarity 0.0 by definition here, so an occupation
    with no important skills is never connected to anything.
    """
    union = len(a | b)
    if union == 0:
        return 0.0
    return len(a & b) / union


@dataclass(frozen=True)
class SkillStep:
    """One move along a career path and what it means for the worker's skills."""

    from_code: str
    to_code: str
    similarity: float
    carried_over: frozenset[str]  # important in both jobs
    to_learn: frozenset[str]      # important in the new job only
    left_behind: frozenset[str]   # important in the old job only


class CareerGraph:
    """Undirected, weighted occupation graph built from skill-set similarity.

    Attributes:
        threshold: Minimum Jaccard similarity for an edge, in (0, 1].
        skill_sets: Maps each occupation code to its frozenset of important skills.
        titles: Maps each occupation code to a display title.

    Invariants (checked by the test suite):
        * Every node in ``skill_sets`` is a key of the adjacency list, even if isolated.
        * Symmetry: ``v in adj[u]`` exactly when ``u in adj[v]``, with equal weights.
        * No self-loops.
        * An edge (u, v) exists exactly when ``jaccard(S[u], S[v]) >= threshold``.
        * Each edge weight equals ``1 - jaccard(S[u], S[v])`` and lies in [0, 1 - threshold].
    """

    def __init__(
        self,
        skill_sets: dict[str, frozenset[str]],
        threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
        titles: dict[str, str] | None = None,
    ) -> None:
        if not 0.0 < threshold <= 1.0:
            raise ValueError(f"threshold must be in (0, 1], got {threshold}")
        self.threshold = threshold
        self.skill_sets = {code: frozenset(skills) for code, skills in skill_sets.items()}
        self.titles = {code: (titles or {}).get(code, code) for code in self.skill_sets}
        self._adj: dict[str, dict[str, float]] = {code: {} for code in self.skill_sets}
        self._build()

    @classmethod
    def from_occupations(
        cls,
        occupations: dict[str, Occupation],
        threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
        min_importance: float = DEFAULT_IMPORTANCE_THRESHOLD,
        category: str | None = None,
    ) -> "CareerGraph":
        """Build the graph from loaded ``Occupation`` objects.

        Args:
            occupations: Output of ``load_occupations``.
            threshold: Minimum Jaccard similarity for an edge.
            min_importance: A skill counts as "important" at this rating or above.
            category: ``"transferable"``, ``"essential"`` or ``None`` (all skills).
        """
        skill_sets = {
            code: occ.important_skills(min_importance, category) for code, occ in occupations.items()
        }
        titles = {code: occ.title for code, occ in occupations.items()}
        return cls(skill_sets, threshold, titles)

    # ----------------------------------------------------------------- build
    def _build(self) -> None:
        """Compare every pair of occupations once: O(n^2 * k)."""
        for u, v in itertools.combinations(sorted(self.skill_sets), 2):
            sim = jaccard(self.skill_sets[u], self.skill_sets[v])
            if sim >= self.threshold:
                weight = 1.0 - sim
                self._adj[u][v] = weight
                self._adj[v][u] = weight

    # ----------------------------------------------------------- basic queries
    def _check(self, code: str) -> None:
        if code not in self._adj:
            raise KeyError(f"Unknown occupation code: {code!r}")

    @property
    def nodes(self) -> list[str]:
        """All occupation codes, sorted."""
        return sorted(self._adj)

    def edge_count(self) -> int:
        """Number of undirected edges."""
        return sum(len(nbrs) for nbrs in self._adj.values()) // 2

    def edges(self) -> list[tuple[str, str, float]]:
        """Every undirected edge once, as ``(u, v, weight)`` with ``u < v``."""
        return [(u, v, w) for u in sorted(self._adj) for v, w in self._adj[u].items() if u < v]

    def has_edge(self, u: str, v: str) -> bool:
        self._check(u)
        self._check(v)
        return v in self._adj[u]

    def weight(self, u: str, v: str) -> float:
        """Weight 1 - J of edge (u, v). Raises ``KeyError`` if there is no edge."""
        if not self.has_edge(u, v):
            raise KeyError(f"No edge between {u!r} and {v!r}")
        return self._adj[u][v]

    def degree(self, code: str) -> int:
        self._check(code)
        return len(self._adj[code])

    def similarity(self, u: str, v: str) -> float:
        """Jaccard similarity of two occupations' skill sets (edge or not)."""
        self._check(u)
        self._check(v)
        return jaccard(self.skill_sets[u], self.skill_sets[v])

    def neighbors(self, code: str) -> list[tuple[str, float]]:
        """Directly connected occupations as ``(code, similarity)``.

        Sorted by similarity (highest first), then by code, so results are deterministic.
        """
        self._check(code)
        return sorted(
            ((v, 1.0 - w) for v, w in self._adj[code].items()),
            key=lambda item: (-item[1], item[0]),
        )

    # ----------------------------------------------------------- path queries
    def bfs_path(self, start: str, goal: str) -> list[str] | None:
        """A path with the fewest edges from ``start`` to ``goal``.

        Returns:
            The list of codes from ``start`` to ``goal`` (``[start]`` if they are
            equal), or ``None`` if ``goal`` is unreachable.

        Complexity: O(V + E).
        """
        self._check(start)
        self._check(goal)
        if start == goal:
            return [start]
        parent: dict[str, str | None] = {start: None}
        queue = deque([start])
        while queue:
            node = queue.popleft()
            for nxt in sorted(self._adj[node]):
                if nxt in parent:
                    continue
                parent[nxt] = node
                if nxt == goal:
                    return self._unwind(parent, goal)
                queue.append(nxt)
        return None

    def dijkstra_path(self, start: str, goal: str) -> tuple[list[str], float] | None:
        """The path with the least total skill gap, sum of (1 - J), from ``start`` to ``goal``.

        Returns:
            ``(path, total_weight)``, ``([start], 0.0)`` if they are equal, or
            ``None`` if ``goal`` is unreachable.

        Complexity: O(E log V) with a binary heap.
        """
        self._check(start)
        self._check(goal)
        dist: dict[str, float] = {start: 0.0}
        parent: dict[str, str | None] = {start: None}
        done: set[str] = set()
        heap: list[tuple[float, str]] = [(0.0, start)]
        while heap:
            d, node = heapq.heappop(heap)
            if node in done:
                continue
            if node == goal:
                return self._unwind(parent, goal), d
            done.add(node)
            for nxt, w in self._adj[node].items():
                nd = d + w
                if nxt not in dist or nd < dist[nxt]:
                    dist[nxt] = nd
                    parent[nxt] = node
                    heapq.heappush(heap, (nd, nxt))
        return None

    @staticmethod
    def _unwind(parent: dict[str, str | None], goal: str) -> list[str]:
        path = [goal]
        while parent[path[-1]] is not None:
            path.append(parent[path[-1]])  # type: ignore[arg-type]
        return path[::-1]

    def path_weight(self, path: list[str]) -> float:
        """Total weight of a path. Raises ``KeyError`` if two consecutive codes are not adjacent."""
        return sum(self.weight(u, v) for u, v in zip(path, path[1:]))

    def skill_steps(self, path: list[str]) -> list[SkillStep]:
        """For each move along ``path``, which skills carry over, which are new, which are dropped."""
        steps = []
        for u, v in zip(path, path[1:]):
            a, b = self.skill_sets[u], self.skill_sets[v]
            steps.append(SkillStep(u, v, jaccard(a, b), a & b, b - a, a - b))
        return steps

    # ------------------------------------------------------- whole-graph views
    def component_of(self, code: str) -> set[str]:
        """All occupations reachable from ``code`` (including itself)."""
        self._check(code)
        seen = {code}
        stack = [code]
        while stack:
            for nxt in self._adj[stack.pop()]:
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        return seen

    def component_sizes(self) -> list[int]:
        """Sizes of all connected components, largest first."""
        seen: set[str] = set()
        sizes = []
        for code in self.nodes:
            if code not in seen:
                comp = self.component_of(code)
                seen |= comp
                sizes.append(len(comp))
        return sorted(sizes, reverse=True)

    def cross_field_connectors(self, k: int = 10) -> list[tuple[str, int, int]]:
        """Occupations whose neighbors span the most *other* fields (SOC major groups).

        Returns:
            Up to ``k`` tuples ``(code, other_fields, degree)``, ranked by number
            of other fields, then degree, then code.
        """
        ranked = []
        for code in self.nodes:
            own = field_of(code)
            fields = {field_of(v) for v in self._adj[code]} - {own}
            ranked.append((code, len(fields), len(self._adj[code])))
        ranked.sort(key=lambda item: (-item[1], -item[2], item[0]))
        return ranked[:k]

    def cross_field_skill_counts(self) -> tuple[Counter, int]:
        """How often each skill is shared across edges that join two *different* fields.

        Returns:
            ``(counter, cross_field_edges)``: the counter maps skill name to the
            number of cross-field edges whose endpoints both rate it as important.
        """
        counter: Counter = Counter()
        cross = 0
        for u, v, _ in self.edges():
            if field_of(u) != field_of(v):
                cross += 1
                counter.update(self.skill_sets[u] & self.skill_sets[v])
        return counter, cross
