"""CSV loading, schema validation, data quality reporting, and cleaning helpers."""

from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

from utils.schema import (
    EXPECTED_COLUMNS,
    INTEGER_COLUMNS,
    NON_NEGATIVE_COLUMNS,
    NUMERIC_COLUMNS,
    RANGE_RULES,
)

SAMPLE_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_campus_placement.csv"


@dataclass
class ValidationReport:
    """Structured summary of dataset validation checks."""

    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    row_count: int = 0
    column_count: int = 0
    available_columns: List[str] = field(default_factory=list)
    missing_expected_columns: List[str] = field(default_factory=list)
    extra_columns: List[str] = field(default_factory=list)
    duplicate_rows: int = 0
    duplicate_student_ids: int = 0
    missing_values_by_column: Dict[str, int] = field(default_factory=dict)
    invalid_type_counts: Dict[str, int] = field(default_factory=dict)
    range_anomalies: Dict[str, int] = field(default_factory=dict)
    funnel_inconsistencies: int = 0


def read_csv_safely(source: Union[Path, str, BytesIO, Any]) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
    """Read a CSV file from disk or an uploaded file-like object with encoding fallbacks."""
    try:
        if hasattr(source, "seek"):
            source.seek(0)
        raw_bytes = source.read() if hasattr(source, "read") else Path(source).read_bytes()
    except Exception as exc:
        return None, f"Unable to read the provided file: {exc}"

    if not raw_bytes or (isinstance(raw_bytes, (bytes, bytearray)) and len(raw_bytes.strip()) == 0):
        return None, "The uploaded CSV file is empty (0 bytes)."

    last_error = None
    for encoding in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            df = pd.read_csv(BytesIO(raw_bytes), encoding=encoding)
            return df, None
        except pd.errors.EmptyDataError:
            return None, "The uploaded CSV file contains no data or headers."
        except pd.errors.ParserError as exc:
            return None, f"Malformed CSV structure: {exc}"
        except UnicodeDecodeError as exc:
            last_error = exc
            continue
        except Exception as exc:
            return None, f"Failed to parse CSV file: {exc}"

    return None, f"Unable to decode CSV file encoding ({last_error}). Please save as UTF-8 CSV."


def _normalize_placement_status(series: pd.Series) -> pd.Series:
    """Normalize common placement status labels while keeping unrecognized values readable."""
    mapping = {
        "placed": "Placed",
        "not placed": "Not Placed",
        "unplaced": "Not Placed",
        "not_placed": "Not Placed",
        "opted out": "Opted Out",
        "opted_out": "Opted Out",
        "opt out": "Opted Out",
        "higher studies": "Opted Out",
    }

    def _clean(val: Any) -> Any:
        if pd.isna(val):
            return np.nan
        text = str(val).strip()
        if not text:
            return np.nan
        lowered = text.lower()
        return mapping.get(lowered, text.title())

    return series.map(_clean)


def _clean_text_column(series: pd.Series) -> pd.Series:
    """Trim whitespace and convert empty/placeholder strings to NaN."""
    placeholders = {"", "na", "n/a", "none", "null", "nan", "-"}

    def _clean(val: Any) -> Any:
        if pd.isna(val):
            return np.nan
        text = str(val).strip()
        if text.lower() in placeholders:
            return np.nan
        return text

    return series.map(_clean)


