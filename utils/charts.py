"""Reusable Plotly chart builders with consistent styling and missing-column guards."""

from typing import List, Optional

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from utils.metrics import calculate_funnel_metrics, get_placed_mask
from utils.schema import PALETTE, STATUS_COLOR_MAP


def _apply_clean_layout(
    fig: go.Figure,
    title: str,
    height: int = 400,
    bottom_margin: int = 58,
    legend_y: float = -0.18,
) -> go.Figure:
    """Apply clean corporate management-dashboard styling without title/legend overlap."""
    fig.update_layout(
        title=dict(
            text=title,
            font=dict(size=14, color=PALETTE["navy"]),
            x=0.0,
            xanchor="left",
            y=0.97,
            yanchor="top",
        ),
        height=height,
        margin=dict(l=16, r=42, t=54, b=bottom_margin),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(248,250,252,0.7)",
        font=dict(color="#1E293B", size=12),
        legend=dict(orientation="h", yanchor="top", y=legend_y, xanchor="center", x=0.5),
    )
    fig.update_xaxes(showgrid=False, linecolor=PALETTE["border"], automargin=True)
    fig.update_yaxes(gridcolor="#E2E8F0", zeroline=False, automargin=True)
    return fig


def build_dept_placement_chart(df: pd.DataFrame) -> Optional[go.Figure]:
    """Bar chart of placement percentage by Department."""
    if df.empty or "Department" not in df.columns or "Placement_Status" not in df.columns:
        return None

    work = df.dropna(subset=["Department"]).copy()
    if work.empty:
        return None

    work["_placed"] = get_placed_mask(work).astype(int)
    grouped = (
        work.groupby("Department", as_index=False)
        .agg(Total_Students=("_placed", "count"), Placed_Students=("_placed", "sum"))
    )
    grouped["Placement_Pct"] = (grouped["Placed_Students"] / grouped["Total_Students"] * 100.0).round(1)
    grouped = grouped.sort_values("Placement_Pct", ascending=True)

    fig = px.bar(
        grouped,
        x="Placement_Pct",
        y="Department",
        orientation="h",
        text=grouped["Placement_Pct"].map(lambda v: f"{v:.1f}%"),
        custom_data=["Placed_Students", "Total_Students"],
        color_discrete_sequence=[PALETTE["slate_blue"]],
    )
    fig.update_traces(
        textposition="outside",
        cliponaxis=False,
        hovertemplate=(
            "<b>%{y}</b><br>"
            "Placement Rate: %{x:.1f}%<br>"
            "Placed: %{customdata[0]} / %{customdata[1]}<extra></extra>"
        ),
    )
    fig.update_xaxes(title="Placement %", range=[0, 120])
    fig.update_yaxes(title="")
    return _apply_clean_layout(fig, "Placement % by Department")


def build_company_recruitment_chart(df: pd.DataFrame, top_n: int = 15) -> Optional[go.Figure]:
    """Horizontal bar chart of top recruiting companies by student count."""
    if df.empty or "Company_Name" not in df.columns:
        return None

    work = df.dropna(subset=["Company_Name"]).copy()
    if "Placement_Status" in work.columns:
        work = work[get_placed_mask(work)]
    if work.empty:
        return None

    has_pkg = "Package_LPA" in work.columns
    if has_pkg:
        grouped = (
            work.groupby("Company_Name", as_index=False)
            .agg(
                Hires=("Company_Name", "count"),
                Avg_Package_LPA=("Package_LPA", lambda s: s[s > 0].mean() if (s > 0).any() else float("nan")),
            )
        )
    else:
        grouped = work.groupby("Company_Name", as_index=False).agg(Hires=("Company_Name", "count"))
        grouped["Avg_Package_LPA"] = float("nan")

    grouped = grouped.sort_values(["Hires", "Company_Name"], ascending=[False, True]).head(top_n)
    grouped = grouped.sort_values("Hires", ascending=True)
    grouped["Avg_Pkg_Display"] = grouped["Avg_Package_LPA"].map(
        lambda v: f"₹{v:.2f} LPA" if pd.notna(v) else "N/A"
    )

    fig = px.bar(
        grouped,
        x="Hires",
        y="Company_Name",
        orientation="h",
        text="Hires",
        custom_data=["Avg_Pkg_Display"],
        color_discrete_sequence=[PALETTE["teal"]],
    )
    fig.update_traces(
        textposition="outside",
        cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>Students Hired: %{x}<br>Avg Package: %{customdata[0]}<extra></extra>",
    )
    max_hires = int(grouped["Hires"].max()) if not grouped.empty else 5
    fig.update_xaxes(title="Students Recruited", range=[0, max(5, max_hires * 1.18)])
    fig.update_yaxes(title="")
    return _apply_clean_layout(fig, f"Top {min(top_n, len(grouped))} Recruiting Companies", height=max(360, 28 * len(grouped) + 100))


