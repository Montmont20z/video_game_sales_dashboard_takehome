"""Streamlit dashboard for the Video Game Sales Analytics application."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Ensure project root is on sys.path
project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root))

from database import DB_PATH, create_schema, get_connection, import_csv
from queries import (
    get_best_combination,
    get_best_genre_per_platform_region,
    get_filter_options,
    get_popular_games,
    get_sales_by_genre,
    get_sales_by_platform,
    get_sales_by_region,
    get_sales_summary,
    get_sales_trend_by_year,
)

st.set_page_config(
    page_title="Video Game Sales Dashboard",
    page_icon="🎮",
    layout="wide",
)

st.title("🎮 Video Game Sales Analytics Dashboard")


@st.cache_resource
def init_db() -> None:
    """Ensure the database exists and has the schema."""
    if not DB_PATH.exists():
        csv_path = Path("data/raw/vgsales.csv")
        if csv_path.exists():
            result = import_csv(csv_path)
            st.toast(
                f"Database created: {result['inserted']} rows imported.",
                icon="✅",
            )
        else:
            st.error(
                f"Database not found and CSV missing at {csv_path}. "
                "Run `python -m scripts.import_data` first."
            )
            st.stop()
    else:
        conn = get_connection()
        try:
            create_schema(conn)
        finally:
            conn.close()


init_db()


@st.cache_data
def load_filter_options() -> dict:
    conn = get_connection()
    try:
        return get_filter_options(conn)
    finally:
        conn.close()

options = load_filter_options()


def reset_filters():
    st.session_state["genre_filter"] = options["genres"]
    st.session_state["platform_filter"] = options["platforms"]
    st.session_state["region_filter"] = options["regions"]
    st.session_state["year_range"] = (
        options["year_min"],
        options["year_max"],
    )


with st.sidebar:
    st.header("Filters")
    selected_genres = st.multiselect(
        "Genre",
        options=options["genres"],
        default=options["genres"],
        key="genre_filter",
    )
    selected_platforms = st.multiselect(
        "Platform",
        options=options["platforms"],
        default=options["platforms"],
        key="platform_filter",
    )
    selected_regions = st.multiselect(
        "Region",
        options=options["regions"],
        default=options["regions"],
        key="region_filter",
    )
    year_min, year_max = st.slider(
        "Year Range",
        min_value=options["year_min"],
        max_value=options["year_max"],
        value=(options["year_min"], options["year_max"]),
        key="year_range",
    )
    st.button("Reset Filters", on_click=reset_filters)

filters = {
    "genre": selected_genres if selected_genres else [],
    "platform": selected_platforms if selected_platforms else [],
    "regions": selected_regions if selected_regions else [],
    "release_year_start": year_min,
    "release_year_end": year_max,
}

# ---------------------------------------------------------------------------
# Sales Overview — KPI cards
# ---------------------------------------------------------------------------

st.header("Sales Overview")

conn = get_connection()
try:
    summary = get_sales_summary(conn, filters)
finally:
    conn.close()

col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric("Total Sales (M units)", f"{summary['total_sales']:.2f}")
with col2:
    st.metric("Games", summary["game_count"])
with col3:
    st.metric("Platforms", summary["platform_count"])
with col4:
    if summary["top_game_name"]:
        st.metric(
            "Top Game",
            f"{summary['top_game_name']}\n({summary['top_game_sales']:.2f}M)",
        )
    else:
        st.metric("Top Game", "No data")

        st.metric("Top Game", "No data")

# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------

st.subheader("Sales by Genre")
conn = get_connection()
try:
    genre_df = get_sales_by_genre(conn, filters)
finally:
    conn.close()

if not genre_df.empty:
    fig = px.bar(
        genre_df,
        x="genre",
        y="total_sales",
        text="total_sales",
        labels={"total_sales": "Sales (M units)"},
    )
    fig.update_traces(texttemplate="%{text:.2f}", textposition="outside")
    fig.update_layout(xaxis_tickangle=-45)
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No data matches the current filters.")

st.subheader("Sales by Platform")
conn = get_connection()
try:
    platform_df = get_sales_by_platform(conn, filters)
finally:
    conn.close()

if not platform_df.empty:
    fig = px.bar(
        platform_df,
        x="platform",
        y="total_sales",
        text="total_sales",
        labels={"total_sales": "Sales (M units)"},
    )
    fig.update_traces(texttemplate="%{text:.2f}", textposition="outside")
    fig.update_layout(xaxis_tickangle=-45)
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No data matches the current filters.")

st.subheader("Sales Over Time")
conn = get_connection()
try:
    trend_df = get_sales_trend_by_year(conn, filters)
finally:
    conn.close()

if not trend_df.empty:
    fig = px.line(
        trend_df,
        x="release_year",
        y="total_sales",
        labels={"total_sales": "Sales (M units)", "release_year": "Year"},
        markers=True,
    )
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No data matches the current filters.")

st.subheader("Sales by Region")
conn = get_connection()
try:
    region_df = get_sales_by_region(conn, filters)
finally:
    conn.close()

if not region_df.empty:
    fig = px.bar(
        region_df,
        x="region",
        y="total_sales",
        text="total_sales",
        labels={"total_sales": "Sales (M units)"},
    )
    fig.update_traces(texttemplate="%{text:.2f}", textposition="outside")
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No data matches the current filters.")

    st.info("No data matches the current filters.")

# ---------------------------------------------------------------------------
# Popular Games
# ---------------------------------------------------------------------------

st.subheader("Popular Games")
conn = get_connection()
try:
    popular_df = get_popular_games(conn, filters, limit=10)
finally:
    conn.close()

if not popular_df.empty:
    st.dataframe(popular_df, use_container_width=True, hide_index=True)
else:
    st.info("No data matches the current filters.")

# ---------------------------------------------------------------------------
# Recommendations
# ---------------------------------------------------------------------------

st.header("Recommendations")

st.subheader("Best Genre per Platform and Region")
conn = get_connection()
try:
    best_genre_df = get_best_genre_per_platform_region(conn, filters)
finally:
    conn.close()

if not best_genre_df.empty:
    st.dataframe(
        best_genre_df.rename(columns={"best_genre": "Best Genre"}),
        use_container_width=True,
        hide_index=True,
    )
else:
    st.info("No data matches the current filters.")

st.subheader("Best Historical Genre / Platform / Region Combination")
conn = get_connection()
try:
    best_combo_df = get_best_combination(conn, filters, limit=10)
finally:
    conn.close()

if not best_combo_df.empty:
    st.dataframe(best_combo_df, use_container_width=True, hide_index=True)
else:
    st.info("No data matches the current filters.")
