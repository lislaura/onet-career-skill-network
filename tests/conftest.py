"""Shared fixtures: the real O*NET data, loaded and built once per test session."""

import pytest

from src.baseline import SkillIndex
from src.graph import CareerGraph
from src.loader import DEFAULT_DATA_DIR, load_occupations


@pytest.fixture(scope="session")
def real_occupations():
    occupations, _ = load_occupations(DEFAULT_DATA_DIR)
    return occupations


@pytest.fixture(scope="session")
def real_graph(real_occupations):
    return CareerGraph.from_occupations(real_occupations)


@pytest.fixture(scope="session")
def real_index(real_occupations):
    return SkillIndex.from_occupations(real_occupations)
