# Career Skill Network

SI 507 capstone. This is a career-skill network built from U.S. Department of Labor O*NET data. It
finds transferable skills and multi-step career transitions between occupations, using a
Jaccard-similarity graph with BFS and Dijkstra. The graph is compared against a dictionary-of-sets
baseline.

- **What it does, and what it guarantees:** [SPEC.md](SPEC.md)
- **How AI was used to build it:** [AI_LOG.md](AI_LOG.md)

## Quick start

You need Python 3.10 or newer. Run every command from the repository root, the folder that
contains this README.

### 1. Install

**Windows (Command Prompt)**
```
python -m venv .venv
.venv\Scripts\activate.bat
pip install -r requirements.txt
```

**Windows (PowerShell)**
```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux**
```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Get the data

Nothing to do. The three O*NET 31.0 CSV files the project needs are already in `data/`.
To check that they load:
```
python -m src.loader
```
Expected output starts with:
```
Occupations in occupation_data.csv: 1016
...
Occupations loaded: 910
Distinct skills: 35
```

If you ever need to re-download them:
1. Go to <https://www.onetcenter.org/database.html>.
2. Choose **Excel, CSV, JSON**, then **CSV**.
3. Download *Occupation Titles* (`occupation_data.csv`), *Essential Skills*
   (`essential_skills.csv`) and *Transferable Skills* (`transferable_skills.csv`).
4. Put them in `data/`.

### 3. Run the tests
```
pytest
```
All tests should pass. This takes a few seconds, because some tests load the real data and run
the Streamlit app headlessly.

### 4. Start the interface
```
streamlit run app.py
```
Your browser should open at <http://localhost:8501>. Use the sidebar to switch between the four
pages and to change the graph settings.

## The four ways to explore the data

| Page | What it shows | Uses |
|---|---|---|
| Explore an occupation | Description, field, skill ratings, and how many occupations it connects to | `Occupation` |
| Most similar careers | The top-k occupations by one-step Jaccard similarity | `SkillIndex` (baseline) |
| Career path | The fewest-move (BFS) or smallest-gap (Dijkstra) route between two occupations, and the skills gained or lost at each move | `CareerGraph` |
| Insights | Cross-field "connector" occupations, and the skills over-represented in moves between fields | `CareerGraph` |

## Optional analysis scripts

These scripts produce the tables in SPEC.md, Section 3:
```
python -m scripts.tune_threshold
python -m scripts.benchmark
```

## Project layout

```
app.py                  Streamlit interface
src/models.py           Skill and Occupation classes (domain model, invariants)
src/loader.py           Reads the O*NET CSV files and applies the data contract
src/graph.py            CareerGraph: Jaccard edges, BFS, Dijkstra, insights
src/baseline.py         SkillIndex: dictionary-of-sets alternative (top-k, scan-based path)
scripts/                Threshold tuning and timing scripts
tests/                  pytest suite
data/                   O*NET 31.0 CSV files
SPEC.md                 System contract
AI_LOG.md               AI build log
```

## Data source and license

This project includes information from the O*NET 31.0 Database by the U.S. Department of Labor,
Employment and Training Administration (USDOL/ETA). Used under the
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) license. O*NET® is a trademark of
USDOL/ETA. The author of this repository has modified all or some of this information: the data is
filtered and turned into skill sets and similarity scores, as described in SPEC.md, Section 2.
USDOL/ETA has not approved, endorsed, or tested these modifications.

Source: <https://www.onetcenter.org/database.html>, downloaded 2026-12-13.
