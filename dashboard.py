"""
Gold Layer Analytics Dashboard
==============================
Streamlit dashboard that loads the Gold-layer matched product data from S3
and visualizes Amazon vs Walmart price comparisons with interactive filters.

Environment variables (loaded from .env):
    AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION, SILVER_BUCKET_NAME
"""

import os
import re

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import s3fs
import streamlit as st
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Gold Layer Analytics",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
load_dotenv()

AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_REGION = os.getenv("AWS_REGION", "eu-north-1")
SILVER_BUCKET_NAME = os.getenv("SILVER_BUCKET_NAME")

GOLD_PREFIX = "gold/"

KNOWN_BRANDS = [
    "HP", "Lenovo", "Dell", "ASUS", "Acer", "Apple", "MSI",
    "Samsung", "Microsoft", "Razer", "LG", "Gateway",
]

CHEAPER_COLORS = {
    "Amazon 🟠": "#FF9900",
    "Walmart 🔵": "#0071CE",
    "Tie ⚪": "#808080",
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _extract_brand(title: str) -> str:
    """Extract a known laptop brand from a product title. Returns 'Other' if none found."""
    if not isinstance(title, str):
        return "Other"
    title_upper = title.upper()
    for brand in KNOWN_BRANDS:
        pattern = rf"\b{re.escape(brand.upper())}\b"
        if re.search(pattern, title_upper):
            return brand
    return "Other"


def _classify_cheaper(row: pd.Series) -> str:
    """Determine which store offers the lower price for a matched product."""
    amazon_price = row.get("amazon_price")
    walmart_price = row.get("walmart_price")

    if pd.isna(amazon_price) or pd.isna(walmart_price):
        return "Tie ⚪"
    if walmart_price < amazon_price:
        return "Walmart 🔵"
    if amazon_price < walmart_price:
        return "Amazon 🟠"
    return "Tie ⚪"


def _highlight_cheaper(row: pd.Series) -> list:
    """Apply row background color based on Cheaper_Store value."""
    store = row.get("Cheaper_Store", "")
    if "Amazon" in store:
        style = "background-color: #4A2E00; color: white;"
    elif "Walmart" in store:
        style = "background-color: #002244; color: white;"
    else:
        style = ""
    return [style] * len(row)


# ---------------------------------------------------------------------------
# Data loader
# ---------------------------------------------------------------------------
@st.cache_data(ttl=600)
def load_gold_data(bucket: str, prefix: str = GOLD_PREFIX) -> pd.DataFrame | None:
    """
    Find the most recent Parquet file under the Gold prefix in S3 and load it.

    Returns
    -------
    pd.DataFrame or None
        The Gold DataFrame with added ``Cheaper_Store`` and ``Brand`` columns,
        or None if no data is found.
    """
    fs = s3fs.S3FileSystem(
        key=AWS_ACCESS_KEY_ID,
        secret=AWS_SECRET_ACCESS_KEY,
        client_kwargs={"region_name": AWS_REGION},
    )

    s3_path = f"s3://{bucket}/{prefix}"
    files = fs.glob(f"{s3_path}*.parquet")

    if not files:
        return None

    latest_file = max(files, key=lambda f: fs.info(f)["LastModified"])

    df = pd.read_parquet(latest_file, filesystem=fs, engine="pyarrow")

    df["Cheaper_Store"] = df.apply(_classify_cheaper, axis=1)
    df["Brand"] = df["amazon_title"].apply(_extract_brand)
    return df


# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------
if not SILVER_BUCKET_NAME:
    st.error(
        "SILVER_BUCKET_NAME is not configured. Set it in the environment or "
        "in a local .env file before starting the dashboard."
    )
    st.stop()

df = load_gold_data(SILVER_BUCKET_NAME)

# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
st.title("Amazon vs Walmart: Matched Laptops Analysis")

if df is None or df.empty:
    st.warning(
        "No Gold-layer data found. Please ensure the `gold_etl.py` pipeline "
        f"has been run and Parquet files exist in s3://{SILVER_BUCKET_NAME}/{GOLD_PREFIX}"
    )
    st.stop()

# ---------------------------------------------------------------------------
# Sidebar Filters
# ---------------------------------------------------------------------------
st.sidebar.header("Filters & Slicers")

all_brands = ["All"] + sorted(df["Brand"].unique().tolist())
selected_brand = st.sidebar.selectbox(
    "Select Brand",
    options=all_brands,
)

all_cheaper = ["All"] + sorted(df["Cheaper_Store"].unique().tolist())
selected_cheaper = st.sidebar.selectbox(
    "Cheaper Store",
    options=all_cheaper,
)

# ---------------------------------------------------------------------------
# Apply filters
# ---------------------------------------------------------------------------
df_filtered = df.copy()

if selected_brand != "All":
    df_filtered = df_filtered[df_filtered["Brand"] == selected_brand]

if selected_cheaper != "All":
    df_filtered = df_filtered[df_filtered["Cheaper_Store"] == selected_cheaper]

st.sidebar.caption(f"Showing {len(df_filtered):,} of {len(df):,} matched pairs")

# ---------------------------------------------------------------------------
# KPI Metrics
# ---------------------------------------------------------------------------
amazon_cheaper = (df_filtered["Cheaper_Store"] == "Amazon 🟠").sum()
walmart_cheaper = (df_filtered["Cheaper_Store"] == "Walmart 🔵").sum()
avg_price_diff = df_filtered["price_difference"].abs().mean()

col1, col2, col3, col4 = st.columns(4)
col1.metric("Matched Laptops", f"{len(df_filtered):,}")
col2.metric("Amazon is Cheaper", f"{amazon_cheaper:,}")
col3.metric("Walmart is Cheaper", f"{walmart_cheaper:,}")
col4.metric("Avg Price Diff", f"${avg_price_diff:,.2f}")

st.divider()

# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------
chart_col1, chart_col2 = st.columns(2)

with chart_col1:
    st.subheader("Win Rate: Amazon vs Walmart")

    cheaper_counts = df_filtered["Cheaper_Store"].value_counts().reset_index()
    cheaper_counts.columns = ["Store", "Count"]

    fig_donut = go.Figure(
        data=[
            go.Pie(
                labels=cheaper_counts["Store"],
                values=cheaper_counts["Count"],
                hole=0.4,
                marker=dict(
                    colors=[CHEAPER_COLORS.get(s, "#808080") for s in cheaper_counts["Store"]],
                    line=dict(color="rgba(0,0,0,0)", width=0),
                ),
                textinfo="label+percent",
                textfont=dict(size=13),
            )
        ]
    )
    fig_donut.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=30, b=10, l=10, r=10),
        showlegend=False,
    )
    st.plotly_chart(fig_donut, use_container_width=True)

