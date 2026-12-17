"""Public Grievance Categorizer - Streamlit app (AI-40).

Run:  streamlit run app.py
"""
from __future__ import annotations

import hashlib
import os
from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # python-dotenv is optional at runtime
    pass

import grievance_core as gc

st.set_page_config(page_title="Public Grievance Categorizer", page_icon="📮", layout="wide")


# ------------------------------------------------------------------ helpers
def get_api_key() -> str | None:
    """GROQ_API_KEY from st.secrets (Streamlit Cloud) or .env / environment."""
    key = None
    try:
        key = st.secrets.get("GROQ_API_KEY")
    except Exception:  # no secrets file -> ignore
        key = None
    if not key:
        key = os.getenv("GROQ_API_KEY")
    key = (key or "").strip()
    if not key or key.lower().startswith("your_") or key == "xxxx":
        return None
    return key


def data_hash(df: pd.DataFrame) -> str:
    h = pd.util.hash_pandas_object(df, index=False).values.tobytes()
    return hashlib.sha1(h).hexdigest()[:12]


@st.cache_data(show_spinner=False)
def cached_load(raw: bytes):
    return gc.load_and_validate(_Bytes(raw))


class _Bytes:
    """Tiny file-like wrapper so cached_load can hash the raw bytes."""

    def __init__(self, raw: bytes):
        self._raw = raw

    def getvalue(self) -> bytes:
        return self._raw


# ------------------------------------------------------------------ header
st.title("📮 Public Grievance Categorizer")
st.caption("Upload citizen complaints → AI classifies, translates and routes them to the right "
           "municipal department → officials see hotspots, ageing and a weekly report.")

api_key = get_api_key()

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("⚙️ Settings")
    model = st.text_input("Groq model", value=os.getenv("GROQ_MODEL", gc.DEFAULT_MODEL),
                          help="If this model is retired, the app automatically tries "
                               "'openai/gpt-oss-120b'.").strip() or gc.DEFAULT_MODEL
    versions = gc.list_prompt_versions()
    prompt_version = st.selectbox("Classification prompt", versions, index=len(versions) - 1)
    batch_size = st.slider("Complaints per API call", 5, 20, 10)
    as_of = st.date_input("Ageing 'as of' date", value=date.today())
    st.divider()
    if api_key:
        st.success("Groq API key found ✅")
    else:
        st.warning("No GROQ_API_KEY found. Add it to `.env` (local) or Streamlit Secrets (cloud). "
                   "Without it the app uses an offline keyword fallback (no translation).")

# ------------------------------------------------------------------ data input
st.subheader("1. Upload grievances")
uploaded = st.file_uploader("Upload grievances.csv", type=["csv"],
                            help="Columns: grievance_id, ward, submitted_on, language, "
                                 "complaint_text, status")
col_a, col_b = st.columns([1, 4])
with col_a:
    if st.button("Use bundled sample CSV"):
        st.session_state["use_sample"] = True
with col_b:
    st.caption("No file? Click the button to try the 180-row synthetic sample in `data/grievances.csv`.")

source_name, raw_bytes = None, None
if uploaded is not None:
    st.session_state["use_sample"] = False
    source_name, raw_bytes = uploaded.name, uploaded.getvalue()
elif st.session_state.get("use_sample"):
    try:
        raw_bytes = gc.SAMPLE_CSV.read_bytes()
        source_name = "data/grievances.csv (sample)"
    except FileNotFoundError:
        st.error("Sample file data/grievances.csv was not found in the project folder.")
        st.stop()

if raw_bytes is None:
    st.info("👆 Upload a CSV (or use the sample) to begin.")
    st.stop()

try:
    df, load_notes = cached_load(raw_bytes)
except gc.DataError as exc:
    st.error(f"❌ {exc}")
    st.stop()
except Exception as exc:  # noqa: BLE001 - never show a traceback to officials
    st.error(f"❌ Could not read this file: {exc}")
    st.stop()

st.success(f"Loaded **{len(df)}** valid complaints from {source_name}.")
for note in load_notes:
    st.warning(note)
if len(df) > 400:
    st.info("Large file: classification makes one API call per batch and may take a few minutes.")

# ------------------------------------------------------------------ classification
st.subheader("2. Classify & route")
sig = f"{data_hash(df)}|{model}|{prompt_version}"
if st.session_state.get("results_sig") != sig:
    st.session_state.pop("results", None)
    st.session_state.pop("ai_messages", None)
    st.session_state.pop("report", None)

