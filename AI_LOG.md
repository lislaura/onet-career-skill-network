# AI_LOG

Build log of every session in which I used an LLM on this project.
Each entry records the date, what I asked the model to do, what I kept, what I changed, and why.

---

## 2026-12-08: Proposal and check-in (Claude)

**Asked:** I gave Claude my pre-proposal and the capstone specification. I asked it to draft the
combined proposal and check-in, first in HTML and then in LaTeX, and to lay out a step-by-step
build plan.

**Kept:**
- The three-part structure (Direction, Progress, Confirmation).
- Framing the DS&A decision as a Jaccard-similarity graph with BFS/Dijkstra, compared with a
  dictionary-of-sets baseline.

**Changed:**
- I filled in my real repository link and set the target grade myself.
- I removed the section rules and the box around the confirmation statement.
- I split a long sentence in the Progress section into shorter ones.

**Why:** The repository link and the grade target are my decisions. The layout and wording changes
made the page easier to read.

---

## 2026-12-13: Environment, data, domain classes and loader (Claude)

**Asked:**
- Help fixing my environment setup. My virtual environment was not activated in cmd, so
  `pip freeze` dumped my whole Anaconda environment into `requirements.txt`.
- Which O*NET 31.0 files to download.
- Write `src/models.py` (`Skill`, `Occupation`) and `src/loader.py`.

**Kept:**
- The `Occupation` class with invariants in its docstring (importance in [1, 5], no duplicate
  ratings). `important_skills()` returns a frozenset, which the graph will use for Jaccard
  similarity.
- The loader's cleaning rules: keep only the `IM` scale, skip suppressed rows, skip orphan rows,
  drop occupations without ratings. Also the `LoadReport` that counts what was skipped.

**Changed:**
- I replaced the frozen `requirements.txt` with three direct dependencies, so the graders can
  install them.
- O*NET 31.0 no longer ships a text format, and the old `Skills` file is now split into
  `transferable_skills.csv` (25 skills) and `essential_skills.csv` (10 skills). So the plan changed
  from tab-separated `Skills.txt` to comma-separated CSV files.

**Why / how I checked it:**
- I ran `python -m src.loader` on the real data. It loads 910 occupations × 35 skills =
  31,850 importance ratings.
- 106 of the 1,016 occupations have no skill ratings and are dropped.
- I checked that an out-of-range or duplicate rating raises `ValueError`.

---

## 2026-12-13: AI_LOG and first tests (Claude)

**Asked:** Create this log and write the first pytest tests for `models.py` and `loader.py`.

**Kept:**
- Tests on tiny hand-made CSV files that pin down each cleaning rule: LV rows ignored, suppressed
  rows skipped, orphans counted, unrated occupations dropped.
- Tests for the class invariants and for the real-data counts.

**Changed:** _(fill in after reviewing the tests)_

**Why:** A test file that only checked "it loads" would not catch a loader that, for example,
mixed up the IM and LV scales. Each cleaning rule therefore has its own test that fails if the
rule is removed.
