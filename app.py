"""LUNARA AI — Streamlit entry point (also the Hugging Face Spaces app_file)."""
from __future__ import annotations

import logging

import streamlit as st
import streamlit.components.v1 as components

from lunara import db, views
from lunara.config import BASE_DIR, ensure_dirs, get_settings
from lunara.theme import CSS, logo_html

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
ensure_dirs()


@st.cache_resource
def _purge_on_start() -> int:
    """Run the retention purge once per server process, not on every page load."""
    try:
        removed = db.purge_expired(get_settings().retention_days)
        if removed:
            logging.getLogger("lunara").info("Retention: removed %d expired document(s).", removed)
        return removed
    except Exception:  # never block the app on a cleanup failure
        logging.getLogger("lunara").exception("Retention purge failed.")
        return 0


_purge_on_start()

FAVICON = BASE_DIR / "assets" / "favicon.png"
st.set_page_config(
    page_title="LUNARA AI · Turn documents into knowledge",
    page_icon=str(FAVICON) if FAVICON.exists() else "✦",
    layout="wide",
    initial_sidebar_state="auto",
)
st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)

st.session_state.setdefault("nav", "Dashboard")
_qnav = st.query_params.get("nav")
if _qnav in views.PAGES:
    st.session_state["nav"] = _qnav
with st.sidebar:
    st.markdown(logo_html(34), unsafe_allow_html=True)
    st.markdown(f'<p class="muted" style="font-size:.78rem;margin:.5rem 0 1rem 0">{views.TAGLINE}</p>',
                unsafe_allow_html=True)
    st.radio("Navigate", ["Welcome"] + views.PAGES, key="nav", label_visibility="collapsed")
    active = views.current_doc()
    if active:
        st.markdown(f'<p class="badge-note" style="margin-top:1.2rem">Active document</p>'
                    f'<p class="doc-title" style="font-size:.9rem">{active["title"][:60]}</p>',
                    unsafe_allow_html=True)

page = st.session_state.get("nav", "Dashboard")
if page == "Welcome":
    _landing = BASE_DIR / "static" / "landing.html"
    if _landing.exists():
        components.iframe("/app/static/landing.html", height=900, scrolling=False)
    else:
        st.warning("The Welcome page file (static/landing.html) is missing from the app. "
                   "Upload the static folder to GitHub, then reboot the app. The other pages still work.")
    st.stop()
from urllib.parse import urlencode
PAGE_SUB = {
    "Dashboard": "Your study space",
    "My Library": "Every document you have uploaded",
    "Document Workspace": "Read, summarise and study one document",
    "Ask LUNARA": "Ask questions, get quoted answers",
    "AI Summaries": "Overview, takeaways, concepts and notes",
    "Practice Quizzes": "Five questions from your document",
    "Learning Progress": "Your study activity",
    "Export Center": "Download your study material",
    "Settings": "Preferences and data",
}
_hdr = urlencode({"title": "LUNARA AI" if page == "Dashboard" else page, "sub": PAGE_SUB.get(page, "")})
components.iframe(f"/app/static/hero3d.html?{_hdr}", height=200 if page != "Dashboard" else 260, scrolling=False)
try:
    views.VIEWS[page]()
except Exception as exc:  # noqa: BLE001 - keep the app usable after an unexpected error
    views.show_error(exc)
