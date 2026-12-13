"""Streamlit interface for the Career Skill Network.

Start it from the repository root with:

    streamlit run app.py

Four ways to explore the data (the sidebar switches between them):

1. Explore an occupation: search, see its description and skill ratings.
2. Most similar careers: one-step similarity ranking (dictionary-of-sets baseline).
3. Career path: multi-step transition between two occupations (graph BFS / Dijkstra).
4. Insights: cross-field connector jobs and the skills that bridge fields.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.baseline import SkillIndex
from src.graph import CareerGraph
from src.loader import ONET_VERSION, load_occupations
from src.models import Occupation

st.set_page_config(page_title="Career Skill Network", layout="wide")

SKILL_SET_OPTIONS = {
    "All 35 skills (essential + transferable)": None,
    "Transferable skills only (25)": "transferable",
}
PAGES = ["Explore an occupation", "Most similar careers", "Career path", "Insights"]


# ------------------------------------------------------------------ data
@st.cache_resource(show_spinner="Loading O*NET data...")
def get_occupations() -> dict[str, Occupation]:
    occupations, _ = load_occupations()
    return occupations


@st.cache_resource(show_spinner="Building the career graph...")
def get_graph(threshold: float, min_importance: float, category: str | None) -> CareerGraph:
    return CareerGraph.from_occupations(get_occupations(), threshold, min_importance, category)


@st.cache_resource
def get_index(min_importance: float, category: str | None) -> SkillIndex:
    return SkillIndex.from_occupations(get_occupations(), min_importance, category)


def label(code: str) -> str:
    return f"{get_occupations()[code].title} ({code})"


def pick_occupation(title: str, key: str, default_code: str) -> str:
    codes = sorted(get_occupations(), key=lambda c: get_occupations()[c].title)
    index = codes.index(default_code) if default_code in codes else 0
    return st.selectbox(title, codes, index=index, format_func=label, key=key)


def skill_chips(skills) -> str:
    return ", ".join(sorted(skills)) if skills else "(none)"


# ------------------------------------------------------------------ sidebar
st.sidebar.title("Career Skill Network")
page = st.sidebar.radio("Explore", PAGES)
st.sidebar.markdown("---")
st.sidebar.subheader("Graph settings")
skill_set_label = st.sidebar.selectbox("Skills compared", list(SKILL_SET_OPTIONS))
category = SKILL_SET_OPTIONS[skill_set_label]
min_importance = st.sidebar.select_slider(
    "A skill is 'important' at rating >=", options=[2.5, 3.0, 3.5, 4.0], value=3.0
)
threshold = st.sidebar.slider(
    "Edge threshold (Jaccard similarity >=)", min_value=0.5, max_value=0.9, value=0.7, step=0.05
)
st.sidebar.caption(
    "Two occupations are connected when they share at least this fraction of their "
    "combined important skills."
)
st.sidebar.markdown("---")
st.sidebar.caption(f"Data: O*NET {ONET_VERSION} Database (USDOL/ETA), CC BY 4.0")

occupations = get_occupations()
graph = get_graph(threshold, min_importance, category)
index = get_index(min_importance, category)


# ------------------------------------------------------------------ page 1
if page == PAGES[0]:
    st.title("Explore an occupation")
    code = pick_occupation("Occupation (type to search)", "explore", "15-2051.00")
    occ = occupations[code]
    st.subheader(occ.title)
    st.caption(f"{occ.code} · Field: {occ.field}")
    st.write(occ.description or "_No description._")

    col1, col2, col3 = st.columns(3)
    col1.metric("Important skills", len(graph.skill_sets[code]))
    col2.metric("Direct career moves (graph degree)", graph.degree(code))
    col3.metric("Reachable occupations", len(graph.component_of(code)) - 1)

    rows = [
        {
            "Skill": skill.name,
            "Category": skill.category,
            "Importance (1-5)": value,
            "Important?": "yes" if value >= min_importance else "",
        }
        for skill, value in occ.ratings.items()
        if category is None or skill.category == category
    ]
    df = pd.DataFrame(rows).sort_values(["Importance (1-5)", "Skill"], ascending=[False, True])
    st.dataframe(df, hide_index=True, width="stretch")


# ------------------------------------------------------------------ page 2
elif page == PAGES[1]:
    st.title("Most similar careers")
    st.caption(
        "One-step comparison: every other occupation ranked by Jaccard similarity of important "
        "skills (the dictionary-of-sets baseline). It only looks one move away."
    )
    code = pick_occupation("Occupation", "similar", "15-2051.00")
    k = st.slider("How many results", 5, 50, 10)
    rows = []
    for other, sim in index.top_k_similar(code, k):
        shared = graph.skill_sets[code] & graph.skill_sets[other]
        rows.append({
            "Occupation": occupations[other].title,
            "Field": occupations[other].field,
            "Similarity": round(sim, 3),
            "Above edge threshold": "yes" if sim >= threshold else "",
            "Shared important skills": skill_chips(shared),
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


# ------------------------------------------------------------------ page 3
elif page == PAGES[2]:
    st.title("Career path")
    st.caption(
        "Multi-step transitions through the skill graph. **Fewest moves** uses BFS; "
        "**smallest skill gap** uses Dijkstra with edge weight 1 - similarity."
    )
    col1, col2 = st.columns(2)
    with col1:
        start = pick_occupation("From", "path_from", "15-2051.00")
    with col2:
        goal = pick_occupation("To", "path_to", "17-2141.00")
    mode = st.radio("Optimize for", ["Fewest moves (BFS)", "Smallest skill gap (Dijkstra)"], horizontal=True)

    direct = graph.similarity(start, goal)
    st.write(
        f"Direct similarity: **{direct:.2f}** "
        + ("(directly connected)" if graph.has_edge(start, goal) or start == goal
           else f"(below the {threshold:.2f} threshold, so a one-step ranking treats it as out of reach)")
    )

    if mode.startswith("Fewest"):
        path = graph.bfs_path(start, goal)
        cost = graph.path_weight(path) if path else None
    else:
        result = graph.dijkstra_path(start, goal)
        path, cost = (result if result else (None, None))

    if path is None:
        st.warning(
            "No path: these occupations are in different components of the graph at this threshold. "
            "Try lowering the edge threshold in the sidebar."
        )
    else:
        st.success(f"{len(path) - 1} move(s), total skill gap {cost:.2f}")
        st.markdown("  →  ".join(f"**{occupations[c].title}**" for c in path))
        for i, step in enumerate(graph.skill_steps(path), start=1):
            with st.expander(
                f"Move {i}: {occupations[step.from_code].title} → {occupations[step.to_code].title} "
                f"(similarity {step.similarity:.2f})",
                expanded=len(path) <= 4,
            ):
                st.markdown(f"**Carries over:** {skill_chips(step.carried_over)}")
                st.markdown(f"**New skills to build:** {skill_chips(step.to_learn)}")
                st.markdown(f"**No longer central:** {skill_chips(step.left_behind)}")


# ------------------------------------------------------------------ page 4
else:
    st.title("Insights")
    sizes = graph.component_sizes()
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Occupations", len(graph.nodes))
    col2.metric("Edges", f"{graph.edge_count():,}")
    col3.metric("Largest connected group", sizes[0])
    col4.metric("Isolated occupations", sum(1 for s in sizes if s == 1))

    st.subheader("Cross-field connectors")
    st.caption(
        "Occupations whose direct career moves reach the most *other* fields (SOC major groups). "
        "These are natural stepping stones for changing fields."
    )
    rows = [
        {
            "Occupation": occupations[c].title,
            "Field": occupations[c].field,
            "Other fields reachable in one move": n_fields,
            "Direct moves": degree,
        }
        for c, n_fields, degree in graph.cross_field_connectors(15)
    ]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    st.subheader("Skills that bridge fields")
    counter, cross_edges = graph.cross_field_skill_counts()
    if cross_edges == 0:
        st.info("No cross-field edges at this threshold.")
    else:
        st.caption(
            f"Of the {graph.edge_count():,} edges, {cross_edges:,} join two different fields. "
            "**Cross-field share**: how often both ends of a cross-field edge rate the skill as "
            "important. **Overall share**: how many occupations rate it as important at all. "
            "**Lift** = cross-field share / overall share. Lift above 1 means the skill shows up "
            "in field-changing moves more than its popularity alone would explain."
        )
        categories = {s.name: s.category for o in occupations.values() for s in o.ratings}
        prevalence = {s: 0 for s in categories}
        for skills in graph.skill_sets.values():
            for s in skills:
                prevalence[s] += 1
        rows = []
        for skill, count in counter.items():
            overall = prevalence[skill] / len(graph.nodes)
            cross_share = count / cross_edges
            rows.append({
                "Skill": skill,
                "Category": categories[skill],
                "Lift": cross_share / overall if overall else 0.0,
                "Cross-field share": cross_share,
                "Overall share": overall,
            })
        bridge = pd.DataFrame(rows)
        show_essential = st.checkbox("Include essential skills (reading, writing, ...)", value=False)
        if not show_essential:
            bridge = bridge[bridge["Category"] == "transferable"]
        sort_by = st.radio("Sort by", ["Lift", "Cross-field share"], horizontal=True)
        bridge = bridge.sort_values([sort_by, "Skill"], ascending=[False, True])
        st.dataframe(
            bridge,
            hide_index=True,
            width="stretch",
            column_config={
                "Cross-field share": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1),
                "Overall share": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1),
                "Lift": st.column_config.NumberColumn(format="%.2f"),
            },
        )
