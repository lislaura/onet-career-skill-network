"""Smoke tests for the Streamlit interface: every page renders without an exception.

Uses Streamlit's built-in AppTest, which runs app.py headlessly.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")
PAGES = ["Explore an occupation", "Most similar careers", "Career path", "Insights"]


@pytest.mark.parametrize("page", PAGES)
def test_each_page_renders(page):
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.sidebar.radio[0].set_value(page).run()
    assert not at.exception, at.exception
    assert at.title[0].value == page


def test_career_path_page_shows_multi_step_path():
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.sidebar.radio[0].set_value("Career path").run()
    # Defaults: Data Scientists -> Mechanical Engineers, not directly connected at 0.7.
    assert not at.exception
    assert at.success and "move(s)" in at.success[0].value


def test_career_path_unreachable_shows_warning():
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.sidebar.radio[0].set_value("Career path").run()
    at.sidebar.slider[0].set_value(0.9).run()
    # At 0.9 the default pair is no longer connected; the page must warn, not crash.
    assert not at.exception
    assert not at.success
    assert at.warning and "No path" in at.warning[0].value
