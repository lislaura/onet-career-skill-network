"""Domain classes for the career skill network.

This module defines the two core concepts of the project:

* ``Skill``: one O*NET skill descriptor (for example "Complex Problem Solving"),
  tagged with the O*NET category it comes from ("transferable" or "essential").
* ``Occupation``: one O*NET-SOC occupation together with the importance rating
  (1.0 to 5.0) it gives to each skill.

An ``Occupation`` holds ``Skill`` objects as keys of its ratings, so the two
classes are related by composition: an occupation *has* rated skills.
"""

from __future__ import annotations

from dataclasses import dataclass

# O*NET importance ratings ("IM" scale) range from 1 (not important) to 5 (extremely important).
MIN_IMPORTANCE = 1.0
MAX_IMPORTANCE = 5.0

# Default cut-off for calling a skill "important" for an occupation.
DEFAULT_IMPORTANCE_THRESHOLD = 3.0

SKILL_CATEGORIES = ("transferable", "essential")

# SOC 2018 major groups: the first two digits of an O*NET-SOC code name the field.
SOC_MAJOR_GROUPS = {
    "11": "Management",
    "13": "Business and Financial Operations",
    "15": "Computer and Mathematical",
    "17": "Architecture and Engineering",
    "19": "Life, Physical, and Social Science",
    "21": "Community and Social Service",
    "23": "Legal",
    "25": "Educational Instruction and Library",
    "27": "Arts, Design, Entertainment, Sports, and Media",
    "29": "Healthcare Practitioners and Technical",
    "31": "Healthcare Support",
    "33": "Protective Service",
    "35": "Food Preparation and Serving Related",
    "37": "Building and Grounds Cleaning and Maintenance",
    "39": "Personal Care and Service",
    "41": "Sales and Related",
    "43": "Office and Administrative Support",
    "45": "Farming, Fishing, and Forestry",
    "47": "Construction and Extraction",
    "49": "Installation, Maintenance, and Repair",
    "51": "Production",
    "53": "Transportation and Material Moving",
    "55": "Military Specific",
}


def field_of(code: str) -> str:
    """Name of the SOC major group (field) for an O*NET-SOC code, or ``"Unknown"``."""
    return SOC_MAJOR_GROUPS.get(code[:2], "Unknown")


@dataclass(frozen=True)
class Skill:
    """One O*NET skill descriptor.

    Invariants:
        * ``element_id`` and ``name`` are non-empty strings.
        * ``category`` is one of ``SKILL_CATEGORIES``.
        * Instances are immutable and hashable, so they can be dictionary keys
          and set members. Two ``Skill`` objects are equal exactly when all three
          fields are equal.
    """

    element_id: str
    name: str
    category: str

    def __post_init__(self) -> None:
        if not self.element_id or not self.name:
            raise ValueError("Skill element_id and name must be non-empty")
        if self.category not in SKILL_CATEGORIES:
            raise ValueError(
                f"Unknown skill category {self.category!r}; expected one of {SKILL_CATEGORIES}"
            )


class Occupation:
    """An O*NET-SOC occupation and the importance it gives to each skill.

    Attributes:
        code: O*NET-SOC code, e.g. ``"15-2051.00"`` (Data Scientists).
        title: Occupation title from O*NET.
        description: Occupation description from O*NET (may be empty).

    Invariants:
        * ``code`` and ``title`` are non-empty.
        * Every stored importance is a float in
          [``MIN_IMPORTANCE``, ``MAX_IMPORTANCE``].
        * Each ``Skill`` is rated at most once: adding a rating for a skill that
          is already rated raises ``ValueError`` instead of silently overwriting it.
    """

    def __init__(self, code: str, title: str, description: str = "") -> None:
        if not code or not title:
            raise ValueError("Occupation code and title must be non-empty")
        self.code = code
        self.title = title
        self.description = description
        self._ratings: dict[Skill, float] = {}

    def add_skill(self, skill: Skill, importance: float) -> None:
        """Record this occupation's importance rating for ``skill``.

        Raises:
            ValueError: if ``importance`` is outside [1.0, 5.0] or ``skill``
                already has a rating.
        """
        importance = float(importance)
        if not MIN_IMPORTANCE <= importance <= MAX_IMPORTANCE:
            raise ValueError(
                f"Importance {importance} for {skill.name!r} in {self.code} is outside "
                f"[{MIN_IMPORTANCE}, {MAX_IMPORTANCE}]"
            )
        if skill in self._ratings:
            raise ValueError(f"{self.code} already has a rating for {skill.name!r}")
        self._ratings[skill] = importance

    def importance(self, skill_name: str) -> float | None:
        """Return the importance of the skill called ``skill_name``, or ``None`` if unrated."""
        for skill, value in self._ratings.items():
            if skill.name == skill_name:
                return value
        return None

    @property
    def ratings(self) -> dict[Skill, float]:
        """A copy of all ratings, so callers cannot break the invariants."""
        return dict(self._ratings)

    def important_skills(
        self,
        threshold: float = DEFAULT_IMPORTANCE_THRESHOLD,
        category: str | None = None,
    ) -> frozenset[str]:
        """Names of skills rated at importance >= ``threshold``.

        Args:
            threshold: Minimum importance (inclusive) for a skill to count.
            category: If given, only skills of this category are considered
                (``"transferable"`` or ``"essential"``).

        Returns:
            A frozenset of skill names. It is a set because the graph compares
            occupations by set overlap (Jaccard similarity).
        """
        return frozenset(
            skill.name
            for skill, value in self._ratings.items()
            if value >= threshold and (category is None or skill.category == category)
        )

    @property
    def field(self) -> str:
        """The SOC major group this occupation belongs to, e.g. ``"Computer and Mathematical"``."""
        return field_of(self.code)

    def top_skills(self, n: int = 5) -> list[tuple[str, float]]:
        """The ``n`` highest-rated skills as ``(name, importance)``, highest first.

        Ties are broken alphabetically by skill name so the order is deterministic.
        """
        ranked = sorted(self._ratings.items(), key=lambda item: (-item[1], item[0].name))
        return [(skill.name, value) for skill, value in ranked[:n]]

    def __len__(self) -> int:
        """Number of rated skills."""
        return len(self._ratings)

    def __repr__(self) -> str:
        return f"Occupation({self.code!r}, {self.title!r}, {len(self)} skills)"
