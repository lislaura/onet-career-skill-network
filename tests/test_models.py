"""Tests for the Skill and Occupation domain classes and their invariants."""

import pytest

from src.models import Occupation, Skill

READING = Skill("2.A.1.a", "Reading Comprehension", "essential")
PROGRAMMING = Skill("2.B.3.e", "Programming", "transferable")
PERSUASION = Skill("2.B.1.c", "Persuasion", "transferable")


@pytest.fixture
def analyst() -> Occupation:
    occ = Occupation("13-2051.00", "Financial Analysts")
    occ.add_skill(READING, 4.0)
    occ.add_skill(PROGRAMMING, 2.9)
    occ.add_skill(PERSUASION, 3.0)
    return occ


# --- Skill -----------------------------------------------------------------

def test_skill_rejects_unknown_category():
    with pytest.raises(ValueError):
        Skill("2.B.1.a", "Coordination", "soft")


def test_skill_rejects_empty_name():
    with pytest.raises(ValueError):
        Skill("2.B.1.a", "", "transferable")


def test_equal_skills_collapse_in_a_set():
    assert len({READING, Skill("2.A.1.a", "Reading Comprehension", "essential")}) == 1


# --- Occupation construction ----------------------------------------------

@pytest.mark.parametrize("code, title", [("", "Title"), ("11-1011.00", "")])
def test_occupation_requires_code_and_title(code, title):
    with pytest.raises(ValueError):
        Occupation(code, title)


# --- add_skill invariants -------------------------------------------------

@pytest.mark.parametrize("bad", [0.99, 5.01, -1, 6])
def test_add_skill_rejects_out_of_range(bad):
    occ = Occupation("1", "T")
    with pytest.raises(ValueError):
        occ.add_skill(READING, bad)
    assert len(occ) == 0  # a rejected rating must not be stored


@pytest.mark.parametrize("edge", [1.0, 5.0])
def test_add_skill_accepts_range_endpoints(edge):
    occ = Occupation("1", "T")
    occ.add_skill(READING, edge)
    assert occ.importance("Reading Comprehension") == edge


def test_duplicate_rating_is_rejected_not_overwritten(analyst):
    with pytest.raises(ValueError):
        analyst.add_skill(READING, 1.0)
    assert analyst.importance("Reading Comprehension") == 4.0


def test_ratings_returns_a_copy(analyst):
    analyst.ratings[READING] = 99.0
    assert analyst.importance("Reading Comprehension") == 4.0


# --- important_skills -----------------------------------------------------

def test_important_skills_threshold_is_inclusive(analyst):
    # 3.0 is exactly at the threshold and must be included; 2.9 must not be.
    assert analyst.important_skills(3.0) == frozenset({"Reading Comprehension", "Persuasion"})


def test_important_skills_category_filter(analyst):
    assert analyst.important_skills(3.0, category="transferable") == frozenset({"Persuasion"})
    assert analyst.important_skills(3.0, category="essential") == frozenset({"Reading Comprehension"})


def test_important_skills_high_threshold_can_be_empty(analyst):
    assert analyst.important_skills(4.5) == frozenset()


def test_important_skills_of_unrated_occupation_is_empty():
    assert Occupation("1", "T").important_skills() == frozenset()


# --- top_skills / lookup --------------------------------------------------

def test_top_skills_sorted_desc_with_alphabetical_ties():
    occ = Occupation("1", "T")
    occ.add_skill(PROGRAMMING, 3.5)
    occ.add_skill(PERSUASION, 3.5)
    occ.add_skill(READING, 4.0)
    assert occ.top_skills(3) == [
        ("Reading Comprehension", 4.0),
        ("Persuasion", 3.5),
        ("Programming", 3.5),
    ]


def test_top_skills_n_larger_than_ratings(analyst):
    assert len(analyst.top_skills(100)) == 3


def test_importance_of_unrated_skill_is_none(analyst):
    assert analyst.importance("Negotiation") is None


# --- field (SOC major group) ----------------------------------------------

def test_field_from_soc_major_group():
    assert Occupation("15-2051.00", "Data Scientists").field == "Computer and Mathematical"
    assert Occupation("17-2141.00", "Mechanical Engineers").field == "Architecture and Engineering"
    assert Occupation("99-0000.00", "Made Up").field == "Unknown"