def build_package_distribution_chart(df: pd.DataFrame) -> Optional[go.Figure]:
    """Histogram with box plot marginal showing Package_LPA distribution for placed students."""
    if df.empty or "Package_LPA" not in df.columns:
        return None

    work = df.copy()
    if "Placement_Status" in work.columns:
        work = work[get_placed_mask(work)]
    work = work[work["Package_LPA"].notna() & (work["Package_LPA"] > 0)]
    if work.empty:
        return None

    fig = px.histogram(
        work,
        x="Package_LPA",
        nbins=min(20, max(6, int(len(work) ** 0.5))),
        marginal="box",
        color_discrete_sequence=[PALETTE["navy"]],
    )
    fig.update_traces(marker_line_color="white", marker_line_width=1, selector=dict(type="histogram"))
    fig.update_xaxes(title="Compensation Package (LPA)")
    fig.update_yaxes(title="Student Count", row=1, col=1)
    return _apply_clean_layout(fig, "Compensation Package Distribution (Placed Students)")


def build_avg_package_by_dept_chart(df: pd.DataFrame, stat: str = "Average") -> Optional[go.Figure]:
    """Bar chart comparing Average or Median package (LPA) across departments."""
    if df.empty or "Department" not in df.columns or "Package_LPA" not in df.columns:
        return None

    work = df.dropna(subset=["Department"]).copy()
    if "Placement_Status" in work.columns:
        work = work[get_placed_mask(work)]
    work = work[work["Package_LPA"].notna() & (work["Package_LPA"] > 0)]
    if work.empty:
        return None

    target_col = "Median_Package" if stat == "Median" else "Avg_Package"
    grouped = (
        work.groupby("Department", as_index=False)
        .agg(
            Avg_Package=("Package_LPA", "mean"),
            Median_Package=("Package_LPA", "median"),
            Count=("Package_LPA", "count"),
        )
        .sort_values(target_col, ascending=True)
    )

    fig = px.bar(
        grouped,
        x=target_col,
        y="Department",
        orientation="h",
        text=grouped[target_col].map(lambda v: f"₹{v:.2f}"),
        custom_data=["Avg_Package", "Median_Package", "Count"],
        color_discrete_sequence=[PALETTE["amber"]],
    )
    fig.update_traces(
        textposition="outside",
        cliponaxis=False,
        hovertemplate=(
            "<b>%{y}</b><br>"
            "Average Package: ₹%{customdata[0]:.2f} LPA<br>"
            "Median Package: ₹%{customdata[1]:.2f} LPA<br>"
            "Placed Count: %{customdata[2]}<extra></extra>"
        ),
    )
    max_pkg = float(grouped[target_col].max()) if not grouped.empty else 10.0
    fig.update_xaxes(title=f"{stat} Package (LPA)", range=[0, max_pkg * 1.24])
    fig.update_yaxes(title="")
    return _apply_clean_layout(fig, f"{stat} Package by Department (LPA)")


def build_status_distribution_chart(df: pd.DataFrame) -> Optional[go.Figure]:
    """Donut chart of Placement_Status distribution."""
    if df.empty or "Placement_Status" not in df.columns:
        return None

    counts = df["Placement_Status"].fillna("Unspecified").value_counts().reset_index()
    counts.columns = ["Placement_Status", "Count"]
    if counts.empty:
        return None

    fig = px.pie(
        counts,
        names="Placement_Status",
        values="Count",
        hole=0.52,
        color="Placement_Status",
        color_discrete_map=STATUS_COLOR_MAP,
    )
    fig.update_traces(textposition="inside", textinfo="percent+value")
    return _apply_clean_layout(fig, "Placement Status Mix", bottom_margin=64, legend_y=-0.08)


