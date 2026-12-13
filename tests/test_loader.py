"""Tests for the O*NET CSV loader.

Small hand-made CSV files pin down each cleaning rule in the data contract.
A final group of tests checks the real O*NET 31.0 files in data/.
"""

import csv
from pathlib import Path

import pytest

from src.loader import DEFAULT_DATA_DIR, load_occupations

SKILL_HEADER = [
    "O*NET-SOC Code", "Title", "Element ID", "Element Name", "Scale ID", "Scale Name",
    "Data Value", "N", "Standard Error", "Lower CI Bound", "Upper CI Bound",
    "Recommend Suppress", "Not Relevant", "Date", "Domain Source",
]


def _write_csv(path: Path, header: list[str], rows: list[list[str]], bom: bool = False) -> None:
    with path.open("w", encoding="utf-8-sig" if bom else "utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def _skill_row(code, element_id, name, scale, value, suppress="N"):
    return [code, "t", element_id, name, scale, scale, str(value), "8", "", "", "", suppress, "", "", ""]


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    """A tiny O*NET-shaped dataset that exercises every cleaning rule."""
    _write_csv(
        tmp_path / "occupation_data.csv",
        ["O*NET-SOC Code", "Title", "Description"],
        [
            ["A", "Analyst", "Analyzes things"],
            ["B", "Builder", "Builds things"],
            ["C", "Unrated Job", "Has no skill ratings"],
        ],
    )
    _write_csv(
        tmp_path / "transferable_skills.csv",
        SKILL_HEADER,
        [
            _skill_row("A", "2.B.3.e", "Programming", "IM", 4.5),
            _skill_row("A", "2.B.3.e", "Programming", "LV", 6.0),   # LV: ignored
            _skill_row("B", "2.B.3.e", "Programming", "IM", 1.5),
            _skill_row("B", "2.B.1.c", "Persuasion", "IM", 3.5, suppress="Y"),  # skipped
            _skill_row("Z", "2.B.1.c", "Persuasion", "IM", 3.0),    # orphan code
        ],
    )
    _write_csv(
        tmp_path / "essential_skills.csv",
        SKILL_HEADER,
        [
            _skill_row("A", "2.A.1.a", "Reading Comprehension", "IM", 3.0),
            _skill_row("B", "2.A.1.a", "Reading Comprehension", "IM", 2.0),
        ],
    )
    return tmp_path


# --- cleaning rules on the tiny dataset ----------------------------------

def test_only_importance_scale_is_kept(data_dir):
    occ, report = load_occupations(data_dir)
    # If LV rows were loaded, A's Programming would be 6.0 (invalid) or a duplicate.
    assert occ["A"].importance("Programming") == 4.5
    assert report.importance_ratings_kept == 4


def test_suppressed_rows_are_skipped(data_dir):
    occ, report = load_occupations(data_dir)
    assert occ["B"].importance("Persuasion") is None
    assert report.suppressed_rows_skipped == 1


def test_orphan_rows_are_counted_not_created(data_dir):
    occ, report = load_occupations(data_dir)
    assert "Z" not in occ
    assert report.orphan_rows_skipped == 1


def test_occupations_without_ratings_are_dropped(data_dir):
    occ, report = load_occupations(data_dir)
    assert set(occ) == {"A", "B"}
    assert report.occupations_in_file == 3
    assert report.occupations_without_ratings == 1
    assert report.occupations_loaded == 2


def test_category_subset_loads_only_that_file(data_dir):
    occ, report = load_occupations(data_dir, categories=("transferable",))
    assert occ["A"].important_skills() == frozenset({"Programming"})
    assert report.distinct_skills == 1


def test_skills_are_tagged_with_their_category(data_dir):
    occ, _ = load_occupations(data_dir)
    assert occ["A"].important_skills(3.0, category="essential") == frozenset({"Reading Comprehension"})
    assert occ["A"].important_skills(3.0, category="transferable") == frozenset({"Programming"})


def test_file_with_byte_order_mark_is_read(data_dir):
    _write_csv(data_dir / "occupation_data.csv", ["O*NET-SOC Code", "Title", "Description"],
               [["A", "Analyst", ""], ["B", "Builder", ""]], bom=True)
    occ, _ = load_occupations(data_dir)
    assert set(occ) == {"A", "B"}


def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_occupations(tmp_path)


def test_unknown_category_raises(data_dir):
    with pytest.raises(ValueError):
        load_occupations(data_dir, categories=("soft",))


def test_out_of_range_value_in_file_raises(data_dir):
    _write_csv(data_dir / "essential_skills.csv", SKILL_HEADER,
               [_skill_row("A", "2.A.1.a", "Reading Comprehension", "IM", 7.0)])
    with pytest.raises(ValueError):
        load_occupations(data_dir)


def test_duplicate_rating_in_file_raises(data_dir):
    _write_csv(data_dir / "essential_skills.csv", SKILL_HEADER,
               [_skill_row("A", "2.A.1.a", "Reading Comprehension", "IM", 3.0),
                _skill_row("A", "2.A.1.a", "Reading Comprehension", "IM", 4.0)])
    with pytest.raises(ValueError):
        load_occupations(data_dir)


# --- the real O*NET 31.0 files -------------------------------------------

@pytest.fixture(scope="module")
def real():
    return load_occupations(DEFAULT_DATA_DIR)


def test_real_data_counts(real):
    occ, report = real
    assert report.occupations_in_file == 1016
    assert report.occupations_loaded == 910
    assert report.distinct_skills == 35
    assert report.importance_ratings_kept == 910 * 35


def test_real_data_every_occupation_rates_all_35_skills(real):
    occ, _ = real
    assert all(len(o) == 35 for o in occ.values())


def test_real_data_values_in_range_and_codes_match_keys(real):
    occ, _ = real
    for code, o in occ.items():
        assert o.code == code
        assert all(1.0 <= v <= 5.0 for v in o.ratings.values())


def test_real_data_category_sizes(real):
    occ, _ = real
    one = next(iter(occ.values()))
    categories = [s.category for s in one.ratings]
    assert categories.count("transferable") == 25
    assert categories.count("essential") == 10
