# SPEC: Career Skill Network

## 1. What the system claims to do

**Purpose.** It helps a student or career changer see which occupations are realistic next steps
from a given job, which skills carry over, and how to reach a distant field one step at a time.

**Inputs.**
- The O*NET 31.0 skill ratings for 910 occupations, in `data/`.
- A user choice of one or two occupations.
- Three settings:
  - which skills to compare (all 35, or only the 25 transferable skills);
  - the importance cut-off for calling a skill "important" (default 3.0 on O*NET's 1–5 scale);
  - the similarity threshold for an edge (default 0.7).

**Outputs** (four interaction modes in the Streamlit app):
1. **Explore an occupation.** Its description, field, skill ratings, number of direct moves, and how
   many occupations it can reach.
2. **Most similar careers.** The top-k occupations ranked by one-step Jaccard similarity (baseline).
3. **Career path.** The route between two occupations, chosen by one of two rules:
   - fewest moves (BFS);
   - smallest total skill gap (Dijkstra).

   For each move it lists the skills that carry over, the new skills to build, and the skills that
   stop being central. If no route exists, it says so.
4. **Insights.** Two views:
   - *Cross-field connector* occupations, whose direct moves reach the most other fields.
   - *Bridge skills*: skills over-represented in moves between fields.

**Definitions used throughout.**
- *Skill set* S(o): the skills occupation *o* rates at importance ≥ `min_importance` (default 3.0).
- *Similarity*: J(a, b) = |S(a) ∩ S(b)| / |S(a) ∪ S(b)|. If both sets are empty, J is defined as 0.
- *Edge* (a "realistic career move"): an undirected edge a–b exists **if and only if**
  J(a, b) ≥ `threshold` (default 0.7). Its weight is w = 1 − J(a, b), the *skill gap*.
- *Field*: the SOC 2018 major group, given by the first two digits of the O*NET-SOC code.

## 2. Data contract

**Source.** O*NET 31.0 Database (CSV format), U.S. Department of Labor, Employment and Training
Administration (USDOL/ETA). It comes from <https://www.onetcenter.org/database.html> and was
downloaded on 2026-12-13. It is licensed under CC BY 4.0 (see README.md for the attribution). The
three files are committed in `data/`, so no download is needed.

| File | Rows | Fields used |
|---|---|---|
| `occupation_data.csv` | 1,016 | `O*NET-SOC Code`, `Title`, `Description` |
| `transferable_skills.csv` | 45,500 | `O*NET-SOC Code`, `Element ID`, `Element Name`, `Scale ID`, `Data Value`, `Recommend Suppress` |
| `essential_skills.csv` | 18,200 | same as above |

**Cleaning and transformation** (implemented in `src/loader.py`, with one test per rule in
`tests/test_loader.py`):
1. Keep only the importance scale (`Scale ID == "IM"`, values 1–5). Drop the level scale (`LV`).
2. Skip rows with `Recommend Suppress == "Y"`. There are 0 such rows in 31.0, but the rule is
   enforced.
3. Skip skill rows whose occupation code is not in `occupation_data.csv`, and count them.
   There are 0 in 31.0.
4. Drop occupations with no ratings. 106 of the 1,016 are dropped. 77 of them are "All Other"
   catch-all codes, and the rest are occupations O*NET has not rated, e.g. Legislators.
   **910 occupations remain.**
5. Tag each skill with its category: `transferable` (25 skills) or `essential` (10 skills). The tag
   comes from the file the row was read from.
6. Reduce each occupation to its *skill set* (see Section 1).

**Assumptions** (checked at load time or by tests):
- Files are UTF-8 CSV with a header row. A byte-order mark is tolerated.
- `Data Value` for `IM` lies in [1, 5]. A value outside this range raises `ValueError`.
- Each (occupation, skill) pair has at most one `IM` row. A duplicate raises `ValueError` rather
  than being silently overwritten.
- In 31.0, every one of the 910 rated occupations rates all 35 skills, giving exactly
  910 × 35 = 31,850 ratings. `tests/test_loader.py::test_real_data_counts` pins these numbers, so a
  different data release will fail loudly instead of silently changing results.

## 3. DS&A decision

**Chosen: a weighted, undirected graph stored as an adjacency list**
(`dict[code, dict[neighbor_code, weight]]`, class `CareerGraph` in `src/graph.py`). It is built once.
Path queries use:
- **BFS** for the fewest moves;
- **Dijkstra** with a binary heap for the smallest total skill gap.

**Alternative considered: a dictionary of skill sets with no graph**
(`dict[code, frozenset[skill]]`, class `SkillIndex` in `src/baseline.py`). It answers questions by
scanning all occupations each time. This is the straightforward "find similar careers" design.

### Why the choice matters for correctness

The natural query on the dictionary is a top-k similarity ranking. It only ever looks **one step**
away, so it cannot express a multi-step career move. Two examples:

- **Small input** (`tests/test_baseline.py::test_baseline_cannot_express_a_career_ladder_but_graph_can`):
  - Skill sets: A = {a,b,c,d}, B = {b,c,d,e}, C = {c,d,e,f}.
  - Similarities: J(A,C) = 0.33, which is below the 0.5 threshold. J(A,B) = J(B,C) = 0.6.
  - The ranking treats C as out of reach from A. The graph returns the route A → B → C.
- **Real data** (`tests/test_graph.py::test_real_graph_has_multi_step_paths`):
  - Data Scientists and Mechanical Engineers have J = 0.55, below 0.7, and are not in each other's
    top 10.
  - The graph finds Data Scientists → Blockchain Engineers → Mechanical Engineers, with
    similarities 0.71 and 0.80.

How common this is on the real data (output of `python -m scripts.tune_threshold`; 80 random
source occupations × 909 targets):

| Skills          | Threshold | Edges      | Avg degree | Components | Largest | Isolated | Adjacent % | Multi-step % | Unreachable % | Max hops |
| --------------- | --------- | ---------- | ---------- | ---------- | ------- | -------- | ---------- | ------------ | ------------- | -------- |
| all 35          | 0.5       | 178,109    | 391.4      | 14         | 896     | 12       | 40.9       | 53.9         | 5.2           | 6        |
| all 35          | 0.6       | 120,403    | 264.6      | 31         | 876     | 27       | 27.9       | 64.7         | 7.4           | 8        |
| **all 35**      | **0.7**   | **69,275** | **152.3**  | **58**     | **846** | **51**   | **16.7**   | **68.1**     | **15.2**      | **10**   |
| all 35          | 0.8       | 30,417     | 66.9       | 137        | 731     | 123      | 7.5        | 56.7         | 35.7          | 15       |
| transferable 25 | 0.5       | 117,574    | 258.4      | 28         | 883     | 27       | 28.1       | 64.0         | 7.8           | 5        |
| transferable 25 | 0.6       | 72,936     | 160.3      | 36         | 849     | 27       | 18.2       | 68.1         | 13.7          | 7        |
| transferable 25 | 0.7       | 40,079     | 88.1       | 68         | 782     | 47       | 10.0       | 66.3         | 23.7          | 11       |
| transferable 25 | 0.8       | 19,529     | 42.9       | 126        | 685     | 86       | 5.0        | 53.4         | 41.6          | 18       |

With the defaults (all 35 skills, threshold 0.7):
- Only **16.7 %** of occupation pairs are one move apart.
- **68.1 %** are reachable only through two or more moves. A one-step ranking can never connect
  these pairs, and the graph can.
- Among the all-35 settings, 0.7 maximises that multi-step share, which is why it is the default.
- Lower thresholds make most jobs direct neighbours, so paths become trivial. Higher thresholds
  split the graph into many components.

**BFS and Dijkstra answer different questions.**
`tests/test_graph.py::test_dijkstra_avoids_generalist_shortcut` uses this case:
- A "generalist" job B is adjacent to both A and E, so BFS returns A → B → E (2 moves, gap 1.33).
- Dijkstra returns A → C → D → E (3 moves, gap 1.17). Each step there is a closer fit.

On real data, Personal Financial Advisors → Software Developers shows the same pattern:
- BFS: 2 moves, gap 0.53.
- Dijkstra: 3 moves, gap 0.47.

Because 1 − J (Jaccard distance) obeys the triangle inequality, a direct edge is always the
cheapest route between its endpoints (`test_direct_edge_is_always_cheapest`).

### Why the choice matters for performance

The dictionary *can* find a path if it rediscovers neighbours on the fly
(`SkillIndex.path_by_scanning`). But every visited node then needs a scan of all n occupations,
which costs O(n² · k) per query. The graph pays O(n² · k) once at build time. After that, each
query is O(V + E).

| Operation                           | Graph (chosen)                          | Dictionary of sets (alternative)     |
| ----------------------------------- | --------------------------------------- | ------------------------------------ |
| Build                               | O(n² · k): every pair compared once     | O(n · k)                             |
| Direct neighbours / similar careers | O(d log d), d = degree                  | O(n · k + n log n) (`top_k_similar`) |
| Fewest-move path                    | O(V + E) BFS                            | O(n² · k) (`path_by_scanning`)       |
| Smallest-gap path                   | O((V + E) log V) Dijkstra               | not offered                          |
| Memory                              | O(V + E) (≈ 69 k edges at the defaults) | O(n · k)                             |

Here n = V = 910 occupations, k ≤ 35 skills, E = number of edges.

Measured with `python -m scripts.benchmark` on random subsets of occupations, default settings,
on a Windows 11 laptop with Python 3.13. Absolute times vary by machine; the ratios are the point:

| n   | Graph build (ms) | Edges  | BFS on graph (ms/query) | Baseline path scan (ms/query) | Baseline top-10 (ms/query) |
| --- | ---------------- | ------ | ----------------------- | ----------------------------- | -------------------------- |
| 100 | 5                | 852    | 0.02                    | 0.9                           | 0.10                       |
| 250 | 30               | 5,461  | 0.10                    | 6.9                           | 0.25                       |
| 500 | 118              | 22,921 | 0.37                    | 14.7                          | 0.52                       |
| 910 | 368              | 69,275 | 1.31                    | 41.2                          | 0.96                       |

**Honest reading of the timings.**
- At the full 910 occupations, a BFS query on the prebuilt graph is about **30× faster** than the
  scanning search.
- The one-off build cost (≈ 0.37 s) pays for itself after about 10 path queries. The Streamlit app
  caches the graph, so in practice the build is paid once per setting.
- The bottleneck is the O(n²) pairwise build, which grows about 4× when n doubles, as the table
  shows.
- At this scale both designs are fast in absolute terms (under 50 ms). The *decisive* reason for
  the graph is correctness: it answers the multi-step question, which a ranking cannot. Speed is a
  secondary benefit.
- For direct "similar careers" queries the dictionary is simpler and fast enough, so the app uses
  the baseline for that page.

## 4. Falsification line

**If `CareerGraph.bfs_path` ever returns a path that is not a valid edge-by-edge path, or that is
longer than the shortest path found by exhaustive search over all simple paths, or if
`dijkstra_path` returns a total skill gap above that exhaustive minimum, or if any edge has Jaccard
similarity below the threshold, then the system does not meet this spec.**

These conditions are checked on 40 random graphs, over every ordered pair of nodes, by:
- `tests/test_graph.py::test_bfs_matches_bruteforce`
- `tests/test_graph.py::test_dijkstra_matches_bruteforce`
- `tests/test_graph.py::test_edge_exists_iff_similarity_meets_threshold`

They are also checked on every one of the 69,275 real edges by
`tests/test_graph.py::test_real_graph_invariants_hold_on_every_edge`.

## 5. What the system guarantees, and what it does not

**Guaranteed** (each line is backed by tests):
- Every edge satisfies J ≥ threshold, and every pair with J ≥ threshold has an edge.
- The graph is symmetric and has no self-loops.
- BFS returns a fewest-move path, and Dijkstra returns a minimum-gap path, or `None` when the
  occupations are in different components.
- Unknown occupation codes raise `KeyError` instead of returning a wrong answer.
- The loaded data matches the counts in Section 2.

**Not guaranteed (limitations):**
- **"Similar skills" is not "easy move".** The model ignores wages, education, licences
  (e.g. nursing), experience, and demand. A path is a map of skill overlap, not career advice. Some
  paths look odd for this reason, e.g. Registered Nurses → Chief Sustainability Officers →
  Financial Managers.
- **Binary skill sets lose information.** A rating of 3.0 and one of 5.0 count the same, and 2.9
  counts as absent. I tried weighted Jaccard on the raw ratings instead (transferable skills). It made
  almost every pair similar: the median similarity was 0.78, and at a 0.8 threshold 99.9 % of
  sampled pairs were within 3 moves. It could not separate fields, so I rejected it.
- **The threshold is a modelling choice.** Paths change when it changes. The app exposes it as a
  slider, and the table in Section 3 shows its effect.
- **Unreachable occupations.** At the defaults, 51 occupations are isolated and 15.2 % of pairs
  have no path at all. The app reports "no path" rather than guessing.
- **Ties.** When several shortest paths exist, BFS returns the one found first, in alphabetical
  order of codes. Other equally short paths are not shown.
- **Insights are descriptive.** "Cross-field connector" counts distinct fields among direct
  neighbours. It is not betweenness centrality, which would cost O(V · E) to compute.
- **The tests do not cover the UI's visual layout.** `tests/test_app.py` only checks that each page
  renders without errors and shows the expected path or warning.

## 6. Insight from the data

With the defaults, 60,117 of the 69,275 edges (87 %) join two *different* fields. Skill overlap
crosses SOC field boundaries far more often than the field labels suggest.

Among transferable skills, the ones most over-represented in cross-field moves are social and
teaching skills, not technical or managerial ones. Lift is the share of cross-field edges where
both ends rate the skill important, divided by the share of all occupations that rate it important:

| Skill | Lift |
|---|---|
| Instructing | 1.57 |
| Persuasion | 1.53 |
| Social Perceptiveness | 1.46 |
| Management of Personnel Resources | 0.90 (under-represented) |

The **Insights** page of the app reproduces this table for any setting.
