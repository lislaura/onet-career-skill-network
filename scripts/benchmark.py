"""Time the chosen structure (prebuilt graph) against the baseline (dict of sets).

For random subsets of n occupations it measures:

* graph build time (one-off, O(n^2 * k)),
* average BFS path query on the prebuilt graph (O(V + E)),
* average path query on the baseline, which rescans every occupation for each
  visited node (O(n^2 * k) per query),
* average top-k similarity query on the baseline (O(n * k + n log n)).

Run from the repository root:

    python -m scripts.benchmark
"""

from __future__ import annotations

import random
import time

from src.baseline import SkillIndex
from src.graph import CareerGraph
from src.loader import load_occupations

SIZES = (100, 250, 500, 910)
PATH_QUERIES = 30
SCAN_QUERIES = 10


def _avg_ms(fn, pairs) -> float:
    start = time.perf_counter()
    for a, b in pairs:
        fn(a, b)
    return 1000 * (time.perf_counter() - start) / len(pairs)


def main() -> None:
    occupations, _ = load_occupations()
    all_codes = sorted(occupations)
    rng = random.Random(507)
    print("| n | Graph build (ms) | Edges | BFS on graph (ms/query) "
          "| Baseline path scan (ms/query) | Baseline top-10 (ms/query) |")
    print("|---|---|---|---|---|---|")
    for n in SIZES:
        codes = rng.sample(all_codes, n) if n < len(all_codes) else all_codes
        subset = {c: occupations[c] for c in codes}

        start = time.perf_counter()
        graph = CareerGraph.from_occupations(subset)
        build_ms = 1000 * (time.perf_counter() - start)
        index = SkillIndex.from_occupations(subset)

        pairs = [tuple(rng.sample(codes, 2)) for _ in range(PATH_QUERIES)]
        bfs_ms = _avg_ms(graph.bfs_path, pairs)
        scan_ms = _avg_ms(lambda a, b: index.path_by_scanning(a, b, graph.threshold), pairs[:SCAN_QUERIES])
        topk_ms = _avg_ms(lambda a, _b: index.top_k_similar(a, 10), pairs)
        print(f"| {n} | {build_ms:.0f} | {graph.edge_count():,} | {bfs_ms:.2f} | {scan_ms:.1f} | {topk_ms:.2f} |")


if __name__ == "__main__":
    main()
