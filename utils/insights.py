"""Automated management insights strictly derived from observed dataset findings."""

from typing import Any, Dict, List

import pandas as pd

from utils.analytics import compute_performance_summary
from utils.metrics import calculate_executive_kpis, calculate_funnel_metrics, get_placed_mask


def generate_management_insights(df: pd.DataFrame) -> Dict[str, Any]:
    """Analyze the current filtered dataset and generate evidence-backed insights and recommendations."""
    insights: Dict[str, Any] = {
        "weak_departments": [],
        "top_companies": [],
        "bottleneck_stage": None,
        "stage_dropoffs": [],
        "associated_indicators": [],
        "recommendations": [],
        "overall_placement_pct": None,
    }

    if df.empty:
        return insights

    kpis = calculate_executive_kpis(df)
    overall_pct = kpis["placement_pct"]
    insights["overall_placement_pct"] = overall_pct

    # 1. Departments with relatively weak placement outcomes
    if "Department" in df.columns and "Placement_Status" in df.columns and overall_pct is not None:
        work = df.dropna(subset=["Department"]).copy()
        if not work.empty:
            work["_placed"] = get_placed_mask(work).astype(int)
            dept_stats = (
                work.groupby("Department", as_index=False)
                .agg(Total=("_placed", "count"), Placed=("_placed", "sum"))
            )
            dept_stats["Placement_Pct"] = dept_stats["Placed"] / dept_stats["Total"] * 100.0
            dept_stats = dept_stats.sort_values("Placement_Pct", ascending=True)

            if len(dept_stats) >= 2:
                below_avg = dept_stats[dept_stats["Placement_Pct"] < overall_pct]
                for _, row in below_avg.iterrows():
                    gap = overall_pct - float(row["Placement_Pct"])
                    insights["weak_departments"].append(
                        {
                            "department": str(row["Department"]),
                            "placement_pct": round(float(row["Placement_Pct"]), 1),
                            "placed": int(row["Placed"]),
                            "total": int(row["Total"]),
                            "gap_pp": round(gap, 1),
                        }
                    )

    # 2. Companies offering comparatively higher packages
    if "Company_Name" in df.columns and "Package_LPA" in df.columns:
        comp_df = df.dropna(subset=["Company_Name", "Package_LPA"]).copy()
        if "Placement_Status" in comp_df.columns:
            comp_df = comp_df[get_placed_mask(comp_df)]
        comp_df = comp_df[comp_df["Package_LPA"] > 0]
        if not comp_df.empty:
            comp_stats = (
                comp_df.groupby("Company_Name", as_index=False)
                .agg(
                    Hires=("Package_LPA", "count"),
                    Avg_Package_LPA=("Package_LPA", "mean"),
                    Max_Package_LPA=("Package_LPA", "max"),
                )
                .sort_values(["Avg_Package_LPA", "Hires"], ascending=[False, False])
                .head(5)
            )
            for _, row in comp_stats.iterrows():
                insights["top_companies"].append(
                    {
                        "company": str(row["Company_Name"]),
                        "hires": int(row["Hires"]),
                        "avg_package_lpa": round(float(row["Avg_Package_LPA"]), 2),
                        "max_package_lpa": round(float(row["Max_Package_LPA"]), 2),
                    }
                )

    # 3. Recruitment stages with highest drop-offs
    funnel = calculate_funnel_metrics(df)
    transitions = [
        ("Applications → Shortlists", funnel["app_to_shortlist_pct"]),
        ("Shortlists → Interviews", funnel["shortlist_to_interview_pct"]),
        ("Interviews → Offers", funnel["interview_to_offer_pct"]),
    ]
    stage_dropoffs: List[Dict[str, Any]] = []
    for label, conv_pct in transitions:
        if conv_pct is not None:
            dropoff_pct = max(0.0, 100.0 - conv_pct)
            stage_dropoffs.append(
                {
                    "stage": label,
                    "conversion_pct": round(conv_pct, 1),
                    "dropoff_pct": round(dropoff_pct, 1),
                }
            )
    if stage_dropoffs:
        stage_dropoffs_sorted = sorted(stage_dropoffs, key=lambda x: x["dropoff_pct"], reverse=True)
        insights["stage_dropoffs"] = stage_dropoffs_sorted
        insights["bottleneck_stage"] = stage_dropoffs_sorted[0]

    # 4. Skills or performance indicators associated with placement
    perf_summary = compute_performance_summary(df)
    if not perf_summary.empty:
        meaningful = perf_summary.dropna(subset=["Correlation_r"]).copy()
        meaningful = meaningful[(meaningful["Correlation_r"].abs() >= 0.08) & (meaningful["Sample_Size"] >= 10)]
        for _, row in meaningful.head(5).iterrows():
            insights["associated_indicators"].append(
                {
                    "indicator": str(row["Indicator"]),
                    "correlation_r": float(row["Correlation_r"]),
                    "placed_mean": float(row["Placed_Mean"]) if pd.notna(row["Placed_Mean"]) else None,
                    "not_placed_mean": float(row["Not_Placed_Mean"]) if pd.notna(row["Not_Placed_Mean"]) else None,
                    "mean_diff": float(row["Mean_Difference"]) if pd.notna(row["Mean_Difference"]) else None,
                }
            )

    # 5. Evidence-backed recommendations (strictly grounded in above findings)
    recs: List[str] = []

    if insights["weak_departments"]:
        weak_names = ", ".join(
            f"{d['department']} ({d['placement_pct']}%)" for d in insights["weak_departments"][:3]
        )
        recs.append(
            f"**Targeted Departmental Support:** Focus recruiter outreach and cohort readiness reviews on "
            f"{weak_names}, which currently trail the filtered overall placement rate ({overall_pct:.1f}%)."
        )

    if insights["bottleneck_stage"]:
        bn = insights["bottleneck_stage"]
        stage = bn["stage"]
        if stage == "Applications → Shortlists":
            recs.append(
                f"**Strengthen Pre-Shortlist Screening Readiness:** The largest funnel drop-off occurs at "
                f"**{stage}** ({bn['dropoff_pct']}% drop-off; {bn['conversion_pct']}% conversion). "
                "Prioritize resume audits, eligibility alignment, and job-fit targeting before applications are submitted."
            )
        elif stage == "Shortlists → Interviews":
            recs.append(
                f"**Improve Assessment-to-Interview Progression:** The largest funnel drop-off occurs at "
                f"**{stage}** ({bn['dropoff_pct']}% drop-off; {bn['conversion_pct']}% conversion). "
                "Investigate online test/aptitude/GD round attrition and align prep workshops with recruiter shortlisting tests."
            )
        else:
            recs.append(
                f"**Bolster Final Interview Conversion:** The largest funnel drop-off occurs at "
                f"**{stage}** ({bn['dropoff_pct']}% drop-off; {bn['conversion_pct']}% conversion). "
                "Expand mock personal interviews, case-study practice, and domain-specific technical/business prep."
            )

    if insights["associated_indicators"]:
        top_pos = [i for i in insights["associated_indicators"] if i["correlation_r"] > 0]
        top_neg = [i for i in insights["associated_indicators"] if i["correlation_r"] < 0]
        if top_pos:
            ind_str = ", ".join(
                f"{i['indicator']} (r = {i['correlation_r']:+.3f})" for i in top_pos[:2]
            )
            recs.append(
                f"**Monitor Key Readiness Indicators (Correlational):** In the current data, {ind_str} show the strongest "
                "positive association with placement. While correlation does not prove causation, early diagnostic tracking "
                "of students scoring lower on these indicators can guide voluntary coaching."
            )
        if top_neg:
            neg_ind = top_neg[0]
            recs.append(
                f"**Address Academic Backlog Risk:** {neg_ind['indicator']} shows a negative association with placement "
                f"(r = {neg_ind['correlation_r']:+.3f}). Early academic mentoring to clear backlogs may improve eligibility "
                "for campus drives."
            )

    if insights["top_companies"]:
        top_comp = insights["top_companies"][0]
        recs.append(
            f"**Deepen High-Package Recruiter Partnerships:** {top_comp['company']} leads compensation in this view "
            f"(avg ₹{top_comp['avg_package_lpa']:.2f} LPA across {top_comp['hires']} hire(s)). Reviewing their selection "
            "criteria and alumni feedback can help prepare future cohorts for premium roles."
        )

    if not recs:
        recs.append(
            "Insufficient variation or required columns in the current filtered slice to generate automated recommendations. "
            "Try broadening filters or uploading a fuller dataset."
        )

    insights["recommendations"] = recs
    return insights
