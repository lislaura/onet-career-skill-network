## 2026-12-08: Proposal and check-in (Claude)

**Asked:** I gave Claude my pre-proposal and the capstone specification. I asked it to draft the combined proposal and check-in, first in HTML and then in LaTeX, and to lay out a step-by-step build plan.

**Kept:**
- The three-part structure (Direction, Progress, Confirmation).
- Framing the DS&A decision as a Jaccard-similarity graph with BFS/Dijkstra, compared with a dictionary-of-sets baseline.

**Changed:**
- I filled in my real repository link and set the target grade myself.
- I wrote up and polished the content in the frame that Claude gave.
---

## 2026-12-13: Environment, data, domain classes and loader (Claude)

**Asked:**
- Write `src/models.py` (`Skill`, `Occupation`) and `src/loader.py`.

**Kept:**
- The `Occupation` class with invariants in its docstring (importance in [1, 5], no duplicate
  ratings). `important_skills()` returns a frozenset, which the graph will use for Jaccard
  similarity.
- The loader's cleaning rules: keep only the `IM` scale, skip suppressed rows, skip orphan rows, drop occupations without ratings. Also the `LoadReport` that counts what was skipped.

**Changed:**
- I replaced the frozen `requirements.txt` with three direct dependencies, so the graders can install them.
- O*NET 31.0 no longer ships a text format, and the old `Skills` file is now split into
  `transferable_skills.csv` (25 skills) and `essential_skills.csv` (10 skills). So the plan changed from tab-separated `Skills.txt` to comma-separated CSV files.

**How I checked it:**
- I ran `python -m src.loader` on the real data. It loads 910 occupations × 35 skills =
  31,850 importance ratings.
- 106 of the 1,016 occupations have no skill ratings and are dropped.
- I checked that an out-of-range or duplicate rating raises `ValueError`.

---

## 2026-12-13: First tests (Claude)

**Asked:** Write the first pytest tests for `models.py` and `loader.py`.

**Kept:**
- Tests on tiny hand-made CSV files that pin down each cleaning rule: LV rows ignored, suppressed rows skipped, orphans counted, unrated occupations dropped.
- Tests for the class invariants and for the real-data counts.

---

## 2026-12-13: Graph, baseline, tests, scripts, Streamlit app, SPEC and README (Claude)

**Asked:** Write `CareerGraph` (Jaccard edges, BFS, Dijkstra), the dictionary-of-sets baseline, graph tests, the tuning and timing scripts, the Streamlit app, SPEC.md and README.md.

**Kept:**
- The adjacency-list graph with BFS and Dijkstra, and the `SkillIndex` baseline. The baseline has both a top-k ranking and a scan-based path search, so the performance comparison is measured rather than claimed.
- The brute-force oracle tests: every simple path on 40 random small graphs.
- The "generalist trap" example, where BFS and Dijkstra disagree.
- The four-page Streamlit app.

**Changed, and why:**
- **Similarity measure.** I tried weighted Jaccard on the raw 1–5 ratings first. On the real data it made almost all pairs similar: 99.9 % of pairs were within 3 moves. So I kept binary skill sets whose importance ≥ 3.0, as planned in the proposal.
- **Default threshold.** Chosen from data, not guessed. `scripts/tune_threshold.py` shows that 0.7 with all 35 skills maximises the share of pairs reachable only through multi-step paths (68%).
- **The first Dijkstra counterexample search found nothing.** The reason is that 1 − Jaccard is a metric, so a direct edge is never beaten by a two-step detour. That became its own property test (`test_direct_edge_is_always_cheapest`), and the counterexample search moved to 2-move vs 3-move paths.
- **A wrong test.** One generated test, `test_neighbors_sorted_by_similarity_then_code`, had wrong expected values: it assumed a tie that was not a tie (4/5 ≠ 3/4). The code was right. I fixed the test data so that it really contains a tie.
- **Insights page.** The first version showed a bar chart of bridge skills in alphabetical order,
  dominated by essential skills like Reading that every job needs. I changed it to a sortable table with **lift** (cross-field share ÷ overall share) and transferable skills only by default. That is what surfaced the finding that social and teaching skills carry across fields most.
- Replaced the deprecated `use_container_width` with `width="stretch"`. Tightened a weak app test that accepted either a warning or a success.
- Checked SPEC.md against the data before keeping it. I corrected the Python version, and the claim about dropped occupations now gives the exact count (77 of 106 are "All Other").

**How I checked it:**
- The full `pytest` suite passes.
- I injected 7 plausible graph bugs one at a time, and each made at least one test fail:
  - BFS replaced by DFS;
  - Dijkstra ignoring weights;
  - Dijkstra returning when the goal is first discovered;
  - `>` instead of `>=` for the threshold;
  - no empty-set guard;
  - empty sets treated as identical;
  - edges stored in one direction only.

  This is in addition to the 4 loader and model bugs from the previous session.
- I ran the app in a browser and clicked through all four pages.
