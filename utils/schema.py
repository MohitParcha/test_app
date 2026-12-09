"""Schema definitions, color palette, and metric glossary for Campus Placement Intelligence System."""

from typing import Dict, List

# Consistent corporate business-school palette
PALETTE = {
    "navy": "#1B365D",
    "slate_blue": "#2C5282",
    "teal": "#0D9488",
    "sky": "#0284C7",
    "amber": "#D97706",
    "crimson": "#DC2626",
    "muted": "#64748B",
    "light_bg": "#F8FAFC",
    "border": "#E2E8F0",
    "placed": "#0D9488",
    "not_placed": "#DC2626",
    "opted_out": "#94A3B8",
}

STATUS_COLOR_MAP = {
    "Placed": PALETTE["placed"],
    "Not Placed": PALETTE["not_placed"],
    "Opted Out": PALETTE["opted_out"],
}

EXPECTED_COLUMNS: List[str] = [
    "Student_ID",
    "Department",
    "Graduation_Year",
    "CGPA",
    "Backlogs",
    "Aptitude_Score",
    "Communication_Score",
    "Internship_Count",
    "Certification_Count",
    "Applications_Sent",
    "Shortlists",
    "Interviews_Attended",
    "Offers_Received",
    "Placement_Status",
    "Company_Name",
    "Package_LPA",
    "Training_Hours",
    "Training_Cost_INR",
]

NUMERIC_COLUMNS: List[str] = [
    "Graduation_Year",
    "CGPA",
    "Backlogs",
    "Aptitude_Score",
    "Communication_Score",
    "Internship_Count",
    "Certification_Count",
    "Applications_Sent",
    "Shortlists",
    "Interviews_Attended",
    "Offers_Received",
    "Package_LPA",
    "Training_Hours",
    "Training_Cost_INR",
]

INTEGER_COLUMNS: List[str] = [
    "Graduation_Year",
    "Backlogs",
    "Internship_Count",
    "Certification_Count",
    "Applications_Sent",
    "Shortlists",
    "Interviews_Attended",
    "Offers_Received",
]

CATEGORICAL_COLUMNS: List[str] = [
    "Student_ID",
    "Department",
    "Placement_Status",
    "Company_Name",
]

# Columns whose values should not be negative
NON_NEGATIVE_COLUMNS: List[str] = [
    "Backlogs",
    "Aptitude_Score",
    "Communication_Score",
    "Internship_Count",
    "Certification_Count",
    "Applications_Sent",
    "Shortlists",
    "Interviews_Attended",
    "Offers_Received",
    "Package_LPA",
    "Training_Hours",
    "Training_Cost_INR",
]

# Column value bounds for quality checks (column: (min_val, max_val))
RANGE_RULES = {
    "CGPA": (0.0, 10.0),
    "Aptitude_Score": (0.0, 100.0),
    "Communication_Score": (0.0, 100.0),
    "Graduation_Year": (2000, 2100),
}

PERFORMANCE_INDICATORS: Dict[str, str] = {
    "CGPA": "Cumulative Grade Point Average (0–10 scale)",
    "Internship_Count": "Number of completed internships prior to placement",
    "Certification_Count": "Number of relevant professional certifications",
    "Aptitude_Score": "Quantitative and logical aptitude assessment score (0–100)",
    "Communication_Score": "Business communication & GD/PI readiness score (0–100)",
    "Training_Hours": "Total placement preparation & training hours attended",
    "Backlogs": "Number of active or historical academic backlogs",
}

METRIC_GLOSSARY: Dict[str, str] = {
    "Total Students": "Count of unique student records in the current filtered view (uses unique Student_ID when available).",
    "Total Placed": "Number of students whose Placement_Status is 'Placed'.",
    "Placement Percentage": "Share of total students in the filtered view who are placed: (Total Placed / Total Students) × 100.",
    "Average Package (LPA)": "Mean annual compensation in Lakhs Per Annum (LPA), calculated strictly across placed students with a valid positive Package_LPA.",
    "Highest Package (LPA)": "Maximum annual compensation in LPA among placed students with a valid positive Package_LPA.",
    "Total Offers Received": "Sum of Offers_Received across students in the filtered view (can exceed Total Placed when students hold multiple offers).",
    "Application-to-Shortlist Rate": "Total Shortlists divided by Total Applications Sent across students with valid funnel counts.",
    "Shortlist-to-Interview Rate": "Total Interviews Attended divided by Total Shortlists across students with valid funnel counts.",
    "Interview-to-Offer Rate": "Total Offers Received divided by Total Interviews Attended across students with valid funnel counts.",
}