def validate_and_clean_dataset(raw_df: Optional[pd.DataFrame]) -> Tuple[pd.DataFrame, ValidationReport]:
    """Validate an uploaded placement DataFrame and return a cleaned copy plus report."""
    report = ValidationReport(is_valid=False)

    if raw_df is None:
        report.errors.append("No dataset was loaded.")
        return pd.DataFrame(), report

    df = raw_df.copy()
    df.columns = [str(col).strip() for col in df.columns]

    report.row_count = int(len(df))
    report.column_count = int(len(df.columns))

    if df.empty or len(df.columns) == 0:
        report.errors.append("The dataset has 0 rows or 0 columns. At least one student record is required.")
        return pd.DataFrame(), report

    matched_expected = [col for col in EXPECTED_COLUMNS if col in df.columns]
    missing_expected = [col for col in EXPECTED_COLUMNS if col not in df.columns]
    extra_cols = [col for col in df.columns if col not in EXPECTED_COLUMNS]

    report.available_columns = matched_expected
    report.missing_expected_columns = missing_expected
    report.extra_columns = extra_cols

    # Require enough recognizable placement schema columns to avoid nonsense uploads
    if len(matched_expected) < 2:
        report.errors.append(
            "The uploaded CSV does not match the Campus Placement Intelligence schema. "
            f"Found only {len(matched_expected)} expected column(s): {matched_expected}. "
            "Expected fields include Student_ID, Department, Graduation_Year, Placement_Status, CGPA, Package_LPA, etc."
        )
        return pd.DataFrame(), report

    if missing_expected:
        report.warnings.append(
            f"{len(missing_expected)} optional/expected column(s) are missing: {', '.join(missing_expected)}. "
            "Dependent metrics and charts will automatically adapt to the available columns."
        )

    # Duplicate checks before coercion
    report.duplicate_rows = int(df.duplicated().sum())
    if report.duplicate_rows > 0:
        report.warnings.append(f"Found {report.duplicate_rows} exact duplicate row(s) in the dataset.")

    if "Student_ID" in df.columns:
        df["Student_ID"] = _clean_text_column(df["Student_ID"])
        dup_ids = int(df["Student_ID"].dropna().duplicated().sum())
        report.duplicate_student_ids = dup_ids
        if dup_ids > 0:
            report.warnings.append(
                f"Found {dup_ids} duplicate Student_ID record(s). Metrics use unique Student_ID counts where applicable."
            )

    # Clean text/categorical columns
    for col in ("Department", "Company_Name"):
        if col in df.columns:
            df[col] = _clean_text_column(df[col])

    if "Placement_Status" in df.columns:
        df["Placement_Status"] = _normalize_placement_status(df["Placement_Status"])

    # Numeric type validation & safe coercion
    for col in NUMERIC_COLUMNS:
        if col not in df.columns:
            continue
        raw_non_null = df[col].dropna()
        # Exclude pure whitespace strings treated as missing
        if raw_non_null.dtype == object:
            non_blank = raw_non_null[raw_non_null.astype(str).str.strip() != ""]
        else:
            non_blank = raw_non_null

        coerced = pd.to_numeric(df[col], errors="coerce")
        if len(non_blank) > 0:
            coerced_non_blank = pd.to_numeric(non_blank, errors="coerce")
            invalid_count = int(coerced_non_blank.isna().sum())
            if invalid_count > 0:
                report.invalid_type_counts[col] = invalid_count
        df[col] = coerced

        # Check negative values
        anomaly_count = 0
        if col in NON_NEGATIVE_COLUMNS:
            anomaly_count += int((df[col] < 0).sum())
        if col in RANGE_RULES:
            min_v, max_v = RANGE_RULES[col]
            anomaly_count += int(((df[col] < min_v) | (df[col] > max_v)).sum())
        if anomaly_count > 0:
            report.range_anomalies[col] = anomaly_count

        if col in INTEGER_COLUMNS:
            df[col] = df[col].round().astype("Int64")

    if report.invalid_type_counts:
        details = ", ".join(f"{k} ({v})" for k, v in report.invalid_type_counts.items())
        report.warnings.append(
            f"Non-numeric values were detected and converted to missing (NaN) in: {details}."
        )

    if report.range_anomalies:
        details = ", ".join(f"{k} ({v})" for k, v in report.range_anomalies.items())
        report.warnings.append(
            f"Out-of-range or negative values detected in: {details}. Review source data if unexpected."
        )

    # Check funnel logical consistency if columns exist
    funnel_cols = ["Applications_Sent", "Shortlists", "Interviews_Attended", "Offers_Received"]
    if all(col in df.columns for col in funnel_cols):
        valid_funnel = df[funnel_cols].dropna()
        inconsistent = (
            (valid_funnel["Shortlists"] > valid_funnel["Applications_Sent"])
            | (valid_funnel["Interviews_Attended"] > valid_funnel["Shortlists"])
            | (valid_funnel["Offers_Received"] > valid_funnel["Interviews_Attended"])
        )
        report.funnel_inconsistencies = int(inconsistent.sum())
        if report.funnel_inconsistencies > 0:
            report.warnings.append(
                f"Found {report.funnel_inconsistencies} record(s) where downstream funnel counts exceed upstream stages "
                "(e.g., Shortlists > Applications_Sent)."
            )

    # Missing values summary across available expected columns
    missing_summary: Dict[str, int] = {}
    for col in matched_expected:
        na_count = int(df[col].isna().sum())
        if na_count > 0:
            missing_summary[col] = na_count
    report.missing_values_by_column = missing_summary

    report.is_valid = True
    return df, report


def load_sample_dataset() -> Tuple[pd.DataFrame, ValidationReport, Optional[str]]:
    """Load and validate the bundled sample dataset."""
    if not SAMPLE_DATA_PATH.exists():
        return pd.DataFrame(), ValidationReport(
            is_valid=False,
            errors=[f"Sample dataset file not found at {SAMPLE_DATA_PATH}."],
        ), f"Sample dataset missing at {SAMPLE_DATA_PATH}"

    raw_df, err = read_csv_safely(SAMPLE_DATA_PATH)
    if err:
        return pd.DataFrame(), ValidationReport(is_valid=False, errors=[err]), err

    cleaned_df, report = validate_and_clean_dataset(raw_df)
    return cleaned_df, report, None
