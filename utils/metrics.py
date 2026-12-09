"""KPI and recruitment funnel calculations with column-aware safety guards."""

from typing import Any, Dict, Optional

import pandas as pd


def get_student_count(df: pd.DataFrame) -> int:
    """Return unique Student_ID count if available, otherwise row count."""
    if df.empty:
        return 0
    if "Student_ID" in df.columns and df["Student_ID"].notna().any():
        non_null_unique = int(df["Student_ID"].dropna().nunique())
        null_rows = int(df["Student_ID"].isna().sum())
        return non_null_unique + null_rows
    return int(len(df))


def get_placed_mask(df: pd.DataFrame) -> pd.Series:
    """Return a boolean Series marking rows with Placement_Status == 'Placed'."""
    if "Placement_Status" not in df.columns or df.empty:
        return pd.Series(False, index=df.index)
    return df["Placement_Status"].fillna("").astype(str).str.strip().str.lower() == "placed"


def calculate_executive_kpis(df: pd.DataFrame) -> Dict[str, Optional[float]]:
    """Compute core placement KPIs dynamically from available columns."""
    total_students = get_student_count(df)
    has_status = "Placement_Status" in df.columns
    has_package = "Package_LPA" in df.columns
    has_offers = "Offers_Received" in df.columns

    placed_mask = get_placed_mask(df)
    if has_status and not df.empty:
        if "Student_ID" in df.columns and df["Student_ID"].notna().any():
            placed_df = df[placed_mask]
            total_placed = get_student_count(placed_df)
        else:
            total_placed = int(placed_mask.sum())
        placement_pct = (total_placed / total_students * 100.0) if total_students > 0 else 0.0
    else:
        total_placed = None
        placement_pct = None

    avg_package: Optional[float] = None
    highest_package: Optional[float] = None
    if has_package and not df.empty:
        if has_status:
            pkg_series = df.loc[placed_mask, "Package_LPA"].dropna()
        else:
            pkg_series = df["Package_LPA"].dropna()
        pkg_series = pkg_series[pkg_series > 0]
        if not pkg_series.empty:
            avg_package = float(pkg_series.mean())
            highest_package = float(pkg_series.max())

    total_offers: Optional[int] = None
    if has_offers and not df.empty:
        offers_series = df["Offers_Received"].dropna()
        if not offers_series.empty:
            total_offers = int(offers_series.clip(lower=0).sum())
        else:
            total_offers = 0

    return {
        "total_students": total_students,
        "total_placed": total_placed,
        "placement_pct": placement_pct,
        "avg_package": avg_package,
        "highest_package": highest_package,
        "total_offers": total_offers,
    }


def calculate_funnel_metrics(df: pd.DataFrame) -> Dict[str, Any]:
    """Compute recruitment funnel totals and stage-to-stage conversion percentages."""
    cols = {
        "applications": "Applications_Sent",
        "shortlists": "Shortlists",
        "interviews": "Interviews_Attended",
        "offers": "Offers_Received",
    }
    totals: Dict[str, Optional[int]] = {}
    for key, col in cols.items():
        if col in df.columns and not df.empty:
            series = df[col].dropna()
            totals[key] = int(series.clip(lower=0).sum()) if not series.empty else 0
        else:
            totals[key] = None

    def _safe_rate(num: Optional[int], den: Optional[int]) -> Optional[float]:
        if num is None or den is None or den <= 0:
            return None
        return float(num / den * 100.0)

    return {
        **totals,
        "app_to_shortlist_pct": _safe_rate(totals["shortlists"], totals["applications"]),
        "shortlist_to_interview_pct": _safe_rate(totals["interviews"], totals["shortlists"]),
        "interview_to_offer_pct": _safe_rate(totals["offers"], totals["interviews"]),
    }


def format_int(value: Optional[float]) -> str:
    return f"{int(round(value)):,}" if value is not None else "N/A"


def format_pct(value: Optional[float], decimals: int = 1) -> str:
    return f"{value:.{decimals}f}%" if value is not None else "N/A"


def format_lpa(value: Optional[float], decimals: int = 2) -> str:
    return f"₹{value:.{decimals}f} LPA" if value is not None else "N/A"


def format_inr(value: Optional[float]) -> str:
    return f"₹{value:,.0f}" if value is not None else "N/A"
