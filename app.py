"""Campus Placement Intelligence System - Main Streamlit Application."""

from typing import List

import pandas as pd
import streamlit as st

from utils.analytics import (
    build_correlation_chart,
    build_indicator_charts,
    compute_performance_summary,
)
from utils.charts import (
    build_avg_package_by_dept_chart,
    build_company_recruitment_chart,
    build_dept_placement_chart,
    build_funnel_conversion_chart,
    build_package_distribution_chart,
    build_performance_scatter_chart,
    build_stage_conversion_by_dept_chart,
    build_status_distribution_chart,
    build_yearly_trend_chart,
)
from utils.data_loader import (
    SAMPLE_DATA_PATH,
    ValidationReport,
    load_sample_dataset,
    read_csv_safely,
    validate_and_clean_dataset,
)
from utils.insights import generate_management_insights
from utils.metrics import (
    calculate_executive_kpis,
    calculate_funnel_metrics,
    format_inr,
    format_int,
    format_lpa,
    format_pct,
    get_placed_mask,
)
from utils.schema import METRIC_GLOSSARY, PALETTE, PERFORMANCE_INDICATORS
from utils.what_if import (
    build_what_if_comparison_chart,
    compute_baseline_what_if,
    simulate_what_if_scenario,
)

NO_COMPANY_LABEL = "(No Company / Unplaced)"

st.set_page_config(
    page_title="Campus Placement Intelligence System",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)


