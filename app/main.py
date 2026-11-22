import logging
import uuid
from datetime import datetime, timezone

import joblib
import streamlit as st

from app.export import build_export
from app.grounding import check_grounding, roster_surnames
from app.llm_client import LLMError, load_config
from app.report import stream_report
from app.validation import MAX_QUESTION, validate_question, validate_reviewer
from core.charts import match_shots, shot_map, xg_timeline
from core.data import load_events, load_matches, load_players, load_shots, load_teams
from core.match_stats import facts_to_text, match_facts
from core.xg_model import MODEL_PATH

log = logging.getLogger("match_analyst")

st.set_page_config(page_title="AI Match Analyst", layout="wide")


@st.cache_resource(show_spinner="Loading data and xG model...")
def load_all():
    players = load_players()
    return {
        "matches": load_matches(),
        "events": load_events(),
        "shots": load_shots(),
        "model": joblib.load(MODEL_PATH),
        "teams": load_teams().set_index("team_id")["name"].to_dict(),
        "player_names": players.set_index("player_id")["short_name"].to_dict(),
        "roster": roster_surnames(players["short_name"]),
    }


@st.cache_resource(show_spinner="Preparing match...", max_entries=20)
def prepare(match_id):
    data = load_all()
    row = data["matches"][data["matches"]["match_id"] == match_id].iloc[0]
    events = data["events"][data["events"]["match_id"] == match_id]
    shots = match_shots(data["shots"], match_id, data["model"])
    facts = match_facts(row, shots, events, data["teams"], data["player_names"])
    home = (int(row["home_team_id"]), facts["home"]["name"])
    away = (int(row["away_team_id"]), facts["away"]["name"])
    return {
        "facts": facts,
        "facts_text": facts_to_text(facts),
        "shot_map": shot_map(shots, home, away),
        "timeline": xg_timeline(shots, home, away),
    }


def stream_to_screen(config, facts_text, question=None):
    """Stream the model answer to the page. Returns the text, or None after showing a clean error."""
    try:
        with st.spinner("The model is reading the facts..."):
            return st.write_stream(stream_report(config, facts_text, question))
    except LLMError as err:
        st.error(str(err))
    except Exception:
        ref = uuid.uuid4().hex[:8]
        log.exception("unexpected error, reference %s", ref)  # full traceback only in the server log
        st.error(f"Something went wrong. Please try again. Reference: {ref}")
    return None


def show_grounding(result):
    if result.ok:
        st.success("Grounding check passed: every number and player name is in the facts.")
        return
    problems = []
    if result.bad_numbers:
        problems.append(f"numbers not in the facts: {', '.join(result.bad_numbers)}")
    if result.bad_names:
        problems.append(f"players not in the facts: {', '.join(result.bad_names)}")
    if result.bad_terms:
        problems.append(f"terms the data cannot support: {', '.join(result.bad_terms)}")
    st.warning("Grounding check failed. " + "; ".join(problems))


# ---- page ----
st.title("AI Match Analyst")
st.caption(
    "Code computes the numbers, the language model only explains them, "
    "the grounding check compares the text with the facts, and a human approves before export."
)

try:
    config = load_config()
except LLMError as err:
    config = None
    st.sidebar.error(str(err))
if config is not None:
    if config.provider == "local":
        st.sidebar.info(f"Local model ({config.model}). Nothing leaves this machine.")
    else:
        st.sidebar.warning(
            f"Cloud model ({config.model} via Groq). The facts text and your question are sent to Groq. "
            "No other data is sent."
        )

data = load_all()
matches = data["matches"]
competition = st.selectbox("Competition", sorted(matches["competition"].unique()))
pool = matches[matches["competition"] == competition].sort_values("date_utc")
labels = {int(r.match_id): f"{r.label} ({str(r.date_utc)[:10]})" for r in pool.itertuples()}
match_id = st.selectbox("Match", list(labels), format_func=labels.get)

if st.session_state.get("active_match") != match_id:
    for key in ("draft_text", "original_text"):
        st.session_state.pop(key, None)
    st.session_state["active_match"] = match_id

prepared = prepare(match_id)
facts, facts_text = prepared["facts"], prepared["facts_text"]
home, away = facts["home"], facts["away"]

st.subheader(f"{home['name']} {home['score']} - {away['score']} {away['name']}")
cols = st.columns(2)
for col, side in zip(cols, (home, away)):
    col.metric(side["name"], f"{side['xg']:.2f} xG", f"{side['shots']} shots, {side['on_target']} on target",
               delta_color="off", delta_arrow="off")
left, right = st.columns(2)
left.pyplot(prepared["shot_map"])
right.pyplot(prepared["timeline"])
with st.expander("Facts sent to the model"):
    st.text(facts_text)

st.header("Report")
if st.button("Generate report", disabled=config is None):
    text = stream_to_screen(config, facts_text)
    if text:
        st.session_state["draft_text"] = text
        st.session_state["original_text"] = text
        st.rerun()

if "draft_text" in st.session_state:
    st.caption("Draft written by the model. You can edit it; the grounding check re-runs on every change.")
    draft = st.text_area("Draft report", key="draft_text", height=260)
    result = check_grounding(draft, facts_text, data["roster"])
    show_grounding(result)

    st.subheader("Human approval")
    reviewer_input = st.text_input("Reviewer name")
    reviewer, name_error = validate_reviewer(reviewer_input) if reviewer_input else (None, None)
    if name_error:
        st.error(name_error)
    confirmed = st.checkbox("I compared this report with the facts and approve it for export")
    can_export = result.ok and confirmed and reviewer is not None and bool(draft.strip())
    if not can_export:
        st.caption("Export unlocks when the grounding check passes, a valid name is entered and the box is ticked.")
    st.download_button(
        "Export approved report (.md)",
        data=build_export(
            labels[match_id], facts_text, draft, reviewer or "", config.model if config else "",
            datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            draft != st.session_state.get("original_text"),
        ),
        file_name=f"match_report_{match_id}.md",
        mime="text/markdown",
        disabled=not can_export,
    )

st.header("Ask a question")
question_input = st.text_input("Your question about this match", placeholder="Who had the best chance?")
st.caption(f"{len(question_input)}/{MAX_QUESTION} characters. Plain text only, about this match.")
if st.button("Ask", disabled=config is None):
    question, question_error = validate_question(question_input)
    if question_error:
        st.error(question_error)
    else:
        answer = stream_to_screen(config, facts_text, question)
        if answer:
            show_grounding(check_grounding(answer, facts_text, data["roster"]))
