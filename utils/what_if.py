"""Interactive What-If scenario analysis (clearly labeled as hypothetical estimates)."""

from typing import Any, Dict

import pandas as pd
import plotly.graph_objects as go

from utils.metrics import calculate_executive_kpis, calculate_funnel_metrics
from utils.schema import PALETTE


def compute_baseline_what_if(df: pd.DataFrame) -> Dict[str, Any]:
    """Extract current baseline metrics from the filtered dataset for scenario simulation."""
    kpis = calculate_executive_kpis(df)
    funnel = calculate_funnel_metrics(df)

    total_students = kpis["total_students"] or 0
    total_placed = kpis["total_placed"] or 0
    placement_pct = kpis["placement_pct"] if kpis["placement_pct"] is not None else 0.0

    applications = funnel["applications"] or 0
    shortlists = funnel["shortlists"] or 0
    interviews = funnel["interviews"] or 0
    offers = funnel["offers"] or 0

    app_to_shortlist = funnel["app_to_shortlist_pct"] if funnel["app_to_shortlist_pct"] is not None else 25.0
    shortlist_to_interview = (
        funnel["shortlist_to_interview_pct"] if funnel["shortlist_to_interview_pct"] is not None else 55.0
    )
    interview_to_offer = funnel["interview_to_offer_pct"] if funnel["interview_to_offer_pct"] is not None else 35.0

    if "Training_Hours" in df.columns and df["Training_Hours"].notna().any():
        avg_training_hours = float(df["Training_Hours"].dropna().clip(lower=0).mean())
    else:
        avg_training_hours = 0.0

    if "Training_Cost_INR" in df.columns and df["Training_Cost_INR"].notna().any():
        total_training_cost = float(df["Training_Cost_INR"].dropna().clip(lower=0).sum())
    else:
        total_training_cost = 0.0

    # Ratio of unique placed students per offer (accounts for multi-offer students)
    placed_per_offer = (total_placed / offers) if offers > 0 and total_placed > 0 else 0.85

    return {
        "total_students": total_students,
        "total_placed": total_placed,
        "placement_pct": placement_pct,
        "applications": applications,
        "shortlists": shortlists,
        "interviews": interviews,
        "offers": offers,
        "app_to_shortlist_pct": app_to_shortlist,
        "shortlist_to_interview_pct": shortlist_to_interview,
        "interview_to_offer_pct": interview_to_offer,
        "avg_training_hours": avg_training_hours,
        "total_training_cost": total_training_cost,
        "placed_per_offer": placed_per_offer,
        "has_funnel_data": (
            funnel["applications"] is not None
            and funnel["shortlists"] is not None
            and funnel["interviews"] is not None
            and funnel["offers"] is not None
            and applications > 0
        ),
    }