def build_funnel_conversion_chart(df: pd.DataFrame) -> Optional[go.Figure]:
    """Recruitment funnel bar chart across available stages."""
    funnel = calculate_funnel_metrics(df)
    stages = [
        ("Applications Sent", funnel["applications"]),
        ("Shortlists", funnel["shortlists"]),
        ("Interviews Attended", funnel["interviews"]),
        ("Offers Received", funnel["offers"]),
    ]
    available = [(name, val) for name, val in stages if val is not None]
    if not available:
        return None

    stage_df = pd.DataFrame(available, columns=["Stage", "Total"])
    colors = [PALETTE["navy"], PALETTE["slate_blue"], PALETTE["sky"], PALETTE["teal"]][: len(stage_df)]

    fig = go.Figure(
        go.Bar(
            x=stage_df["Stage"],
            y=stage_df["Total"],
            text=stage_df["Total"].map(lambda v: f"{v:,}"),
            textposition="outside",
            marker_color=colors,
            hovertemplate="<b>%{x}</b><br>Total Count: %{y:,}<extra></extra>",
        )
    )
    max_val = float(stage_df["Total"].max()) if not stage_df.empty else 10.0
    fig.update_yaxes(title="Cumulative Count", range=[0, max(10.0, max_val * 1.18)])
    fig.update_xaxes(title="")
    return _apply_clean_layout(fig, "Campus Recruitment Funnel Volume")


def build_stage_conversion_by_dept_chart(df: pd.DataFrame) -> Optional[go.Figure]:
    """Grouped bar chart of stage-to-stage conversion rates by Department (or overall)."""
    required = ["Applications_Sent", "Shortlists", "Interviews_Attended", "Offers_Received"]
    present = [c for c in required if c in df.columns]
    if df.empty or len(present) < 2:
        return None

    if "Department" in df.columns and df["Department"].dropna().nunique() > 0:
        rows = []
        for dept, sub in df.dropna(subset=["Department"]).groupby("Department"):
            fm = calculate_funnel_metrics(sub)
            rows.append(
                {
                    "Department": dept,
                    "App → Shortlist (%)": fm["app_to_shortlist_pct"],
                    "Shortlist → Interview (%)": fm["shortlist_to_interview_pct"],
                    "Interview → Offer (%)": fm["interview_to_offer_pct"],
                }
            )
        conv_df = pd.DataFrame(rows)
        melted = conv_df.melt(id_vars="Department", var_name="Conversion_Stage", value_name="Rate_Pct").dropna()
        if melted.empty:
            return None

        fig = px.bar(
            melted,
            x="Department",
            y="Rate_Pct",
            color="Conversion_Stage",
            barmode="group",
            color_discrete_sequence=[PALETTE["navy"], PALETTE["sky"], PALETTE["teal"]],
        )
        fig.update_traces(hovertemplate="<b>%{x}</b><br>%{fullData.name}: %{y:.1f}%<extra></extra>")
        fig.update_yaxes(title="Conversion Rate (%)", range=[0, 108])
        fig.update_xaxes(title="")
        return _apply_clean_layout(
            fig,
            "Conversion Rates by Department",
            height=440,
            bottom_margin=78,
            legend_y=-0.24,
        )

    # Fallback: overall conversion bars if Department is absent
    fm = calculate_funnel_metrics(df)
    overall = [
        ("App → Shortlist", fm["app_to_shortlist_pct"]),
        ("Shortlist → Interview", fm["shortlist_to_interview_pct"]),
        ("Interview → Offer", fm["interview_to_offer_pct"]),
    ]
    overall = [(k, v) for k, v in overall if v is not None]
    if not overall:
        return None
    odf = pd.DataFrame(overall, columns=["Stage", "Rate_Pct"])
    fig = px.bar(
        odf,
        x="Stage",
        y="Rate_Pct",
        text=odf["Rate_Pct"].map(lambda v: f"{v:.1f}%"),
        color_discrete_sequence=[PALETTE["slate_blue"]],
    )
    fig.update_traces(textposition="outside")
    fig.update_yaxes(title="Conversion Rate (%)", range=[0, 108])
    fig.update_xaxes(title="")
    return _apply_clean_layout(fig, "Overall Stage-to-Stage Conversion Rates")


