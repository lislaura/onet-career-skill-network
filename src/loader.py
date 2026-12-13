"""Load O*NET 31.0 CSV files into ``Occupation`` objects.

Data contract (see SPEC.md for the full version):

* ``occupation_data.csv``: one row per occupation, with columns
  ``O*NET-SOC Code``, ``Title`` and ``Description``.
* ``transferable_skills.csv`` and ``essential_skills.csv``: one row per
  (occupation, skill, scale), with columns including ``O*NET-SOC Code``,
  ``Element ID``, ``Element Name``, ``Scale ID``, ``Data Value`` and
  ``Recommend Suppress``.

Cleaning rules:

* Only the importance scale (``Scale ID == "IM"``) is kept. The level
  scale (``LV``) is ignored.
* Rows with ``Recommend Suppress == "Y"`` are skipped, because O*NET flags
  them as unreliable.
* Skill rows whose occupation code is not in ``occupation_data.csv`` are
  skipped and counted.
* Occupations with no skill ratings at all are dropped, because they
  cannot be compared with other occupations.

Run ``python -m src.loader`` to print a summary of the loaded data.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from src.models import SKILL_CATEGORIES, Occupation, Skill

ONET_VERSION = "31.0"  # O*NET database release that the files in data/ come from

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"

OCCUPATION_FILE = "occupation_data.csv"
SKILL_FILES = {
    "transferable": "transferable_skills.csv",
    "essential": "essential_skills.csv",
}


@dataclass
class LoadReport:
    """Counts describing one load, so data loss is visible instead of silent."""

    occupations_in_file: int = 0
    skill_rows_read: int = 0
    importance_ratings_kept: int = 0
    suppressed_rows_skipped: int = 0
    orphan_rows_skipped: int = 0
    occupations_without_ratings: int = 0
    occupations_loaded: int = 0
    distinct_skills: int = 0


def _read_csv(path: Path) -> list[dict[str, str]]:
    """Read a CSV file into a list of row dictionaries keyed by header name."""
    if not path.exists():
        raise FileNotFoundError(
            f"Missing data file: {path}. See README.md for how to get the O*NET data."
        )
    # utf-8-sig also accepts files saved with a byte-order mark (e.g. by Excel).
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def load_occupations(
    data_dir: str | Path = DEFAULT_DATA_DIR,
    categories: tuple[str, ...] = SKILL_CATEGORIES,
) -> tuple[dict[str, Occupation], LoadReport]:
    """Load occupations and their skill importance ratings.

    Args:
        data_dir: Folder that holds the O*NET CSV files.
        categories: Which skill files to load (``"transferable"``,
            ``"essential"``, or both).

    Returns:
        ``(occupations, report)``. ``occupations`` maps each O*NET-SOC code to
        its ``Occupation``. Every returned occupation has at least one rating.
        ``report`` counts what was read, kept and skipped.

    Raises:
        FileNotFoundError: if a required CSV file is missing.
        ValueError: if a category is unknown, or a rating breaks an
            ``Occupation`` invariant (out-of-range or duplicate rating).
    """
    data_dir = Path(data_dir)
    report = LoadReport()

    occupations: dict[str, Occupation] = {}
    for row in _read_csv(data_dir / OCCUPATION_FILE):
        code = row["O*NET-SOC Code"].strip()
        occupations[code] = Occupation(code, row["Title"].strip(), row["Description"].strip())
    report.occupations_in_file = len(occupations)

    skills_seen: set[Skill] = set()
    for category in categories:
        if category not in SKILL_FILES:
            raise ValueError(f"Unknown skill category {category!r}")
        for row in _read_csv(data_dir / SKILL_FILES[category]):
            report.skill_rows_read += 1
            if row["Scale ID"] != "IM":
                continue
            if row.get("Recommend Suppress", "").strip().upper() == "Y":
                report.suppressed_rows_skipped += 1
                continue
            occupation = occupations.get(row["O*NET-SOC Code"].strip())
            if occupation is None:
                report.orphan_rows_skipped += 1
                continue
            skill = Skill(row["Element ID"].strip(), row["Element Name"].strip(), category)
            occupation.add_skill(skill, float(row["Data Value"]))
            skills_seen.add(skill)
            report.importance_ratings_kept += 1

    rated = {code: occ for code, occ in occupations.items() if len(occ) > 0}
    report.occupations_without_ratings = len(occupations) - len(rated)
    report.occupations_loaded = len(rated)
    report.distinct_skills = len(skills_seen)
    return rated, report


def main() -> None:
    """Load the data and print a short summary."""
    occupations, report = load_occupations()
    print(f"O*NET {ONET_VERSION} data from {DEFAULT_DATA_DIR}")
    print(f"Occupations in {OCCUPATION_FILE}: {report.occupations_in_file}")
    print(f"Skill rows read: {report.skill_rows_read}")
    print(f"Importance ratings kept: {report.importance_ratings_kept}")
    print(f"Suppressed rows skipped: {report.suppressed_rows_skipped}")
    print(f"Orphan rows skipped: {report.orphan_rows_skipped}")
    print(f"Occupations dropped (no ratings): {report.occupations_without_ratings}")
    print(f"Occupations loaded: {report.occupations_loaded}")
    print(f"Distinct skills: {report.distinct_skills}")

    example = occupations.get("15-2051.00")  # Data Scientists
    if example is not None:
        print(f"\nExample: {example.title} ({example.code})")
        print(f"  Important skills (>= 3.0): {len(example.important_skills())}")
        for name, value in example.top_skills(5):
            print(f"  {value:.2f}  {name}")


if __name__ == "__main__":
    main()
