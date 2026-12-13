"""The straightforward alternative: a dictionary of skill sets with no graph.

``SkillIndex`` keeps only ``dict[code, frozenset[skill]]``. It answers
direct-similarity questions by scanning every occupation:

* ``top_k_similar``: rank all other occupations by Jaccard similarity.
  O(n * k + n log n) per query. This is the natural "find similar careers"
  approach, but it only ever looks one step away.
* ``path_by_scanning``: it *can* find a career path, but without stored edges
  it must rediscover every neighbor by scanning all n occupations each time it
  visits a node. That is O(n^2 * k) per query, versus O(V + E) for BFS on the
  prebuilt ``CareerGraph``.

The project keeps this module so that the DS&A comparison in SPEC.md is
measured, not just claimed (see ``scripts/benchmark.py``). The tests also use
it as an independent cross-check of ``CareerGraph.bfs_path`` on the real data.
"""

from __future__ import annotations

from collections import deque

from src.graph import jaccard
from src.models import DEFAULT_IMPORTANCE_THRESHOLD, Occupation


class SkillIndex:
    """Occupation code -> frozenset of important skills, with scan-based queries.

    Invariant: ``skill_sets`` is not modified after construction.
    """

    def __init__(self, skill_sets: dict[str, frozenset[str]]) -> None:
        self.skill_sets = {code: frozenset(skills) for code, skills in skill_sets.items()}

    @classmethod
    def from_occupations(
        cls,
        occupations: dict[str, Occupation],
        min_importance: float = DEFAULT_IMPORTANCE_THRESHOLD,
        category: str | None = None,
    ) -> "SkillIndex":
        return cls({code: occ.important_skills(min_importance, category) for code, occ in occupations.items()})

    def _check(self, code: str) -> None:
        if code not in self.skill_sets:
            raise KeyError(f"Unknown occupation code: {code!r}")

    def similarity(self, a: str, b: str) -> float:
        self._check(a)
        self._check(b)
        return jaccard(self.skill_sets[a], self.skill_sets[b])

    def top_k_similar(self, code: str, k: int = 10) -> list[tuple[str, float]]:
        """The ``k`` most similar other occupations as ``(code, similarity)``.

        Sorted by similarity (highest first), then by code. ``code`` itself is excluded.
        """
        self._check(code)
        if k <= 0:
            return []
        base = self.skill_sets[code]
        scored = [
            (other, jaccard(base, skills))
            for other, skills in self.skill_sets.items()
            if other != code
        ]
        scored.sort(key=lambda item: (-item[1], item[0]))
        return scored[:k]

    def path_by_scanning(self, start: str, goal: str, threshold: float) -> list[str] | None:
        """Fewest-move path using the same edge rule as ``CareerGraph``, with no stored graph.

        Each time a node is dequeued, every other occupation is scanned to find
        its neighbors, so one query costs O(n^2 * k).
        """
        self._check(start)
        self._check(goal)
        if start == goal:
            return [start]
        parent: dict[str, str | None] = {start: None}
        queue = deque([start])
        codes = sorted(self.skill_sets)
        while queue:
            node = queue.popleft()
            base = self.skill_sets[node]
            for other in codes:
                if other in parent or other == node:
                    continue
                if jaccard(base, self.skill_sets[other]) >= threshold:
                    parent[other] = node
                    if other == goal:
                        path = [goal]
                        while parent[path[-1]] is not None:
                            path.append(parent[path[-1]])  # type: ignore[arg-type]
                        return path[::-1]
                    queue.append(other)
        return None