def simulate_what_if_scenario(
    baseline: Dict[str, Any],
    additional_budget_inr: float,
    additional_training_hours: float,
    hypothetical_shortlist_rate_pct: float,
    hypothetical_interview_conv_pct: float,
    include_training_sensitivity: bool = False,
) -> Dict[str, Any]:
    """Compute hypothetical scenario estimates. Never represents guaranteed or actual predictions."""
    total_students = max(0, int(baseline["total_students"]))
    applications = max(0, int(baseline["applications"]))
    shortlist_to_interview_rate = float(baseline["shortlist_to_interview_pct"]) / 100.0

    # Optional illustrative training sensitivity (strictly user-toggled, bounded conservatively)
    sensitivity_boost_pp = 0.0
    if include_training_sensitivity and additional_training_hours > 0:
        sensitivity_boost_pp = min(8.0, additional_training_hours * 0.12)

    effective_shortlist_rate = min(100.0, max(0.0, hypothetical_shortlist_rate_pct + sensitivity_boost_pp * 0.4))
    effective_interview_conv = min(100.0, max(0.0, hypothetical_interview_conv_pct + sensitivity_boost_pp * 0.6))

    if applications > 0:
        sim_shortlists = int(round(applications * (effective_shortlist_rate / 100.0)))
        sim_interviews = int(round(sim_shortlists * shortlist_to_interview_rate))
        sim_offers = int(round(sim_interviews * (effective_interview_conv / 100.0)))
        sim_placed = min(total_students, int(round(sim_offers * baseline["placed_per_offer"])))
    else:
        # Fallback if funnel columns are absent in uploaded dataset
        base_rate = baseline["placement_pct"] / 100.0
        rate_ratio = (effective_interview_conv / max(1.0, baseline["interview_to_offer_pct"]))
        sim_shortlists = 0
        sim_interviews = 0
        sim_offers = 0
        sim_placed = min(total_students, int(round(total_students * min(1.0, base_rate * rate_ratio))))

    sim_placement_pct = (sim_placed / total_students * 100.0) if total_students > 0 else 0.0
    sim_total_training_hours = baseline["avg_training_hours"] + additional_training_hours
    sim_total_budget = baseline["total_training_cost"] + additional_budget_inr
    cost_per_sim_placement = (sim_total_budget / sim_placed) if sim_placed > 0 else None

    return {
        "sim_shortlists": sim_shortlists,
        "sim_interviews": sim_interviews,
        "sim_offers": sim_offers,
        "sim_placed": sim_placed,
        "sim_placement_pct": sim_placement_pct,
        "delta_placed": sim_placed - baseline["total_placed"],
        "delta_placement_pp": sim_placement_pct - baseline["placement_pct"],
        "sim_avg_training_hours": sim_total_training_hours,
        "sim_total_budget_inr": sim_total_budget,
        "cost_per_sim_placement_inr": cost_per_sim_placement,
        "effective_shortlist_rate_pct": effective_shortlist_rate,
        "effective_interview_conv_pct": effective_interview_conv,
    }


def build_what_if_comparison_chart(baseline: Dict[str, Any], simulated: Dict[str, Any]) -> go.Figure:
    """Grouped bar chart comparing Baseline vs Hypothetical Estimate across funnel outcomes."""
    if baseline.get("has_funnel_data"):
        categories = ["Shortlists", "Interviews", "Offers", "Placed Students"]
        base_vals = [
            baseline["shortlists"],
            baseline["interviews"],
            baseline["offers"],
            baseline["total_placed"],
        ]
        sim_vals = [
            simulated["sim_shortlists"],
            simulated["sim_interviews"],
            simulated["sim_offers"],
            simulated["sim_placed"],
        ]
    else:
        categories = ["Placed Students"]
        base_vals = [baseline["total_placed"]]
        sim_vals = [simulated["sim_placed"]]

    fig = go.Figure(
        data=[
            go.Bar(
                name="Observed Baseline",
                x=categories,
                y=base_vals,
                text=[f"{v:,}" for v in base_vals],
                textposition="outside",
                marker_color=PALETTE["slate_blue"],
            ),
            go.Bar(
                name="Hypothetical Estimate",
                x=categories,
                y=sim_vals,
                text=[f"{v:,}" for v in sim_vals],
                textposition="outside",
                marker_color=PALETTE["teal"],
            ),
        ]
    )
    max_y = max(base_vals + sim_vals + [10])
    fig.update_layout(
        title=dict(
            text="Observed Baseline vs. Hypothetical Scenario Estimate",
            font=dict(size=14, color=PALETTE["navy"]),
            x=0.0,
            xanchor="left",
        ),
        barmode="group",
        height=400,
        margin=dict(l=16, r=28, t=54, b=64),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(248,250,252,0.7)",
        legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="center", x=0.5),
    )
    fig.update_yaxes(title="Student / Funnel Count", range=[0, max_y * 1.2], gridcolor="#E2E8F0", automargin=True)
    fig.update_xaxes(title="", automargin=True)
    return fig
