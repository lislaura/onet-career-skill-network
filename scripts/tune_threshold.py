"""Compare graph settings on the real O*NET data, to justify the defaults in SPEC.md.

For each (skill set, Jaccard threshold) pair it reports the graph's size,
connectivity, and how far apart occupations are. "Multi-step" is the share of
ordered occupation pairs that are NOT directly connected but ARE reachable:
exactly the pairs a one-step similarity ranking cannot connect.

Run from the repository root:

    python -m scripts.tune_threshold
"""

from __future__ import annotations

import random
from collections import deque

from src.graph import CareerGraph
from src.loader import load_occupations

SAMPLE_SOURCES = 80  # BFS from this many random occupations to estimate distances


def hop_distribution(graph: CareerGraph, sources: list[str]) -> tuple[float, float, float, int]:
    """Return (% adjacent, % multi-step reachable, % unreachable, max hops) over sampled pairs."""
    adjacent = multi = unreachable = 0
    max_hops = 0
    for s in sources:
        dist = {s: 0}
        queue = deque([s])
        while queue:
            node = queue.popleft()
            for nxt, _ in graph.neighbors(node):
                if nxt not in dist:
                    dist[nxt] = dist[node] + 1
                    queue.append(nxt)
        for t in graph.nodes:
            if t == s:
                continue
            d = dist.get(t)
            if d is None:
                unreachable += 1
            elif d == 1:
                adjacent += 1
            else:
                multi += 1
                max_hops = max(max_hops, d)
    total = adjacent + multi + unreachable
    return 100 * adjacent / total, 100 * multi / total, 100 * unreachable / total, max_hops


def main() -> None:
    occupations, _ = load_occupations()
    rng = random.Random(507)
    sources = rng.sample(sorted(occupations), SAMPLE_SOURCES)
    print("| Skills | Threshold | Edges | Avg degree | Components | Largest | Isolated "
          "| Adjacent % | Multi-step % | Unreachable % | Max hops |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for label, category in (("all 35", None), ("transferable 25", "transferable")):
        for threshold in (0.5, 0.6, 0.7, 0.8):
            g = CareerGraph.from_occupations(occupations, threshold=threshold, category=category)
            sizes = g.component_sizes()
            isolated = sum(1 for size in sizes if size == 1)
            adj, multi, unr, max_hops = hop_distribution(g, sources)
            print(f"| {label} | {threshold} | {g.edge_count():,} | {2 * g.edge_count() / len(g.nodes):.1f} "
                  f"| {len(sizes)} | {sizes[0]} | {isolated} | {adj:.1f} | {multi:.1f} | {unr:.1f} | {max_hops} |")


if __name__ == "__main__":
    main()