def build_yearly_trend_chart(df: pd.DataFrame) -> Optional[go.Figure]:
    """Dual-axis trend chart of Placement % and Average Package (LPA) across Graduation_Year."""
    if df.empty or "Graduation_Year" not in df.columns or "Placement_Status" not in df.columns:
        return None

    work = df.dropna(subset=["Graduation_Year"]).copy()
    if work.empty:
        return None

    work["_year"] = work["Graduation_Year"].astype(int)
    work["_placed"] = get_placed_mask(work).astype(int)

    has_pkg = "Package_LPA" in work.columns
    rows = []
    for yr, sub in work.groupby("_year"):
        total = len(sub)
        placed = int(sub["_placed"].sum())
        pct = (placed / total * 100.0) if total > 0 else 0.0
        avg_pkg = float("nan")
        if has_pkg:
            pkgs = sub.loc[sub["_placed"] == 1, "Package_LPA"].dropna()
            pkgs = pkgs[pkgs > 0]
            if not pkgs.empty:
                avg_pkg = float(pkgs.mean())
        rows.append(
            {
                "Year": str(yr),
                "Total": total,
                "Placed": placed,
                "Placement_Pct": round(pct, 1),
                "Avg_Package_LPA": round(avg_pkg, 2) if pd.notna(avg_pkg) else None,
            }
        )

    trend_df = pd.DataFrame(rows).sort_values("Year")
    if trend_df.empty:
        return None

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=trend_df["Year"],
            y=trend_df["Placement_Pct"],
            name="Placement %",
            text=trend_df["Placement_Pct"].map(lambda v: f"{v:.1f}%"),
            textposition="outside",
            cliponaxis=False,
            marker_color=PALETTE["slate_blue"],
            customdata=list(zip(trend_df["Placed"], trend_df["Total"])),
            hovertemplate=(
                "<b>Class of %{x}</b><br>"
                "Placement Rate: %{y:.1f}%<br>"
                "Placed: %{customdata[0]} / %{customdata[1]}<extra></extra>"
            ),
        ),
        secondary_y=False,
    )

    if trend_df["Avg_Package_LPA"].notna().any():
        fig.add_trace(
            go.Scatter(
                x=trend_df["Year"],
                y=trend_df["Avg_Package_LPA"],
                name="Avg Package (LPA)",
                mode="lines+markers+text",
                text=trend_df["Avg_Package_LPA"].map(lambda v: f"₹{v:.1f}" if pd.notna(v) else ""),
                textposition="top center",
                line=dict(color=PALETTE["amber"], width=3),
                marker=dict(size=9),
                hovertemplate="<b>Class of %{x}</b><br>Avg Package: ₹%{y:.2f} LPA<extra></extra>",
            ),
            secondary_y=True,
        )

    fig.update_yaxes(title_text="Placement Rate (%)", range=[0, 118], secondary_y=False, gridcolor="#E2E8F0")
    if trend_df["Avg_Package_LPA"].notna().any():
        max_p = float(trend_df["Avg_Package_LPA"].dropna().max())
        fig.update_yaxes(title_text="Avg Package (LPA)", range=[0, max(10.0, max_p * 1.28)], secondary_y=True, showgrid=False)
    fig.update_xaxes(title="Graduation Year", type="category")
    return _apply_clean_layout(fig, "Cohort Trend by Graduation Year", height=390, bottom_margin=64, legend_y=-0.2)


def build_performance_scatter_chart(
    df: pd.DataFrame, x_col: str, y_col: str
) -> Optional[go.Figure]:
    """Interactive scatter plot exploring relationships between two numeric metrics."""
    if df.empty or x_col not in df.columns or y_col not in df.columns:
        return None

    cols = [x_col, y_col]
    for opt in ("Placement_Status", "Student_ID", "Department", "Company_Name"):
        if opt in df.columns and opt not in cols:
            cols.append(opt)

    work = df[cols].dropna(subset=[x_col, y_col]).copy()
    if work.empty:
        return None

    work[x_col] = work[x_col].astype(float)
    work[y_col] = work[y_col].astype(float)
    if y_col == "Package_LPA":
        work = work[work[y_col] > 0]
    if x_col == "Package_LPA":
        work = work[work[x_col] > 0]
    if work.empty:
        return None

    hover_cols: List[str] = [c for c in ("Student_ID", "Department", "Company_Name") if c in work.columns]
    color_col = "Placement_Status" if "Placement_Status" in work.columns else None

    fig = px.scatter(
        work,
        x=x_col,
        y=y_col,
        color=color_col,
        color_discrete_map=STATUS_COLOR_MAP if color_col else None,
        hover_data=hover_cols,
        opacity=0.82,
    )
    fig.update_traces(marker=dict(size=8, line=dict(width=0.6, color="white")))
    fig.update_xaxes(title=x_col)
    fig.update_yaxes(title=y_col)
    return _apply_clean_layout(
        fig,
        f"{x_col} vs. {y_col} Explorer",
        height=400,
        bottom_margin=66,
        legend_y=-0.2,
    )
