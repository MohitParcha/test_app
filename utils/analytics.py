"""Student performance statistical comparisons and visualizations."""

from typing import List, Optional, Tuple

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from utils.metrics import get_placed_mask
from utils.schema import PALETTE, PERFORMANCE_INDICATORS, STATUS_COLOR_MAP


def compute_performance_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Compute Placed vs Not Placed descriptive statistics and point-biserial correlations."""
    if df.empty or "Placement_Status" not in df.columns:
        return pd.DataFrame()

    # Restrict correlation comparison to Placed vs Not Placed (exclude Opted Out)
    status_norm = df["Placement_Status"].fillna("").astype(str).str.strip().str.lower()
    comp_df = df[status_norm.isin(["placed", "not placed"])].copy()
    if comp_df.empty:
        return pd.DataFrame()

    comp_df["_is_placed"] = (status_norm.loc[comp_df.index] == "placed").astype(float)

    rows: List[dict] = []
    for col, desc in PERFORMANCE_INDICATORS.items():
        if col not in comp_df.columns:
            continue
        valid = comp_df[[col, "_is_placed"]].dropna()
        if len(valid) < 3:
            continue

        placed_vals = valid.loc[valid["_is_placed"] == 1.0, col].astype(float)
        not_placed_vals = valid.loc[valid["_is_placed"] == 0.0, col].astype(float)

        placed_mean = float(placed_vals.mean()) if not placed_vals.empty else np.nan
        not_placed_mean = float(not_placed_vals.mean()) if not not_placed_vals.empty else np.nan
        diff = placed_mean - not_placed_mean if pd.notna(placed_mean) and pd.notna(not_placed_mean) else np.nan

        if valid[col].astype(float).std(ddof=0) > 0 and valid["_is_placed"].std(ddof=0) > 0:
            corr = float(valid[col].astype(float).corr(valid["_is_placed"]))
        else:
            corr = np.nan

        rows.append(
            {
                "Indicator": col,
                "Description": desc,
                "Sample_Size": int(len(valid)),
                "Placed_Mean": round(placed_mean, 2) if pd.notna(placed_mean) else np.nan,
                "Not_Placed_Mean": round(not_placed_mean, 2) if pd.notna(not_placed_mean) else np.nan,
                "Mean_Difference": round(diff, 2) if pd.notna(diff) else np.nan,
                "Correlation_r": round(corr, 3) if pd.notna(corr) else np.nan,
            }
        )

    summary = pd.DataFrame(rows)
    if not summary.empty and "Correlation_r" in summary.columns:
        summary = summary.sort_values(by="Correlation_r", key=lambda s: s.abs(), ascending=False, na_position="last")
    return summary.reset_index(drop=True)


def build_correlation_chart(summary_df: pd.DataFrame) -> Optional[go.Figure]:
    """Horizontal bar chart of observed correlation (r) with placement outcome."""
    if summary_df.empty or "Correlation_r" not in summary_df.columns:
        return None

    plot_df = summary_df.dropna(subset=["Correlation_r"]).copy()
    if plot_df.empty:
        return None

    plot_df = plot_df.sort_values("Correlation_r", ascending=True)
    colors = [PALETTE["teal"] if val >= 0 else PALETTE["crimson"] for val in plot_df["Correlation_r"]]

    fig = go.Figure(
        go.Bar(
            x=plot_df["Correlation_r"],
            y=plot_df["Indicator"],
            orientation="h",
            marker_color=colors,
            text=plot_df["Correlation_r"].map(lambda v: f"{v:+.3f}"),
            textposition="outside",
            cliponaxis=False,
            hovertemplate="<b>%{y}</b><br>Observed Correlation (r): %{x:+.3f}<extra></extra>",
        )
    )
    fig.update_layout(
        title=dict(
            text="Correlation (r) with Placement (Not Causation)",
            font=dict(size=14, color=PALETTE["navy"]),
            x=0.0,
            xanchor="left",
        ),
        height=370,
        margin=dict(l=16, r=48, t=54, b=42),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(248,250,252,0.7)",
    )
    fig.update_xaxes(title="Point-Biserial Correlation (r)", range=[-1.15, 1.15], zeroline=True, zerolinecolor="#94A3B8", automargin=True)
    fig.update_yaxes(title="", gridcolor="#E2E8F0", automargin=True)
    return fig


def build_indicator_charts(
    df: pd.DataFrame, indicator: str
) -> Tuple[Optional[go.Figure], Optional[go.Figure]]:
    """Build (1) outcome distribution box plot and (2) binned placement-rate bar chart for an indicator."""
    if df.empty or indicator not in df.columns or "Placement_Status" not in df.columns:
        return None, None

    work = df[[indicator, "Placement_Status"]].dropna(subset=[indicator, "Placement_Status"]).copy()
    if work.empty:
        return None, None

    work[indicator] = work[indicator].astype(float)

    # 1. Distribution box plot across Placement_Status
    box_fig = px.box(
        work,
        x="Placement_Status",
        y=indicator,
        color="Placement_Status",
        color_discrete_map=STATUS_COLOR_MAP,
        points="outliers",
    )
    box_fig.update_layout(
        title=dict(text=f"{indicator} by Placement Status", font=dict(size=14, color=PALETTE["navy"]), x=0.0),
        height=370,
        showlegend=False,
        margin=dict(l=16, r=28, t=54, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(248,250,252,0.7)",
    )
    box_fig.update_xaxes(title="", automargin=True)
    box_fig.update_yaxes(title=indicator, gridcolor="#E2E8F0", automargin=True)

    # 2. Binned / discrete placement rate bar chart
    work["_placed"] = get_placed_mask(work).astype(int)
    unique_vals = work[indicator].nunique()

    if unique_vals <= 7:
        work["Band"] = work[indicator].map(lambda v: str(int(v)) if float(v).is_integer() else f"{v:.1f}")
        grouped = (
            work.groupby([indicator, "Band"], as_index=False)
            .agg(Total=("_placed", "count"), Placed=("_placed", "sum"))
            .sort_values(indicator)
        )
    else:
        n_bins = min(5, max(2, unique_vals))
        try:
            work["Band_Interval"] = pd.qcut(work[indicator], q=n_bins, duplicates="drop")
            grouped = (
                work.groupby("Band_Interval", observed=False, as_index=False)
                .agg(Total=("_placed", "count"), Placed=("_placed", "sum"))
                .sort_values("Band_Interval")
            )
            grouped["Band"] = grouped["Band_Interval"].astype(str)
        except Exception:
            return box_fig, None

    grouped["Placement_Rate_Pct"] = (grouped["Placed"] / grouped["Total"] * 100.0).round(1)

    rate_fig = px.bar(
        grouped,
        x="Band",
        y="Placement_Rate_Pct",
        text=grouped["Placement_Rate_Pct"].map(lambda v: f"{v:.1f}%"),
        custom_data=["Placed", "Total"],
        color_discrete_sequence=[PALETTE["slate_blue"]],
    )
    rate_fig.update_traces(
        textposition="outside",
        cliponaxis=False,
        hovertemplate=(
            f"<b>{indicator}: %{{x}}</b><br>"
            "Observed Placement Rate: %{y:.1f}%<br>"
            "Placed: %{customdata[0]} / %{customdata[1]}<extra></extra>"
        ),
    )
    rate_fig.update_layout(
        title=dict(text=f"Placement Rate by {indicator} Band", font=dict(size=14, color=PALETTE["navy"]), x=0.0),
        height=370,
        margin=dict(l=16, r=28, t=54, b=46),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(248,250,252,0.7)",
    )
    rate_fig.update_xaxes(title=f"{indicator} Group", automargin=True)
    rate_fig.update_yaxes(title="Observed Placement Rate (%)", range=[0, 116], gridcolor="#E2E8F0", automargin=True)

    return box_fig, rate_fig
