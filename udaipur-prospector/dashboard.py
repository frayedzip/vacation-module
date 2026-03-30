from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from config import OUTPUT_DIR


CSV_PATH = OUTPUT_DIR / "udaipur_prospects.csv"
PLATFORM_COLUMNS = [
    "on_booking_com",
    "on_airbnb",
    "on_makemytrip",
    "on_goibibo",
    "on_agoda",
    "on_google_hotels",
]


@st.cache_data
def load_data(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    dataframe = pd.read_csv(path)
    if "gap_reasons" in dataframe.columns:
        dataframe["gap_reasons"] = dataframe["gap_reasons"].fillna("[]").apply(lambda value: json.loads(value) if isinstance(value, str) else value)
    return dataframe


st.set_page_config(page_title="Udaipur Prospector", layout="wide")
st.title("Udaipur Vacation Rental Prospecting Dashboard")

df = load_data(CSV_PATH)
if df.empty:
    st.warning("No prospect data found. Run `python main.py` first.")
    st.stop()

with st.sidebar:
    st.header("Filters")
    locality_filter = st.multiselect("Locality", sorted(df["locality"].dropna().unique()), default=sorted(df["locality"].dropna().unique()))
    tier_filter = st.multiselect("Tier", sorted(df["priority_tier"].dropna().unique()), default=sorted(df["priority_tier"].dropna().unique()))
    gap_range = st.slider("Gap score", int(df["gap_score"].min()), int(df["gap_score"].max()), (int(df["gap_score"].min()), int(df["gap_score"].max())))
    selected_platforms = [column for column in PLATFORM_COLUMNS if st.checkbox(f"Has {column}", value=False)]

filtered = df[df["locality"].isin(locality_filter) & df["priority_tier"].isin(tier_filter)]
filtered = filtered[(filtered["gap_score"] >= gap_range[0]) & (filtered["gap_score"] <= gap_range[1])]
for platform in selected_platforms:
    filtered = filtered[filtered[platform] == True]

metric_a, metric_b, metric_c, metric_d = st.columns(4)
metric_a.metric("Total properties", len(filtered))
metric_b.metric("Tier 1 count", int((filtered["priority_tier"] == "Tier 1 — Hot").sum()))
metric_c.metric("Tier 2 count", int((filtered["priority_tier"] == "Tier 2 — Warm").sum()))
metric_d.metric("Platforms covered", int(filtered[PLATFORM_COLUMNS].any(axis=0).sum()))

st.subheader("Prospect Table")
display_columns = [
    "property_name",
    "locality",
    "priority_tier",
    "gap_score",
    "total_platforms",
    "average_rating",
    "total_reviews_all_platforms",
]
selection = None
try:
    selection = st.dataframe(
        filtered[display_columns],
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
    )
except TypeError:
    st.dataframe(filtered[display_columns], use_container_width=True, hide_index=True)

chart_col, locality_col = st.columns(2)
with chart_col:
    st.subheader("Gap Analysis")
    missing_platforms = pd.DataFrame(
        {
            "platform": PLATFORM_COLUMNS,
            "missing_count": [int((~filtered[column].fillna(False)).sum()) for column in PLATFORM_COLUMNS],
        }
    )
    st.bar_chart(missing_platforms.set_index("platform"))

with locality_col:
    st.subheader("Locality Heatmap")
    locality_summary = filtered.groupby("locality").agg(property_count=("property_name", "count"), avg_gap_score=("gap_score", "mean"))
    st.bar_chart(locality_summary)

selected_row = None
if selection and getattr(selection, "selection", None) and selection.selection.rows:
    selected_row = filtered.iloc[selection.selection.rows[0]]
elif not filtered.empty:
    property_name = st.selectbox("Property details", filtered["property_name"].fillna("Unnamed property"))
    selected_row = filtered[filtered["property_name"].fillna("Unnamed property") == property_name].iloc[0]

if selected_row is not None:
    st.subheader("Property Details")
    detail_col, reason_col = st.columns([2, 1])
    with detail_col:
        st.json({key: (value.tolist() if hasattr(value, "tolist") else value) for key, value in selected_row.to_dict().items()})
    with reason_col:
        st.write("Gap reasons")
        for reason in selected_row.get("gap_reasons", []):
            st.write(f"- {reason}")

st.download_button(
    "Export filtered results",
    data=filtered.to_csv(index=False).encode("utf-8"),
    file_name="udaipur_prospects_filtered.csv",
    mime="text/csv",
)