with chart_col2:
    st.subheader("Price Comparison (Below line = Amazon is cheaper)")

    max_val = max(
        df_filtered["amazon_price"].max(),
        df_filtered["walmart_price"].max(),
    ) * 1.05

    fig_scatter = px.scatter(
        df_filtered,
        x="amazon_price",
        y="walmart_price",
        color="Brand",
        hover_data=["amazon_title", "walmart_title", "match_score"],
        labels={
            "amazon_price": "Amazon Price (USD)",
            "walmart_price": "Walmart Price (USD)",
        },
        opacity=0.75,
    )
    fig_scatter.update_traces(marker=dict(size=9, line=dict(width=0)))

    fig_scatter.add_trace(
        go.Scatter(
            x=[0, max_val],
            y=[0, max_val],
            mode="lines",
            name="Price Parity (x=y)",
            line=dict(color="white", dash="dash", width=1.5),
            showlegend=True,
        )
    )

    fig_scatter.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=30, b=10, l=10, r=10),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
        ),
        xaxis=dict(tickprefix="$"),
        yaxis=dict(tickprefix="$"),
    )
    st.plotly_chart(fig_scatter, use_container_width=True)

st.divider()

# ---------------------------------------------------------------------------
# Product Comparison Table
# ---------------------------------------------------------------------------
st.subheader("Product vs Product Comparison")

display_columns = [
    "Brand",
    "amazon_title",
    "walmart_title",
    "match_score",
    "amazon_price",
    "walmart_price",
    "price_difference",
    "Cheaper_Store",
]
df_display = df_filtered[display_columns].copy()

styled_df = df_display.style.apply(_highlight_cheaper, axis=1).format(
    {
        "amazon_price": "${:,.2f}",
        "walmart_price": "${:,.2f}",
        "price_difference": "${:,.2f}",
        "match_score": "{:.0f}",
    },
    na_rep="-",
)

st.dataframe(
    styled_df,
    use_container_width=True,
    hide_index=True,
    height=700,
    column_config={
        "Brand": st.column_config.TextColumn("Brand", width="small"),
        "amazon_title": st.column_config.TextColumn("Amazon Title", width="medium"),
        "walmart_title": st.column_config.TextColumn("Walmart Title", width="medium"),
        "match_score": st.column_config.NumberColumn("Match %", format="%.0f", width="small"),
        "amazon_price": st.column_config.NumberColumn("Amazon Price", format="$%.2f", width="small"),
        "walmart_price": st.column_config.NumberColumn("Walmart Price", format="$%.2f", width="small"),
        "price_difference": st.column_config.NumberColumn("Price Diff", format="$%.2f", width="small"),
        "Cheaper_Store": st.column_config.TextColumn("Cheaper Store", width="small"),
    },
)