if st.button("🚀 Classify & route all complaints", type="primary"):
    runner = None
    if api_key:
        try:
            runner = gc.LLMRunner(gc.make_client(api_key), model)
        except gc.AIError as exc:
            st.error(f"❌ {exc}")
    try:
        system_prompt = gc.load_prompt(f"classify_{prompt_version}")
    except gc.AIError as exc:
        st.error(f"❌ {exc}")
        st.stop()
    bar = st.progress(0.0, text="Starting…")
    results, messages = gc.classify_dataframe(
        df, runner, system_prompt, batch_size=batch_size,
        progress_cb=lambda frac, txt: bar.progress(frac, text=txt))
    bar.empty()
    if runner is None:
        messages.insert(0, "No AI was used (no API key). Categories come from the offline keyword "
                           "fallback and non-English complaints are NOT translated. URGENT still uses "
                           "the Python keyword check.")
    st.session_state["results"] = results
    st.session_state["results_sig"] = sig
    st.session_state["ai_messages"] = messages
    st.session_state.pop("report", None)

results = st.session_state.get("results") if st.session_state.get("results_sig") == sig else None
for msg in st.session_state.get("ai_messages", []) if results is not None else []:
    st.warning(msg)

full = None
if results is not None:
    full = df.merge(results, on="grievance_id", how="left")
    full = gc.add_age_days(full, as_of)
    n_ai = int((full["ai_status"] == "AI").sum())
    if n_ai == len(full):
        st.success(f"✅ All {len(full)} complaints classified by the AI "
                   f"({st.session_state['results_sig'].split('|')[1]}).")
    else:
        st.info(f"{n_ai} of {len(full)} complaints were classified by the AI; the rest used the "
                "offline keyword fallback (see the ‘ai_status’ column).")

# ------------------------------------------------------------------ tabs
tab_data, tab_routed, tab_pattern, tab_report = st.tabs(
    ["📄 Data preview", "🧭 Routed complaints", "🔥 Heatmap & ageing", "📝 Weekly report"])

# ---- tab 1 : preview (pandas only)
with tab_data:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Complaints", len(df))
    c2.metric("Open", int((df["status"] == "Open").sum()))
    c3.metric("Closed", int((df["status"] == "Closed").sum()))
    c4.metric("Wards", df["ward"].nunique())
    st.dataframe(df, hide_index=True)
    left, right = st.columns(2)
    with left:
        st.markdown("**Complaints per ward** (computed with pandas)")
        per_ward = df.groupby("ward").size().rename("complaints")
        per_ward.index = [f"W{w:02d}" for w in per_ward.index]
        st.bar_chart(per_ward)
    with right:
        st.markdown("**By language**")
        st.dataframe(df["language"].value_counts().rename_axis("language").reset_index(name="complaints"),
                     hide_index=True)

# ---- tab 2 : routed list
with tab_routed:
    if full is None:
        st.info("Click **Classify & route all complaints** above to see the routed list.")
    else:
        m1, m2, m3 = st.columns(3)
        m1.metric("🚨 URGENT", int(full["urgent"].sum()))
        m2.metric("Flagged by AI only", int((full["urgent_ai"] & ~full["urgent_keyword"]).sum()))
        m3.metric("Flagged by keywords only", int((full["urgent_keyword"] & ~full["urgent_ai"]).sum()))

        f1, f2, f3, f4 = st.columns(4)
        cats = f1.multiselect("Category", gc.CATEGORIES, default=gc.CATEGORIES, key="f_cat")
        prios = f2.multiselect("Priority", ["🚨 URGENT", "Normal"], default=["🚨 URGENT", "Normal"], key="f_pri")
        stats_opts = sorted(full["status"].unique())
        sts = f3.multiselect("Status", stats_opts, default=stats_opts, key="f_status")
        wards = f4.multiselect("Ward", sorted(full["ward"].unique()), default=[], key="f_ward",
                               help="Leave empty for all wards")
        view = full[full["category"].isin(cats) & full["priority"].isin(prios) & full["status"].isin(sts)]
        if wards:
            view = view[view["ward"].isin(wards)]
        view = view.sort_values(["urgent", "submitted_on"], ascending=[False, False])
        show = view[["priority", "grievance_id", "ward", "submitted_on", "language", "status", "category",
                     "department", "also_route_to", "english_summary", "keyword_hits", "ai_status"]].copy()
        show["submitted_on"] = show["submitted_on"].dt.date
        if show.empty:
            st.info("No complaints match these filters.")
        else:
            st.dataframe(show, hide_index=True)
            st.download_button("⬇️ Download routed complaints (CSV)",
                               show.to_csv(index=False).encode("utf-8-sig"),
                               file_name="routed_complaints.csv", mime="text/csv")
        st.markdown("**Complaints per department** (pandas)")
        dept = full.groupby(["department"]).agg(complaints=("grievance_id", "count"),
                                                urgent=("urgent", "sum")).reset_index()
        st.dataframe(dept.sort_values("complaints", ascending=False), hide_index=True)