def inject_custom_css() -> None:
    """Apply clean business-school management dashboard styling."""
    st.markdown(
        f"""
        <style>
            [data-testid="stMainBlockContainer"],
            .stMainBlockContainer,
            .block-container {{
                padding-top: 4.25rem !important;
                padding-bottom: 2.5rem !important;
            }}
            .cpi-header {{
                border-bottom: 2px solid {PALETTE["border"]};
                padding-bottom: 0.7rem;
                margin-bottom: 1.1rem;
            }}
            .cpi-title {{
                font-size: clamp(1.35rem, 2.2vw, 1.85rem);
                font-weight: 700;
                line-height: 1.25;
                color: {PALETTE["navy"]};
                margin: 0;
            }}
            .cpi-subtitle {{
                font-size: 0.94rem;
                color: {PALETTE["muted"]};
                margin-top: 0.25rem;
            }}
            .cohort-bar {{
                background-color: {PALETTE["light_bg"]};
                border: 1px solid {PALETTE["border"]};
                border-radius: 6px;
                padding: 0.55rem 0.9rem;
                font-size: 0.86rem;
                color: #334155;
                margin-bottom: 1rem;
            }}
            .kpi-card {{
                background-color: #FFFFFF;
                border: 1px solid {PALETTE["border"]};
                border-top: 3px solid {PALETTE["navy"]};
                border-radius: 6px;
                padding: 0.9rem 1rem;
                box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
                min-height: 112px;
                height: 100%;
                transition: border-color 0.15s ease;
            }}
            .kpi-card:hover {{
                border-color: {PALETTE["slate_blue"]};
            }}
            .kpi-label {{
                font-size: 0.76rem;
                font-weight: 600;
                text-transform: uppercase;
                letter-spacing: 0.03em;
                color: {PALETTE["muted"]};
                margin-bottom: 0.3rem;
            }}
            .kpi-value {{
                font-size: clamp(1.25rem, 1.8vw, 1.55rem);
                font-weight: 700;
                color: {PALETTE["navy"]};
                line-height: 1.2;
            }}
            .kpi-note {{
                font-size: 0.75rem;
                color: {PALETTE["muted"]};
                margin-top: 0.25rem;
            }}
            .kpi-delta-pos {{
                font-size: 0.76rem;
                font-weight: 600;
                color: {PALETTE["teal"]};
                margin-top: 0.2rem;
            }}
            .kpi-delta-neg {{
                font-size: 0.76rem;
                font-weight: 600;
                color: {PALETTE["crimson"]};
                margin-top: 0.2rem;
            }}
            .insight-box {{
                background-color: {PALETTE["light_bg"]};
                border-left: 4px solid {PALETTE["slate_blue"]};
                padding: 0.85rem 1rem;
                border-radius: 0 6px 6px 0;
                margin-bottom: 0.65rem;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    note: str = "",
    delta_text: str = "",
    delta_positive: bool = True,
) -> None:
    """Render a consistent KPI card with optional comparison delta."""
    delta_html = ""
    if delta_text:
        cls = "kpi-delta-pos" if delta_positive else "kpi-delta-neg"
        delta_html = f'<div class="{cls}">{delta_text}</div>'
    note_html = f'<div class="kpi-note">{note}</div>' if note else ""
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            {delta_html}
            {note_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def reset_sidebar_filters() -> None:
    """Callback to reset all sidebar filter selections."""
    for key in ("filter_dept", "filter_year", "filter_status", "filter_company"):
        if key in st.session_state:
            st.session_state[key] = []


def apply_filters(df: pd.DataFrame) -> pd.DataFrame:
    """Filter DataFrame based on current sidebar filter selections."""
    filtered = df.copy()

    selected_depts: List[str] = st.session_state.get("filter_dept", [])
    if selected_depts and "Department" in filtered.columns:
        filtered = filtered[filtered["Department"].isin(selected_depts)]

    selected_years: List[int] = st.session_state.get("filter_year", [])
    if selected_years and "Graduation_Year" in filtered.columns:
        filtered = filtered[filtered["Graduation_Year"].isin(selected_years)]

    selected_statuses: List[str] = st.session_state.get("filter_status", [])
    if selected_statuses and "Placement_Status" in filtered.columns:
        filtered = filtered[filtered["Placement_Status"].isin(selected_statuses)]

    selected_companies: List[str] = st.session_state.get("filter_company", [])
    if selected_companies and "Company_Name" in filtered.columns:
        include_none = NO_COMPANY_LABEL in selected_companies
        named_companies = [c for c in selected_companies if c != NO_COMPANY_LABEL]
        mask = filtered["Company_Name"].isin(named_companies)
        if include_none:
            mask = mask | filtered["Company_Name"].isna()
        filtered = filtered[mask]

    return filtered


def render_missing_column_notice(required_cols: List[str], df: pd.DataFrame, feature_name: str) -> bool:
    """Return True if all required columns exist; otherwise render a clean info message and return False."""
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        st.info(
            f"**{feature_name}** is unavailable because the current dataset is missing column(s): "
            f"`{', '.join(missing)}`."
        )
        return False
    return True


def render_executive_dashboard(df: pd.DataFrame, full_df: pd.DataFrame) -> None:
    """Render Section 1: Executive Dashboard with dynamic cohort comparisons and view switcher."""
    st.subheader("Executive Dashboard")

    kpis = calculate_executive_kpis(df)
    base_kpis = calculate_executive_kpis(full_df)
    is_filtered = len(df) < len(full_df)

    # Dynamic cohort summary strip
    cohort_parts = [f"<b>Active Cohort:</b> {len(df):,} of {len(full_df):,} records"]
    if "Package_LPA" in df.columns:
        placed_pkgs = df.loc[get_placed_mask(df), "Package_LPA"].dropna() if "Placement_Status" in df.columns else df["Package_LPA"].dropna()
        placed_pkgs = placed_pkgs[placed_pkgs > 0]
        if not placed_pkgs.empty:
            cohort_parts.append(f"<b>Median Package:</b> ₹{float(placed_pkgs.median()):.2f} LPA")
    if "Company_Name" in df.columns:
        recruiter_cnt = int(df["Company_Name"].dropna().nunique())
        cohort_parts.append(f"<b>Recruiters:</b> {recruiter_cnt}")
    if is_filtered:
        cohort_parts.append("<i>Deltas compare filtered slice vs. full dataset</i>")

    st.markdown(f'<div class="cohort-bar">{" &nbsp;•&nbsp; ".join(cohort_parts)}</div>', unsafe_allow_html=True)

    pct_delta_str = ""
    pct_delta_pos = True
    if is_filtered and kpis["placement_pct"] is not None and base_kpis["placement_pct"] is not None:
        diff_pp = kpis["placement_pct"] - base_kpis["placement_pct"]
        pct_delta_str = f"{diff_pp:+.1f} pp vs full cohort"
        pct_delta_pos = diff_pp >= 0

    pkg_delta_str = ""
    pkg_delta_pos = True
    if is_filtered and kpis["avg_package"] is not None and base_kpis["avg_package"] is not None:
        diff_pkg = kpis["avg_package"] - base_kpis["avg_package"]
        pkg_delta_str = f"{diff_pkg:+.2f} LPA vs full cohort"
        pkg_delta_pos = diff_pkg >= 0

    share_students = (
        f"{(kpis['total_students'] / base_kpis['total_students'] * 100.0):.1f}% of total cohort"
        if is_filtered and base_kpis["total_students"] > 0
        else "Unique students in active view"
    )
    offers_note = (
        f"{(kpis['total_offers'] / kpis['total_placed']):.2f} offers per placed student"
        if kpis["total_offers"] is not None and kpis["total_placed"] and kpis["total_placed"] > 0
        else ("Cumulative offers" if kpis["total_offers"] is not None else "Requires Offers_Received")
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card("Total Students", format_int(kpis["total_students"]), share_students)
    with c2:
        render_kpi_card(
            "Total Students Placed",
            format_int(kpis["total_placed"]),
            "Status = Placed" if kpis["total_placed"] is not None else "Requires Placement_Status",
        )
    with c3:
        render_kpi_card(
            "Placement Percentage",
            format_pct(kpis["placement_pct"]),
            "Placed / Total Students" if kpis["placement_pct"] is not None else "Requires Placement_Status",
            delta_text=pct_delta_str,
            delta_positive=pct_delta_pos,
        )

    st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)

    c4, c5, c6 = st.columns(3)
    with c4:
        render_kpi_card(
            "Average Package",
            format_lpa(kpis["avg_package"]),
            "Mean LPA across placed students" if kpis["avg_package"] is not None else "No valid positive Package_LPA",
            delta_text=pkg_delta_str,
            delta_positive=pkg_delta_pos,
        )
    with c5:
        render_kpi_card(
            "Highest Package",
            format_lpa(kpis["highest_package"]),
            "Max LPA across placed students" if kpis["highest_package"] is not None else "No valid positive Package_LPA",
        )
    with c6:
        render_kpi_card(
            "Total Offers Received",
            format_int(kpis["total_offers"]),
            offers_note,
        )

    st.divider()

    exec_view = st.radio(
        "Executive Visual Perspective",
        options=[
            "Department & Status Overview",
            "Graduation Year Trend",
            "Top Recruiters & Compensation",
        ],
        horizontal=True,
    )

    if exec_view == "Department & Status Overview":
        col_left, col_right = st.columns(2)
        with col_left:
            fig_dept = build_dept_placement_chart(df)
            if fig_dept is not None:
                st.plotly_chart(fig_dept, width="stretch")
            else:
                render_missing_column_notice(["Department", "Placement_Status"], df, "Department-Wise Placement Chart")

        with col_right:
            fig_status = build_status_distribution_chart(df)
            if fig_status is not None:
                st.plotly_chart(fig_status, width="stretch")
            else:
                render_missing_column_notice(["Placement_Status"], df, "Placement Status Distribution")

    elif exec_view == "Graduation Year Trend":
        fig_trend = build_yearly_trend_chart(df)
        if fig_trend is not None:
            st.plotly_chart(fig_trend, width="stretch")
        else:
            render_missing_column_notice(["Graduation_Year", "Placement_Status"], df, "Graduation Year Trend")

    else:
        col_r1, col_r2 = st.columns(2)
        with col_r1:
            fig_top_comp = build_company_recruitment_chart(df, top_n=10)
            if fig_top_comp is not None:
                st.plotly_chart(fig_top_comp, width="stretch")
            else:
                render_missing_column_notice(["Company_Name"], df, "Top Recruiting Companies")
        with col_r2:
            fig_dept_pkg = build_avg_package_by_dept_chart(df, stat="Average")
            if fig_dept_pkg is not None:
                st.plotly_chart(fig_dept_pkg, width="stretch")
            else:
                render_missing_column_notice(["Department", "Package_LPA"], df, "Average Package by Department")

    with st.expander("Metric Definitions & Calculation Methodology"):
        for metric_name, explanation in METRIC_GLOSSARY.items():
            st.markdown(f"- **{metric_name}:** {explanation}")


def render_placement_analytics(df: pd.DataFrame) -> None:
    """Render Section 2: Placement Analytics & Recruitment Funnel."""
    st.subheader("Placement Analytics & Recruitment Funnel")
    st.caption("Departmental outcomes, recruiter hiring patterns, package distribution, and funnel conversion efficiency.")

    funnel = calculate_funnel_metrics(df)

    st.markdown("#### Recruitment Funnel Conversion Rates")
    f1, f2, f3 = st.columns(3)
    with f1:
        st.metric(
            "Application → Shortlist Conversion",
            format_pct(funnel["app_to_shortlist_pct"]),
            help=METRIC_GLOSSARY["Application-to-Shortlist Rate"],
        )
        if funnel["applications"] is not None and funnel["shortlists"] is not None:
            st.caption(f"{funnel['shortlists']:,} shortlists from {funnel['applications']:,} applications")
    with f2:
        st.metric(
            "Shortlist → Interview Conversion",
            format_pct(funnel["shortlist_to_interview_pct"]),
            help=METRIC_GLOSSARY["Shortlist-to-Interview Rate"],
        )
        if funnel["shortlists"] is not None and funnel["interviews"] is not None:
            st.caption(f"{funnel['interviews']:,} interviews from {funnel['shortlists']:,} shortlists")
    with f3:
        st.metric(
            "Interview → Offer Conversion",
            format_pct(funnel["interview_to_offer_pct"]),
            help=METRIC_GLOSSARY["Interview-to-Offer Rate"],
        )
        if funnel["interviews"] is not None and funnel["offers"] is not None:
            st.caption(f"{funnel['offers']:,} offers from {funnel['interviews']:,} interviews")

    st.divider()

    col1, col2 = st.columns(2)
    with col1:
        fig_funnel = build_funnel_conversion_chart(df)
        if fig_funnel is not None:
            st.plotly_chart(fig_funnel, width="stretch")
        else:
            render_missing_column_notice(
                ["Applications_Sent", "Shortlists", "Interviews_Attended", "Offers_Received"],
                df,
                "Recruitment Funnel Volume",
            )
    with col2:
        fig_stage_dept = build_stage_conversion_by_dept_chart(df)
        if fig_stage_dept is not None:
            st.plotly_chart(fig_stage_dept, width="stretch")
        else:
            render_missing_column_notice(
                ["Applications_Sent", "Shortlists", "Interviews_Attended", "Offers_Received"],
                df,
                "Stage Conversion Rates",
            )

    ctrl1, ctrl2 = st.columns(2)
    with ctrl1:
        pkg_stat = st.radio(
            "Department Compensation Stat",
            options=["Average", "Median"],
            horizontal=True,
        )
    with ctrl2:
        top_n_companies = st.slider(
            "Top N Recruiting Companies",
            min_value=5,
            max_value=25,
            value=12,
            step=1,
        )

    col3, col4 = st.columns(2)
    with col3:
        fig_dept_pct = build_dept_placement_chart(df)
        if fig_dept_pct is not None:
            st.plotly_chart(fig_dept_pct, width="stretch")
        else:
            render_missing_column_notice(["Department", "Placement_Status"], df, "Department Placement %")
    with col4:
        fig_dept_pkg = build_avg_package_by_dept_chart(df, stat=pkg_stat)
        if fig_dept_pkg is not None:
            st.plotly_chart(fig_dept_pkg, width="stretch")
        else:
            render_missing_column_notice(["Department", "Package_LPA"], df, "Average Package by Department")

    col5, col6 = st.columns(2)
    with col5:
        fig_pkg_dist = build_package_distribution_chart(df)
        if fig_pkg_dist is not None:
            st.plotly_chart(fig_pkg_dist, width="stretch")
        else:
            render_missing_column_notice(["Package_LPA"], df, "Package Distribution")
    with col6:
        fig_status = build_status_distribution_chart(df)
        if fig_status is not None:
            st.plotly_chart(fig_status, width="stretch")
        else:
            render_missing_column_notice(["Placement_Status"], df, "Placement Status Distribution")

    fig_comp = build_company_recruitment_chart(df, top_n=top_n_companies)
    if fig_comp is not None:
        st.plotly_chart(fig_comp, width="stretch")
    else:
        render_missing_column_notice(["Company_Name"], df, "Company-Wise Recruitment")


def render_student_performance(df: pd.DataFrame) -> None:
    """Render Section 3: Student Performance Analysis."""
    st.subheader("Student Performance & Employability Indicators")
    st.warning(
        "**Correlation vs. Causation Notice:** The comparisons and correlation coefficients below describe "
        "statistical associations observed in the uploaded dataset between student indicators and placement outcomes. "
        "**Correlation does not establish causation**—other factors such as recruiter eligibility cutoffs, "
        "student motivation, domain demand, and interview dynamics also influence placement results."
    )

    if not render_missing_column_notice(["Placement_Status"], df, "Student Performance Analysis"):
        return

    summary_df = compute_performance_summary(df)
    if summary_df.empty:
        st.info(
            "Insufficient Placed vs. Not Placed records or performance indicator columns in the filtered view "
            "to compute statistical comparisons."
        )
        return

    col_chart, col_table = st.columns([1.1, 1.2])
    with col_chart:
        corr_fig = build_correlation_chart(summary_df)
        if corr_fig is not None:
            st.plotly_chart(corr_fig, width="stretch")
        else:
            st.info("Variance is insufficient to compute correlation coefficients in the current filtered slice.")
    with col_table:
        st.markdown("#### Placed vs. Not Placed Statistical Comparison")
        display_df = summary_df[
            ["Indicator", "Sample_Size", "Placed_Mean", "Not_Placed_Mean", "Mean_Difference", "Correlation_r"]
        ].rename(
            columns={
                "Sample_Size": "n (Placed+Not Placed)",
                "Placed_Mean": "Placed Mean",
                "Not_Placed_Mean": "Not Placed Mean",
                "Mean_Difference": "Diff (Placed - Not Placed)",
                "Correlation_r": "Observed r",
            }
        )
        st.dataframe(display_df, width="stretch", hide_index=True)

    st.divider()
    st.markdown("#### Indicator-Level Relationship Explorer")

    available_indicators = [col for col in PERFORMANCE_INDICATORS if col in df.columns and df[col].notna().any()]
    if not available_indicators:
        st.info("No student performance indicator columns are available in the current dataset.")
        return

    selected_indicator = st.selectbox(
        "Select Performance Indicator to Inspect",
        options=available_indicators,
        format_func=lambda c: f"{c} — {PERFORMANCE_INDICATORS[c]}",
    )

    box_fig, rate_fig = build_indicator_charts(df, selected_indicator)
    c_left, c_right = st.columns(2)
    with c_left:
        if box_fig is not None:
            st.plotly_chart(box_fig, width="stretch")
        else:
            st.info(f"Not enough valid data to plot distribution for `{selected_indicator}`.")
    with c_right:
        if rate_fig is not None:
            st.plotly_chart(rate_fig, width="stretch")
        else:
            st.info(f"Not enough distinct values to bin placement rates for `{selected_indicator}`.")

    st.divider()
    st.markdown("#### Two-Metric Scatter Explorer")
    scatter_candidates = [
        col
        for col in [
            "CGPA",
            "Aptitude_Score",
            "Communication_Score",
            "Training_Hours",
            "Internship_Count",
            "Certification_Count",
            "Package_LPA",
            "Offers_Received",
        ]
        if col in df.columns and df[col].notna().any()
    ]
    if len(scatter_candidates) >= 2:
        sc1, sc2 = st.columns(2)
        with sc1:
            x_col = st.selectbox("X-Axis Metric", options=scatter_candidates, index=0, key="perf_scatter_x")
        with sc2:
            default_y_idx = 1 if len(scatter_candidates) > 1 else 0
            y_col = st.selectbox("Y-Axis Metric", options=scatter_candidates, index=default_y_idx, key="perf_scatter_y")
        fig_scatter = build_performance_scatter_chart(df, x_col, y_col)
        if fig_scatter is not None:
            st.plotly_chart(fig_scatter, width="stretch")
        else:
            st.info("Not enough valid paired values to render this scatter plot.")


def render_what_if_analysis(df: pd.DataFrame) -> None:
    """Render Section 4: Interactive What-If Scenario Analysis."""
    st.subheader("What-If Scenario Analysis")
    st.warning(
        "**Hypothetical Estimates Disclaimer:** All outputs generated in this module are **simulated what-if estimates** "
        "based on your selected assumptions, **not actual predicted placement outcomes**. Increasing training hours or "
        "training budget **does not automatically guarantee placements**, as hiring depends on market conditions, "
        "recruiter intake capacity, and individual interview performance."
    )

    baseline = compute_baseline_what_if(df)
    if baseline["total_students"] == 0:
        st.info("No student records in the current filter selection to simulate scenarios.")
        return

    st.markdown("#### Observed Filtered Baseline")
    b1, b2, b3, b4 = st.columns(4)
    b1.metric("Baseline Placement Rate", format_pct(baseline["placement_pct"]))
    b2.metric("Baseline Shortlist Rate", format_pct(baseline["app_to_shortlist_pct"]))
    b3.metric("Baseline Interview → Offer", format_pct(baseline["interview_to_offer_pct"]))
    b4.metric("Baseline Training Cost", format_inr(baseline["total_training_cost"]))

    st.divider()
    st.markdown("#### Adjust Hypothetical Planning Assumptions")

    col_in1, col_in2 = st.columns(2)
    with col_in1:
        additional_budget_lakhs = st.slider(
            "Additional Training Budget (₹ Lakhs)",
            min_value=0.0,
            max_value=50.0,
            value=5.0,
            step=0.5,
            help="Hypothetical incremental budget allocated to placement preparation.",
        )
        additional_training_hours = st.slider(
            "Additional Training Hours per Student",
            min_value=0,
            max_value=60,
            value=10,
            step=2,
            help="Hypothetical extra training hours per student. Does not guarantee higher conversion.",
        )
    with col_in2:
        hyp_shortlist_rate = st.slider(
            "Hypothetical Application → Shortlist Rate (%)",
            min_value=5.0,
            max_value=90.0,
            value=float(round(min(90.0, max(5.0, baseline["app_to_shortlist_pct"])), 1)),
            step=1.0,
            help="Target shortlisting rate assumption across applications.",
        )
        hyp_interview_conv = st.slider(
            "Hypothetical Interview → Offer Conversion Rate (%)",
            min_value=5.0,
            max_value=90.0,
            value=float(round(min(90.0, max(5.0, baseline["interview_to_offer_pct"])), 1)),
            step=1.0,
            help="Target offer conversion rate assumption from interviews attended.",
        )

    include_sensitivity = st.checkbox(
        "Apply illustrative training-hours sensitivity (+0.12 percentage points per extra hour, capped at +8 pp total)",
        value=False,
        help="Optional illustrative sensitivity parameter; purely hypothetical and not a causal forecast.",
    )

    simulated = simulate_what_if_scenario(
        baseline=baseline,
        additional_budget_inr=additional_budget_lakhs * 100_000.0,
        additional_training_hours=float(additional_training_hours),
        hypothetical_shortlist_rate_pct=hyp_shortlist_rate,
        hypothetical_interview_conv_pct=hyp_interview_conv,
        include_training_sensitivity=include_sensitivity,
    )

    st.divider()
    st.markdown("#### Simulated Scenario Results (Hypothetical Estimates Only)")

    s1, s2, s3, s4 = st.columns(4)
    s1.metric(
        "Est. Placed Students",
        format_int(simulated["sim_placed"]),
        delta=f"{simulated['delta_placed']:+d} vs baseline",
    )
    s2.metric(
        "Est. Placement Rate",
        format_pct(simulated["sim_placement_pct"]),
        delta=f"{simulated['delta_placement_pp']:+.1f} pp vs baseline",
    )
    s3.metric(
        "Est. Total Training Budget",
        format_inr(simulated["sim_total_budget_inr"]),
        help=f"Avg simulated training hours/student: {simulated['sim_avg_training_hours']:.1f} hrs",
    )
    s4.metric(
        "Est. Training Cost / Placed Student",
        format_inr(simulated["cost_per_sim_placement_inr"]),
        help="Simulated total training budget divided by estimated placed students.",
    )

    fig_whatif = build_what_if_comparison_chart(baseline, simulated)
    st.plotly_chart(fig_whatif, width="stretch")


def render_management_insights(df: pd.DataFrame) -> None:
    """Render Section 5: Automated Data-Driven Management Insights."""
    st.subheader("Management Insights & Actionable Focus Areas")
    st.caption(
        "Findings below are dynamically computed strictly from the current filtered dataset. "
        "No external assumptions or unsupported claims are added."
    )

    insights = generate_management_insights(df)

    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("#### Departments Trailing Overall Placement Rate")
        if insights["weak_departments"]:
            weak_df = pd.DataFrame(insights["weak_departments"]).rename(
                columns={
                    "department": "Department",
                    "placement_pct": "Placement %",
                    "placed": "Placed",
                    "total": "Total",
                    "gap_pp": "Gap vs Overall (pp)",
                }
            )
            st.dataframe(weak_df, width="stretch", hide_index=True)
        elif "Department" not in df.columns or "Placement_Status" not in df.columns:
            st.info("Requires `Department` and `Placement_Status` columns to evaluate departmental gaps.")
        else:
            st.info("No departments trail the overall placement rate in this filtered view (or fewer than 2 departments selected).")

    with col_b:
        st.markdown("#### Top-Paying Recruiting Companies")
        if insights["top_companies"]:
            comp_df = pd.DataFrame(insights["top_companies"]).rename(
                columns={
                    "company": "Company",
                    "hires": "Hires",
                    "avg_package_lpa": "Avg Package (LPA)",
                    "max_package_lpa": "Max Package (LPA)",
                }
            )
            st.dataframe(comp_df, width="stretch", hide_index=True)
        else:
            st.info("Requires `Company_Name` and valid positive `Package_LPA` values to rank recruiters.")

    st.divider()
    col_c, col_d = st.columns(2)
    with col_c:
        st.markdown("#### Recruitment Stage Drop-Off Analysis")
        if insights["stage_dropoffs"]:
            drop_df = pd.DataFrame(insights["stage_dropoffs"]).rename(
                columns={
                    "stage": "Recruitment Transition",
                    "conversion_pct": "Conversion %",
                    "dropoff_pct": "Drop-Off %",
                }
            )
            st.dataframe(drop_df, width="stretch", hide_index=True)
            bn = insights["bottleneck_stage"]
            st.caption(
                f"Highest observed attrition: **{bn['stage']}** ({bn['dropoff_pct']}% drop-off)."
            )
        else:
            st.info("Funnel stage columns (`Applications_Sent`, `Shortlists`, `Interviews_Attended`, `Offers_Received`) are unavailable or zero.")

    with col_d:
        st.markdown("#### Indicators Associated with Placement (Observational)")
        if insights["associated_indicators"]:
            ind_df = pd.DataFrame(insights["associated_indicators"]).rename(
                columns={
                    "indicator": "Indicator",
                    "correlation_r": "Observed r",
                    "placed_mean": "Placed Mean",
                    "not_placed_mean": "Not Placed Mean",
                    "mean_diff": "Mean Diff",
                }
            )
            st.dataframe(ind_df, width="stretch", hide_index=True)
        else:
            st.info("No indicators showed |r| ≥ 0.08 with n ≥ 10 in the current filtered cohort.")

    st.divider()
    st.markdown("#### Data-Backed Management Recommendations")
    for rec in insights["recommendations"]:
        st.markdown(f'<div class="insight-box">{rec}</div>', unsafe_allow_html=True)


def render_data_validation_page(
    filtered_df: pd.DataFrame,
    full_df: pd.DataFrame,
    report: ValidationReport,
    source_label: str,
) -> None:
    """Render Section 6: Data Quality Report, Preview, and Downloads."""
    st.subheader("Data Validation & Dataset Explorer")
    st.caption(f"Active Dataset Source: **{source_label}**")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Uploaded Rows", f"{report.row_count:,}")
    m2.metric("Filtered Rows", f"{len(filtered_df):,}")
    m3.metric("Matched Schema Columns", f"{len(report.available_columns)} / 18")
    m4.metric("Duplicate Rows / IDs", f"{report.duplicate_rows} / {report.duplicate_student_ids}")

    if report.warnings:
        with st.expander("Validation Warnings & Schema Notes", expanded=True):
            for warn in report.warnings:
                st.warning(warn)
    else:
        st.success("All schema, data type, uniqueness, and funnel consistency checks passed without warnings.")

    col_v1, col_v2 = st.columns(2)
    with col_v1:
        st.markdown("##### Missing Values by Column")
        if report.missing_values_by_column:
            mv_df = pd.DataFrame(
                [{"Column": k, "Missing_Count": v} for k, v in report.missing_values_by_column.items()]
            )
            st.dataframe(mv_df, width="stretch", hide_index=True)
        else:
            st.info("No missing values detected in matched columns.")

    with col_v2:
        st.markdown("##### Type & Range Quality Checks")
        issues = []
        for col, cnt in report.invalid_type_counts.items():
            issues.append({"Column": col, "Issue": "Invalid non-numeric text coerced to NaN", "Count": cnt})
        for col, cnt in report.range_anomalies.items():
            issues.append({"Column": col, "Issue": "Out-of-range or negative value", "Count": cnt})
        if report.funnel_inconsistencies > 0:
            issues.append(
                {
                    "Column": "Funnel Columns",
                    "Issue": "Downstream stage > upstream stage",
                    "Count": report.funnel_inconsistencies,
                }
            )
        if issues:
            st.dataframe(pd.DataFrame(issues), width="stretch", hide_index=True)
        else:
            st.info("No invalid data types, range anomalies, or funnel ordering issues found.")

    st.divider()
    d1, d2 = st.columns(2)
    with d1:
        csv_bytes = filtered_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Download Filtered Dataset (CSV)",
            data=csv_bytes,
            file_name="filtered_campus_placement.csv",
            mime="text/csv",
            disabled=filtered_df.empty,
            width="stretch",
        )
    with d2:
        if SAMPLE_DATA_PATH.exists():
            st.download_button(
                label="Download Sample Dataset Template (CSV)",
                data=SAMPLE_DATA_PATH.read_bytes(),
                file_name="sample_campus_placement.csv",
                mime="text/csv",
                width="stretch",
            )

    st.markdown("##### Filtered Dataset Preview")
    if filtered_df.empty:
        st.info("No rows match the current filter selection.")
    else:
        st.dataframe(filtered_df.head(200), width="stretch", hide_index=True)
        if len(filtered_df) > 200:
            st.caption(f"Showing first 200 of {len(filtered_df):,} filtered rows. Use the download button for the full filtered export.")


def main() -> None:
    """Application entry point."""
    inject_custom_css()

    st.markdown(
        """
        <div class="cpi-header">
            <div class="cpi-title">Campus Placement Intelligence System</div>
            <div class="cpi-subtitle">Business School Placement Analytics, Employability Insights & Scenario Planning</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.sidebar:
        st.markdown("### 1. Data Input")
        uploaded_file = st.file_uploader(
            "Upload Placement CSV",
            type=["csv"],
            help="Upload a CSV with expected placement columns. Leave empty to explore the bundled sample dataset.",
        )

        if SAMPLE_DATA_PATH.exists():
            st.download_button(
                label="Download Sample CSV",
                data=SAMPLE_DATA_PATH.read_bytes(),
                file_name="sample_campus_placement.csv",
                mime="text/csv",
                width="stretch",
            )

    # Load and validate data
    if uploaded_file is not None:
        raw_df, read_err = read_csv_safely(uploaded_file)
        if read_err:
            st.error(f"**File Load Error:** {read_err}")
            st.stop()
        df, report = validate_and_clean_dataset(raw_df)
        source_label = f"Uploaded File ({uploaded_file.name})"
    else:
        df, report, sample_err = load_sample_dataset()
        if sample_err:
            st.error(f"**Sample Data Error:** {sample_err}")
            st.stop()
        source_label = "Bundled Sample Dataset"

    if not report.is_valid:
        for err in report.errors:
            st.error(f"**Validation Error:** {err}")
        st.info(
            "Please upload a valid CSV containing expected placement fields (e.g., `Student_ID`, `Department`, "
            "`Graduation_Year`, `Placement_Status`, `CGPA`, `Package_LPA`). You can download the sample CSV from the sidebar."
        )
        st.stop()

    with st.sidebar:
        st.caption(f"Active source: **{source_label}**")
        st.divider()

        st.markdown("### 2. Navigation")
        section = st.radio(
            "Go to Section",
            options=[
                "Executive Dashboard",
                "Placement Analytics",
                "Student Performance",
                "What-If Scenario Analysis",
                "Management Insights",
                "Data & Validation",
            ],
            label_visibility="collapsed",
        )

        st.divider()
        st.markdown("### 3. Filters")
        st.caption("Leave a filter empty to include all values.")

        if "Department" in df.columns:
            dept_opts = sorted(df["Department"].dropna().unique().tolist())
            st.multiselect("Department", options=dept_opts, key="filter_dept")

        if "Graduation_Year" in df.columns:
            year_opts = sorted([int(y) for y in df["Graduation_Year"].dropna().unique().tolist()])
            st.multiselect("Graduation Year", options=year_opts, key="filter_year")

        if "Placement_Status" in df.columns:
            status_opts = sorted(df["Placement_Status"].dropna().unique().tolist())
            st.multiselect("Placement Status", options=status_opts, key="filter_status")

        if "Company_Name" in df.columns:
            comp_opts = sorted(df["Company_Name"].dropna().unique().tolist())
            if df["Company_Name"].isna().any():
                comp_opts = [NO_COMPANY_LABEL] + comp_opts
            st.multiselect("Company", options=comp_opts, key="filter_company")

        st.button("Reset Filters", on_click=reset_sidebar_filters, width="stretch")

    filtered_df = apply_filters(df)

    with st.sidebar:
        st.caption(f"Showing **{len(filtered_df):,}** of **{len(df):,}** records")
        st.download_button(
            label="Export Filtered CSV",
            data=filtered_df.to_csv(index=False).encode("utf-8"),
            file_name="filtered_campus_placement.csv",
            mime="text/csv",
            disabled=filtered_df.empty,
            width="stretch",
        )

    # Surface non-fatal validation warnings cleanly
    if report.warnings and section != "Data & Validation":
        with st.expander(f"Dataset Validation Notices ({len(report.warnings)})", expanded=False):
            for warn in report.warnings:
                st.warning(warn)

    if filtered_df.empty and section != "Data & Validation":
        st.warning(
            "No records match your current filter criteria. Adjust or click **Reset Filters** in the sidebar."
        )
        st.stop()

    if section == "Executive Dashboard":
        render_executive_dashboard(filtered_df, df)
    elif section == "Placement Analytics":
        render_placement_analytics(filtered_df)
    elif section == "Student Performance":
        render_student_performance(filtered_df)
    elif section == "What-If Scenario Analysis":
        render_what_if_analysis(filtered_df)
    elif section == "Management Insights":
        render_management_insights(filtered_df)
    elif section == "Data & Validation":
        render_data_validation_page(filtered_df, df, report, source_label)


if __name__ == "__main__":
    main()