# ---- tab 3 : heatmap + ageing
with tab_pattern:
    if full is None:
        st.info("Click **Classify & route all complaints** above to see the heatmap and ageing table.")
    else:
        scope = st.radio("Heatmap shows", ["All complaints", "Open complaints only"], horizontal=True)
        base = full if scope == "All complaints" else full[full["status"] == "Open"]
        matrix = gc.ward_category_matrix(base)
        if matrix.empty:
            st.info("No complaints to show for this selection.")
        else:
            labelled = matrix.copy()
            labelled.index = [f"Ward {w}" for w in labelled.index]
            fig = px.imshow(labelled, text_auto=True, aspect="auto", color_continuous_scale="YlOrRd",
                            labels=dict(x="Category", y="Ward", color="Complaints"),
                            title=f"Ward × category heatmap ({scope.lower()})")
            st.plotly_chart(fig)
            with st.expander("Show the numbers"):
                t = matrix.copy()
                t["Total"] = t.sum(axis=1)
                st.dataframe(t)

        st.markdown(f"### ⏳ Open-case ageing (as of {pd.Timestamp(as_of).date()})")
        age_tbl = gc.ageing_table(full)
        if age_tbl.empty:
            st.success("There are no open complaints. 🎉")
        else:
            st.dataframe(age_tbl.reset_index().rename(columns={"ward": "Ward"}), hide_index=True)
            oldest = full[full["status"] == "Open"].sort_values("age_days", ascending=False).head(10)
            st.markdown("**10 oldest open complaints**")
            st.dataframe(oldest[["grievance_id", "ward", "category", "department", "age_days", "priority",
                                 "english_summary"]], hide_index=True)

# ---- tab 4 : weekly report
with tab_report:
    if full is None:
        st.info("Click **Classify & route all complaints** above first.")
    else:
        stats = gc.weekly_stats(full, as_of)
        if stats is None:
            st.info("Not enough data for a weekly report.")
        else:
            st.markdown(f"**Report week:** {stats['window_start']} → {stats['window_end']} "
                        "(the 7 days ending on the latest complaint date)")
            t = stats["totals"]
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("This week", t["complaints_this_week"],
                      delta=t["complaints_this_week"] - t["complaints_last_week"], delta_color="inverse")
            k2.metric("Urgent this week", t["urgent_this_week"])
            k3.metric("Open (all)", t["open_cases_all_time"])
            k4.metric("Open > 30 days", t["open_older_than_30_days"])
            st.markdown("**Top ward × category hotspots** (pandas)")
            st.dataframe(stats["hotspots"], hide_index=True)

            if st.button("📝 Generate weekly hotspot report"):
                runner = None
                if api_key:
                    try:
                        runner = gc.LLMRunner(gc.make_client(api_key), model)
                    except gc.AIError as exc:
                        st.error(f"❌ {exc}")
                try:
                    report_prompt = gc.load_prompt("report_v1")
                except gc.AIError as exc:
                    st.error(f"❌ {exc}")
                    st.stop()
                with st.spinner("Writing the report…"):
                    text, message = gc.generate_report(runner, stats, report_prompt)
                st.session_state["report"] = text
                st.session_state["report_message"] = message
            if st.session_state.get("report"):
                if st.session_state.get("report_message"):
                    st.warning(st.session_state["report_message"])
                st.markdown(st.session_state["report"])
                st.download_button("⬇️ Download report (.md)", st.session_state["report"].encode("utf-8"),
                                   file_name="weekly_hotspot_report.md", mime="text/markdown")

st.divider()
st.caption("Counts, ageing and filters are computed with pandas. The AI only classifies, translates "
           "and writes text. Names and phone numbers are removed before any text is sent to the API.")
