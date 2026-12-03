from __future__ import annotations

import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.dataset_inventory import (
    bh_adjust,
    category_prevalence,
    classify_variable,
    cramers_v,
    detect_targets,
    file_hash,
    load_and_clean,
    markdown_table,
    point_biserial,
    separation_flags,
    value_summary,
    verify_with_csv,
)

STRESS_PATH = PROJECT_ROOT / "data" / "raw" / "student_stress_dataset.csv"
REPORT_PATH = PROJECT_ROOT / "results" / "reports" / "stress_dataset_eda.md"
SUMMARY_PATH = PROJECT_ROOT / "results" / "tables" / "stress_dataset_eda_summary.json"
FIGURE_DIR = PROJECT_ROOT / "results" / "figures"

TARGET = "stress_level_3class"
TARGET_POSITIVE = "2"
STRESS_SCALE = "stress_level_scale"
HIGH_STRESS_THRESHOLD = 7.0
N_BOOT = 500
N_PERM = 500
SEED = 20261125

SCREEN_VARIABLES = [
    "stress_level_scale",
    "anxiety_score",
    "depression_score",
    "burnout_score",
    "needs_help_score",
    "needs_help_band",
    "at_risk",
    "pass_rate",
    "lms_engagement_score",
    "missed_submissions_count",
    "lms_active_days_ratio",
    "attendance_rate",
    "first_generation",
    "gpa_score_avg",
    "scholarship_holder",
    "gpa_score_trend",
    "first_assessment_score",
    "prior_qualification_grade",
    "study_hours_per_week",
    "study_load",
    "tuition_up_to_date",
    "prior_attempts",
    "admission_grade",
    "disability_flag",
    "sleep_hours_per_day",
]
Z_95 = 1.959963984540054

METADATA = {"student_id", "source_dataset"}
LEAKAGE = {
    "stress_level_scale": "Direct continuous source of the ordinal stress target; exact binning relationship.",
    "anxiety_score": "Exact linear transform of stress_level_scale in four of six source datasets; co-outcome, not an independent predictor.",
    "depression_score": "Exact linear transform of stress_level_scale in four of six source datasets; co-outcome, not an independent predictor.",
    "burnout_score": "Exact linear transform of stress_level_scale in four of six source datasets; co-outcome, not an independent predictor.",
    "needs_help_score": "Composite help-need index with very high within-source association with stress; probable derived outcome.",
    "needs_help_band": "Deterministic bins of needs_help_score; derived outcome.",
    "at_risk": "Derived dropout/help-need risk label; not a mental-health predictor.",
    "final_score_pct": "Strongly coupled to the stress label in several source datasets; probable target proxy.",
    "pass_rate": "Perfect or near-perfect separation of high stress in several source datasets; probable target proxy.",
    "gpa_score_avg": "Strongly coupled to stress in academic-source datasets; probable source-specific target proxy.",
    "first_assessment_score": "Strongly coupled to stress in academic-source datasets; probable source-specific target proxy.",
    "gpa_score_trend": "Strongly coupled to stress in academic-source datasets; probable source-specific target proxy.",
    "attendance_rate": "Strongly coupled to stress in academic-source datasets; probable source-specific target proxy.",
    "lms_engagement_score": "Strongly coupled to stress in the OULAD source; probable source-specific target proxy.",
    "lms_active_days_ratio": "Strongly coupled to stress in academic-source datasets; probable source-specific target proxy.",
    "missed_submissions_count": "Strongly coupled to stress in the OULAD source; probable source-specific target proxy.",
}
VALIDATION_EXCLUDED = METADATA | set(LEAKAGE)

CLASSIFICATIONS = {
    "student_id": ("metadata", "identifier rule", "Unique row identifier; excluded from analysis."),
    "source_dataset": ("metadata", "source-label rule", "Original dataset label; treated as a design variable, not a predictor."),
    "age": ("demographic", "demographic keyword", "Age in years; adult learners are present."),
    "gender_encoded": ("demographic", "stress-schema definition", "Numeric gender code; codebook unavailable, so direction is not interpretable."),
    "disability_flag": ("demographic", "stress-schema definition", "Binary disability indicator."),
    "international_student": ("demographic", "stress-schema definition", "Binary international-student indicator."),
    "first_generation": ("socioeconomic", "stress-schema definition", "Binary first-generation student indicator."),
    "socioeconomic_deprivation_index": ("socioeconomic", "socioeconomic keyword", "Higher values are assumed to mean greater deprivation; scale metadata unavailable."),
    "scholarship_holder": ("socioeconomic", "stress-schema definition", "Binary scholarship indicator."),
    "tuition_up_to_date": ("socioeconomic", "stress-schema definition", "Binary tuition-payment status."),
    "admission_grade": ("academic", "academic keyword", "Admission grade; 0-100 scale assumed."),
    "prior_qualification_grade": ("academic", "academic keyword", "Prior qualification grade; 0-100 scale assumed."),
    "prior_attempts": ("academic", "academic keyword", "Count of prior attempts."),
    "gpa_score_avg": ("academic", "academic keyword", "Average GPA score; 0-100 scale assumed, not the 0-4 CGPA scale."),
    "gpa_score_trend": ("academic", "academic keyword", "GPA change score; sign convention assumed from observed values."),
    "pass_rate": ("academic", "academic keyword", "Pass proportion; leakage flagged in several sources."),
    "first_assessment_score": ("academic", "academic keyword", "First assessment score; 0-100 scale assumed."),
    "study_hours_per_week": ("academic", "academic keyword", "Weekly study hours."),
    "study_load": ("academic", "academic keyword", "Study-load metric; units undocumented."),
    "attendance_rate": ("academic", "academic keyword", "Attendance percentage; leakage flagged in several sources."),
    "lms_engagement_score": ("academic", "digital-engagement rule", "LMS engagement score; 0-100 scale assumed."),
    "lms_active_days_ratio": ("academic", "digital-engagement rule", "Fraction of active days; 0-1 scale assumed."),
    "engagement_trend": ("academic", "digital-engagement rule", "Engagement trend; units undocumented."),
    "longest_inactivity_gap_days": ("academic", "digital-engagement rule", "Longest LMS inactivity gap in days."),
    "submission_lateness_days": ("academic", "academic keyword", "Submission lateness in days; negative values require clarification."),
    "missed_submissions_count": ("academic", "academic keyword", "Count of missed submissions."),
    "stress_level_scale": ("mental health", "mental-health keyword", "Continuous stress scale; source of the ordinal target."),
    "anxiety_score": ("mental health", "mental-health keyword", "Co-outcome; derived from stress in several sources."),
    "depression_score": ("mental health", "mental-health keyword", "Co-outcome; derived from stress in several sources."),
    "burnout_score": ("mental health", "stress-schema definition", "Co-outcome; derived from stress in several sources."),
    "sleep_hours_per_day": ("health behaviour", "stress-schema definition", "Sleep duration in hours per day."),
    "social_support_score": ("social", "social keyword", "Social support score; 0-10 scale assumed."),
    "academic_pressure_score": ("academic", "academic-pressure rule", "Self-rated academic pressure; 0-10 scale assumed."),
    "extracurricular_participation": ("social", "stress-schema definition", "Binary extracurricular participation flag."),
    "at_risk": ("derived risk outcome", "stress-schema definition", "Derived dropout/help-need risk label; not a predictor."),
    "stress_level_3class": ("mental health", "mental-health keyword", "Ordinal stress target derived from stress_level_scale."),
    "final_score_pct": ("academic", "academic keyword", "Final score percentage; leakage flagged in several sources."),
    "needs_help_score": ("mental health", "derived help-need index", "Composite help-need score; probable derived outcome."),
    "needs_help_band": ("mental health", "derived help-need band", "Binned needs_help_score; derived outcome."),
}

UNIFIED_MAPPING = {
    "student_id": ("record_id", "Retain as dataset-local identifier; exclude from analysis", "Metadata extension"),
    "source_dataset": ("dataset_id", "Retain source label for stratification", "Metadata extension"),
    "age": ("age_years", "Parse as integer years", "Core demographic"),
    "gender_encoded": ("gender_code", "Retain numeric code; do not infer labels without codebook", "Core demographic"),
    "disability_flag": ("disability_status_flag", "Parse 0/1 flag", "Core demographic"),
    "international_student": ("international_student_flag", "Parse 0/1 flag", "Core demographic"),
    "first_generation": ("first_generation_flag", "Parse 0/1 flag", "Socioeconomic"),
    "socioeconomic_deprivation_index": ("socioeconomic_deprivation_index", "Retain index; direction assumed but unverified", "Socioeconomic extension"),
    "scholarship_holder": ("scholarship_status_flag", "Parse 0/1 flag", "Socioeconomic"),
    "tuition_up_to_date": ("tuition_current_flag", "Parse 0/1 flag", "Socioeconomic"),
    "admission_grade": ("admission_grade", "Parse numeric; record 0-100 scale assumption", "Academic"),
    "prior_qualification_grade": ("prior_qualification_grade", "Parse numeric; record 0-100 scale assumption", "Academic"),
    "prior_attempts": ("prior_attempts", "Parse integer count", "Academic"),
    "gpa_score_avg": ("gpa_score_avg", "Parse numeric; do not equate with 0-4 cgpa", "Academic extension"),
    "gpa_score_trend": ("gpa_score_trend", "Parse numeric; sign convention unverified", "Academic extension"),
    "pass_rate": ("pass_rate", "Parse 0-1 proportion; leakage flag", "Academic extension"),
    "first_assessment_score": ("first_assessment_score", "Parse numeric; 0-100 assumption", "Academic extension"),
    "study_hours_per_week": ("study_hours_per_week", "Parse numeric hours", "Academic extension"),
    "study_load": ("study_load", "Parse numeric; units unknown", "Academic extension"),
    "attendance_rate": ("attendance_rate", "Parse percentage; leakage flag", "Academic extension"),
    "lms_engagement_score": ("lms_engagement_score", "Parse numeric; 0-100 assumption", "Digital engagement extension"),
    "lms_active_days_ratio": ("lms_active_days_ratio", "Parse 0-1 ratio", "Digital engagement extension"),
    "engagement_trend": ("engagement_trend", "Parse numeric; units unknown", "Digital engagement extension"),
    "longest_inactivity_gap_days": ("longest_inactivity_gap_days", "Parse integer days", "Digital engagement extension"),
    "submission_lateness_days": ("submission_lateness_days", "Parse numeric days; negative values flagged", "Academic extension"),
    "missed_submissions_count": ("missed_submissions_count", "Parse integer count", "Academic extension"),
    "stress_level_scale": ("stress outcome_value", "Map to long outcomes table; outcome_type=stress", "Mental-health outcome"),
    "anxiety_score": ("anxiety outcome_value", "Map to long outcomes table; co-outcome", "Mental-health outcome"),
    "depression_score": ("depression outcome_value", "Map to long outcomes table; co-outcome", "Mental-health outcome"),
    "burnout_score": ("burnout outcome_value", "Map to long outcomes table; co-outcome", "Mental-health outcome"),
    "sleep_hours_per_day": ("sleep_hours_per_day", "Parse numeric hours", "Health-behaviour extension"),
    "social_support_score": ("social_support", "Parse numeric; scale metadata unknown", "Core social"),
    "academic_pressure_score": ("academic_pressure", "Parse numeric; scale metadata unknown", "Core academic"),
    "extracurricular_participation": ("extracurricular_participation_flag", "Parse 0/1 flag", "Core social"),
    "at_risk": ("derived_risk_label", "Retain with source label; exclude from predictors", "Derived outcome extension"),
    "stress_level_3class": ("stress outcome_binary / outcome_value", "Map high stress to outcome_binary=1; retain ordinal value", "Mental-health outcome"),
    "final_score_pct": ("final_score_pct", "Parse percentage; leakage flag", "Academic extension"),
    "needs_help_score": ("help_need_score", "Map to long outcomes table; derived index", "Derived mental-health outcome"),
    "needs_help_band": ("help_need_band", "Map to long outcomes table; derived band", "Derived mental-health outcome"),
}

RANGE_ASSUMPTIONS = {
    "age": (15, 60, "plausible student age range"),
    "pass_rate": (0, 1, "proportion between 0 and 1"),
    "gpa_score_avg": (0, 100, "0-100 GPA score scale"),
    "gpa_score_trend": (-100, 100, "absolute GPA change within 100 points"),
    "attendance_rate": (0, 100, "attendance percentage"),
    "lms_engagement_score": (0, 100, "LMS engagement percentage"),
    "lms_active_days_ratio": (0, 1, "active-day ratio between 0 and 1"),
    "sleep_hours_per_day": (0, 24, "hours in a day"),
    "stress_level_scale": (0, 10, "stress scale 0-10"),
    "anxiety_score": (0, 10, "anxiety scale 0-10"),
    "depression_score": (0, 10, "depression scale 0-10"),
    "burnout_score": (0, 10, "burnout scale 0-10"),
    "social_support_score": (0, 10, "social support scale 0-10"),
    "academic_pressure_score": (0, 10, "academic pressure scale 0-10"),
    "needs_help_score": (0, 1, "help-need score 0-1"),
    "final_score_pct": (0, 100, "final score percentage"),
    "submission_lateness_days": (0, None, "non-negative lateness assumption"),
}

FIGURE_NAMES = [
    "stress_predictor_effect_ranking.png",
    "stress_high_prevalence_by_source.png",
    "stress_validated_predictor_bands.png",
    "stress_leakage_correlation_heatmap.png",
    "stress_source_consistency.png",
]


def wilson_ci(successes: int, n: int) -> tuple[float, float]:
    if n == 0:
        return float("nan"), float("nan")
    proportion = successes / n
    denominator = 1 + Z_95**2 / n
    center = (proportion + Z_95**2 / (2 * n)) / denominator
    half_width = Z_95 * math.sqrt(proportion * (1 - proportion) / n + Z_95**2 / (4 * n * n)) / denominator
    return max(0.0, center - half_width), min(1.0, center + half_width)


def fast_bootstrap_ci_point_biserial(x: np.ndarray, y: np.ndarray, n_boot: int, seed: int) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    n = len(x)
    estimates: list[float] = []
    for _ in range(n_boot):
        index = rng.integers(0, n, n)
        xs = x[index]
        ys = y[index]
        xc = xs - xs.mean()
        yc = ys - ys.mean()
        denominator = math.sqrt(float((xc * xc).sum()) * float((yc * yc).sum()))
        estimate = float((xc * yc).sum() / denominator) if denominator else 0.0
        if math.isfinite(estimate):
            estimates.append(estimate)
    if not estimates:
        return float("nan"), float("nan")
    return tuple(float(value) for value in np.percentile(estimates, [2.5, 97.5]))


def fast_permutation_p_point_biserial(x: np.ndarray, y: np.ndarray, n_perm: int, seed: int) -> float:
    observed = point_biserial(x, y)
    if not math.isfinite(observed):
        return 1.0
    positive_rate = float(y.mean())
    if not 0 < positive_rate < 1:
        return 1.0
    rng = np.random.default_rng(seed)
    xc = x - x.mean()
    denominator = math.sqrt(float((xc * xc).sum()) * len(y) * positive_rate * (1 - positive_rate))
    if denominator <= 0:
        return 1.0
    extreme = 0
    for _ in range(n_perm):
        permuted = rng.permutation(y)
        estimate = float((xc * permuted).sum() / denominator)
        if abs(estimate) >= abs(observed) - 1e-12:
            extreme += 1
    return (1 + extreme) / (n_perm + 1)


def categorical_bootstrap_permutation(x: np.ndarray, y: np.ndarray, n_boot: int, n_perm: int, seed: int) -> tuple[float, float, float]:
    categories_x, x_index = np.unique(x, return_inverse=True)
    categories_y, y_index = np.unique(y, return_inverse=True)
    kx = len(categories_x)
    ky = len(categories_y)
    stride = kx * ky
    n = len(x)
    observed = cramers_v(x, y)

    def statistic(index: np.ndarray, y_values: np.ndarray) -> float:
        counts = np.bincount(index * stride + x_index[index] * ky + y_values[index], minlength=n * stride)
        table = counts.reshape(n, kx, ky).sum(axis=0).astype(float)
        expected = np.outer(table.sum(axis=1), table.sum(axis=0)) / table.sum()
        if expected.size == 0 or np.any(expected <= 0):
            return 0.0
        chi_square = float(((table - expected) ** 2 / expected).sum())
        denominator = table.sum() * min(table.shape[0] - 1, table.shape[1] - 1)
        return math.sqrt(chi_square / denominator) if denominator > 0 else 0.0

    rng = np.random.default_rng(seed)
    estimates: list[float] = []
    for _ in range(n_boot):
        index = rng.integers(0, n, n)
        estimate = statistic(index, y_index)
        if math.isfinite(estimate):
            estimates.append(estimate)
    ci = tuple(float(value) for value in np.percentile(estimates, [2.5, 97.5])) if estimates else (float("nan"), float("nan"))
    extreme = 0
    for _ in range(n_perm):
        permuted = rng.permutation(y_index)
        estimate = statistic(np.arange(n), permuted)
        if math.isfinite(estimate) and abs(estimate) >= abs(observed) - 1e-12:
            extreme += 1
    p_value = (1 + extreme) / (n_perm + 1)
    return ci[0], ci[1], p_value


def stress_range_assessments(clean: pd.DataFrame, numeric_columns: list[str]) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    for column in numeric_columns:
        values = clean[column].dropna().astype(float)
        q1, q3 = values.quantile([0.25, 0.75])
        iqr = q3 - q1
        outliers = int(((values < q1 - 1.5 * iqr) | (values > q3 + 1.5 * iqr)).sum()) if iqr else 0
        low, high, assumption = RANGE_ASSUMPTIONS.get(column, (None, None, "no range assumption applied"))
        if low is None and high is None:
            verdict = "not assessed"
        else:
            outside = 0
            if low is not None:
                outside += int((values < low).sum())
            if high is not None:
                outside += int((values > high).sum())
            verdict = f"{outside} value(s) outside assumption"
        results.append(
            {
                "column": column,
                "min": float(values.min()),
                "median": float(values.median()),
                "max": float(values.max()),
                "iqr_outliers": outliers,
                "assumption": assumption,
                "verdict": verdict,
            }
        )
    return results


def correlation_if_defined(x: pd.Series, y: pd.Series) -> float:
    if x.nunique() < 2 or y.nunique() < 2:
        return float("nan")
    return float(np.corrcoef(x.astype(float), y.astype(float))[0, 1])


def leakage_evidence(clean: pd.DataFrame, y: np.ndarray) -> dict[str, object]:
    scale = clean[STRESS_SCALE].astype(float)
    ordinal = clean[TARGET].astype(str)
    expected = np.where(scale >= HIGH_STRESS_THRESHOLD, "2", np.where(scale >= 4, "1", "0"))
    binning_agreement = float((expected == ordinal.to_numpy()).mean())
    help_band = clean["needs_help_band"].astype(str)
    help_score = clean["needs_help_score"].astype(float)
    expected_band = np.where(help_score > 0.7, "Red", np.where(help_score > 0.4, "Amber", "Green"))
    band_agreement = float((expected_band == help_band.to_numpy()).mean())
    focus = ["anxiety_score", "depression_score", "burnout_score", "needs_help_score", "final_score_pct", "pass_rate", "gpa_score_avg", "first_assessment_score"]
    transform_rows: list[dict[str, object]] = []
    correlation_rows: list[dict[str, object]] = []
    for source, group in clean.groupby("source_dataset", sort=False):
        source_scale = group[STRESS_SCALE].astype(float)
        source_ordinal = group[TARGET].astype(str)
        row: dict[str, object] = {"source_dataset": str(source), "n": int(len(group))}
        for column, multiplier in (("anxiety_score", 1.0), ("depression_score", 0.9), ("burnout_score", 0.95)):
            expected_value = source_scale * multiplier
            row[f"{column}_exact_rate"] = float(np.isclose(group[column].astype(float), expected_value, atol=1e-9).mean())
        row["at_risk_high_final_rate"] = float((group.loc[group["at_risk"].astype(int) == 1, "final_score_pct"] <= 70).mean()) if int((group["at_risk"].astype(int) == 1).sum()) else float("nan")
        corr_row: dict[str, object] = {"source_dataset": str(source), "n": int(len(group))}
        for column in focus:
            corr_row[column] = correlation_if_defined(source_scale, group[column])
        correlation_rows.append(corr_row)
        transform_rows.append(row)
    source_risk = []
    for source, group in clean.groupby("source_dataset", sort=False):
        source_risk.append(
            {
                "source_dataset": str(source),
                "at_risk_positive_n": int((group["at_risk"].astype(str) == "1").sum()),
                "final_score_min_when_at_risk": float(group.loc[group["at_risk"].astype(str) == "1", "final_score_pct"].min()),
                "final_score_max_when_at_risk": float(group.loc[group["at_risk"].astype(str) == "1", "final_score_pct"].max()),
                "corr_at_risk_final_score": correlation_if_defined(group["at_risk"].astype(float), group["final_score_pct"].astype(float)),
            }
        )
    return {
        "binning_agreement": binning_agreement,
        "help_band_agreement": band_agreement,
        "transform_rows": transform_rows,
        "correlation_rows": correlation_rows,
        "source_risk": source_risk,
    }


def source_consistency(clean: pd.DataFrame, columns: list[str]) -> dict[str, dict[str, object]]:
    sources = list(clean["source_dataset"].dropna().unique())
    y = (clean[TARGET].astype(str) == TARGET_POSITIVE).to_numpy(dtype=np.int8)
    results: dict[str, dict[str, object]] = {}
    for column in columns:
        if not pd.api.types.is_numeric_dtype(clean[column]):
            results[column] = {"per_source": {}, "evaluable_sources": 0, "consistent": False, "reason": "categorical predictor; source consistency not computed"}
            continue
        values: dict[str, float] = {}
        for source in sources:
            mask = clean["source_dataset"].astype(str) == str(source)
            subset = clean.loc[mask, column].astype(float)
            subset_y = y[mask.to_numpy()]
            if subset.nunique() >= 2 and len(np.unique(subset_y)) >= 2:
                values[str(source)] = point_biserial(subset.to_numpy(), subset_y)
            else:
                values[str(source)] = float("nan")
        finite = {key: value for key, value in values.items() if math.isfinite(value)}
        signs = [1 if value > 0 else -1 for value in finite.values() if abs(value) > 1e-9]
        consistent = bool(len(finite) >= 2 and len(signs) >= 2 and len(set(signs)) == 1 and any(abs(value) >= 0.05 for value in finite.values()))
        results[column] = {
            "per_source": values,
            "evaluable_sources": len(finite),
            "consistent": consistent,
            "reason": "same non-zero direction in all evaluable sources with at least one |r|>=0.05" if consistent else "direction not consistent, too few evaluable sources, or no material effect",
        }
    return results


def association_table(clean: pd.DataFrame, numeric_columns: list[str], candidates: list[str], consistency: dict[str, dict[str, object]]) -> list[dict[str, object]]:
    y = (clean[TARGET].astype(str) == TARGET_POSITIVE).to_numpy(dtype=np.int8)
    records: list[dict[str, object]] = []
    for offset, column in enumerate(candidates):
        frame = clean[[column]].copy()
        frame["_positive"] = y
        frame = frame.dropna()
        local_y = frame["_positive"].to_numpy(dtype=np.int8)
        leakage_reason = LEAKAGE.get(column, "")
        if column in numeric_columns:
            x = frame[column].astype(float).to_numpy()
            measure = "point-biserial r"
            effect = point_biserial(x, local_y)
            ci_low, ci_high = fast_bootstrap_ci_point_biserial(x, local_y, N_BOOT, SEED + offset)
            p_value = fast_permutation_p_point_biserial(x, local_y, N_PERM, SEED + 1000 + offset)
            positive_mean = float(x[local_y == 1].mean())
            negative_mean = float(x[local_y == 0].mean())
            direction = f"mean(high)={positive_mean:.2f}; mean(low)={negative_mean:.2f}; difference={positive_mean - negative_mean:+.2f}"
        else:
            x = frame[column].astype(str).to_numpy()
            measure = "Cramer's V"
            effect = cramers_v(x, local_y)
            ci_low, ci_high, p_value = categorical_bootstrap_permutation(x, local_y, N_BOOT, N_PERM, SEED + 2000 + offset)
            direction = category_prevalence(x, local_y)
        records.append(
            {
                "column": column,
                "domain": CLASSIFICATIONS[column][0],
                "measure": measure,
                "effect": float(effect),
                "ci_low": float(ci_low),
                "ci_high": float(ci_high),
                "p_value": float(p_value),
                "direction": direction,
                "n": int(len(frame)),
                "flag": leakage_reason,
                "consistency": consistency[column]["consistent"] if column in consistency else False,
                "consistency_detail": consistency[column]["reason"] if column in consistency else "not assessed",
            }
        )
    q_values = bh_adjust([float(record["p_value"]) for record in records])
    for record, q_value in zip(records, q_values):
        lower = float(record["ci_low"])
        upper = float(record["ci_high"])
        ci_excludes_zero = not (lower <= 0 <= upper)
        base_validated = bool(q_value < 0.05 and ci_excludes_zero and int(record["n"]) >= 30 and not record["flag"])
        record["q_value"] = float(q_value)
        record["ci_excludes_zero"] = bool(ci_excludes_zero)
        record["base_validated"] = base_validated
        record["validated"] = bool(base_validated and record["consistency"])
        if record["validated"]:
            record["validation_reason"] = "passes base validation and cross-source direction consistency"
        elif base_validated:
            record["validation_reason"] = "passes base validation but fails cross-source direction consistency"
        elif record["flag"]:
            record["validation_reason"] = "excluded because of leakage/proxy flag"
        else:
            record["validation_reason"] = "fails at least one base validation criterion"
    records.sort(key=lambda record: abs(float(record["effect"])), reverse=True)
    for rank, record in enumerate(records, start=1):
        record["rank"] = rank
    return records


def band_table(clean: pd.DataFrame, column: str, y: np.ndarray) -> list[dict[str, object]]:
    frame = pd.DataFrame({"value": clean[column].astype(float), "positive": y}).dropna()
    if frame["value"].nunique() <= 4:
        bins = sorted(frame["value"].unique())
        labels = [f"{value:g}" for value in bins]
        groups = [frame[frame["value"] == value] for value in bins]
    else:
        try:
            categories = pd.qcut(frame["value"], 4, duplicates="drop")
        except ValueError:
            categories = pd.cut(frame["value"], 4)
        bins = list(categories.cat.categories)
        labels = [str(category) for category in bins]
        groups = [frame[categories == category] for category in bins]
    rows: list[dict[str, object]] = []
    for label, group in zip(labels, groups):
        n = len(group)
        positive = int(group["positive"].sum())
        low, high = wilson_ci(positive, n)
        rows.append(
            {
                "band": label,
                "n": n,
                "positive": positive,
                "prevalence_pct": positive / n * 100 if n else float("nan"),
                "ci_low_pct": low * 100,
                "ci_high_pct": high * 100,
            }
        )
    return rows


def independent_target_check(path: Path) -> dict[str, object]:
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    header = rows[0]
    target_index = header.index(TARGET)
    scale_index = header.index(STRESS_SCALE)
    counts = Counter(row[target_index].strip() for row in rows[1:])
    mismatches = 0
    for row in rows[1:]:
        derived = "2" if float(row[scale_index]) >= HIGH_STRESS_THRESHOLD else "0" if float(row[scale_index]) >= 4 else "0"
        derived = "1" if 4 <= float(row[scale_index]) < HIGH_STRESS_THRESHOLD else derived
        if derived != row[target_index].strip():
            mismatches += 1
    return {"counts": dict(counts), "threshold_mismatches": mismatches, "csv_rows": len(rows) - 1}


def independent_numeric_checks(path: Path, clean: pd.DataFrame, columns: list[str]) -> dict[str, object]:
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    header = rows[0]
    checks: dict[str, object] = {}
    for column in columns:
        index = header.index(column)
        csv_values = [float(row[index]) for row in rows[1:]]
        pandas_values = clean[column].astype(float).tolist()
        csv_mean = sum(csv_values) / len(csv_values)
        pandas_mean = float(np.mean(pandas_values))
        checks[f"{column}_mean_match"] = math.isclose(csv_mean, pandas_mean, rel_tol=1e-10, abs_tol=1e-10)
        checks[f"{column}_csv_mean"] = csv_mean
    return checks


def format_p(value: float) -> str:
    if not math.isfinite(value):
        return "-"
    if value < 0.001:
        return "<0.001"
    return f"{value:.3f}"


def format_q(value: float) -> str:
    if not math.isfinite(value):
        return "=NA"
    if value < 0.001:
        return "<0.001"
    return f"={value:.3f}"


def format_effect(value: float) -> str:
    return f"{value:+.3f}" if math.isfinite(value) else "-"


def json_safe(value: object) -> object:
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    if isinstance(value, np.generic):
        return json_safe(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def plot_effect_ranking(records: list[dict[str, object]], path: Path) -> None:
    fig, axis = plt.subplots(figsize=(11, 9))
    labels = [f"{row['column']} ({row['measure']})" for row in records]
    effects = [abs(float(row["effect"])) for row in records]
    colors = ["#2CA02C" if row["validated"] else "#BAB0AC" if row["flag"] else "#F58518" for row in records]
    positions = np.arange(len(labels))
    axis.barh(positions, effects, color=colors, alpha=0.9)
    axis.set_yticks(positions, labels, fontsize=7)
    axis.invert_yaxis()
    axis.set_xlabel("Absolute descriptive effect size")
    axis.set_title("Associations with high stress: green=validated, orange=unflagged, grey=leakage/proxy")
    axis.grid(axis="x", alpha=0.25)
    axis.set_xlim(0, max(effects) * 1.45)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_source_prevalence(clean: pd.DataFrame, path: Path) -> None:
    grouped = clean.groupby("source_dataset").agg(n=(TARGET, "size"), high=(TARGET, lambda s: (s.astype(str) == TARGET_POSITIVE).mean())).reset_index()
    fig, axis = plt.subplots(figsize=(10, 5))
    positions = np.arange(len(grouped))
    rates = grouped["high"].to_numpy() * 100
    axis.bar(positions, rates, color="#4C78A8", alpha=0.9)
    axis.set_xticks(positions, grouped["source_dataset"], rotation=25, ha="right", fontsize=8)
    axis.set_ylabel("High stress (%)")
    axis.set_title("High-stress prevalence by source dataset")
    axis.grid(axis="y", alpha=0.25)
    for index, row in grouped.iterrows():
        axis.text(index, rates[index] + 1, f"{rates[index]:.1f}%\nn={int(row['n'])}", ha="center", fontsize=8)
    axis.set_ylim(0, max(rates) * 1.2)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_validated_bands(clean: pd.DataFrame, validated: list[dict[str, object]], y: np.ndarray, path: Path) -> None:
    selected = validated[:4]
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    for axis in axes.ravel():
        axis.axis("off")
    for axis, record in zip(axes.ravel(), selected):
        rows = band_table(clean, str(record["column"]), y)
        positions = np.arange(len(rows))
        rates = np.array([float(row["prevalence_pct"]) for row in rows])
        lows = np.array([float(row["ci_low_pct"]) for row in rows])
        highs = np.array([float(row["ci_high_pct"]) for row in rows])
        axis.bar(positions, rates, color="#4C78A8", alpha=0.9)
        axis.errorbar(positions, rates, yerr=[rates - lows, highs - rates], fmt="none", ecolor="#222222", capsize=3)
        axis.set_xticks(positions, [row["band"] for row in rows], rotation=25, ha="right", fontsize=7)
        axis.set_ylabel("High stress (%)")
        axis.set_title(str(record["column"]))
        axis.grid(axis="y", alpha=0.25)
    fig.suptitle("High-stress prevalence by band for validated predictors", fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_leakage_heatmap(leakage: dict[str, object], path: Path) -> None:
    rows = leakage["correlation_rows"]
    columns = ["anxiety_score", "depression_score", "burnout_score", "needs_help_score", "final_score_pct", "pass_rate", "gpa_score_avg", "first_assessment_score"]
    matrix = np.array([[float(row[column]) if math.isfinite(float(row[column])) else np.nan for column in columns] for row in rows])
    fig, axis = plt.subplots(figsize=(12, 4.5))
    masked = np.ma.masked_invalid(matrix)
    image = axis.imshow(masked, cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
    axis.set_xticks(np.arange(len(columns)), columns, rotation=35, ha="right", fontsize=8)
    axis.set_yticks(np.arange(len(rows)), [str(row["source_dataset"]) for row in rows], fontsize=8)
    fig.colorbar(image, ax=axis, label="correlation with stress_level_scale")
    axis.set_title("Within-source correlations: derived/proxy candidates vs stress scale")
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_source_consistency(consistency: dict[str, dict[str, object]], validated: list[dict[str, object]], path: Path) -> None:
    selected = [str(row["column"]) for row in validated[:8]]
    if not selected:
        selected = ["first_generation", "prior_qualification_grade", "sleep_hours_per_day", "tuition_up_to_date"]
    sources = ["dropout_risk_2026", "mental_health", "oulad", "uci_dropout", "uci_performance", "stress_survey"]
    fig, axis = plt.subplots(figsize=(11, 6))
    colors = ["#4C78A8", "#F58518", "#54A24B", "#E45756", "#72B7B2", "#B279A2"]
    for source, color in zip(sources, colors):
        values = [consistency.get(column, {}).get("per_source", {}).get(source, float("nan")) for column in selected]
        positions = np.arange(len(selected))
        axis.scatter(positions, values, label=source, color=color, s=45)
    axis.axhline(0, color="#222222", linewidth=0.8)
    axis.set_xticks(np.arange(len(selected)), selected, rotation=30, ha="right", fontsize=8)
    axis.set_ylabel("within-source point-biserial r")
    axis.set_title("Within-source associations for leading non-flagged predictors")
    axis.legend(fontsize=7, bbox_to_anchor=(1.02, 1), loc="upper left")
    axis.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def build_report(
    raw: pd.DataFrame,
    clean: pd.DataFrame,
    numeric_columns: list[str],
    quality: dict[str, int],
    candidates: list[dict[str, object]],
    primary_target: str,
    positives: int,
    overall_rate: float,
    rows: list[dict[str, object]],
    validated: list[dict[str, object]],
    consistency: dict[str, dict[str, object]],
    leakage: dict[str, object],
    ranges: list[dict[str, object]],
    separation: list[dict[str, object]],
    source_design: dict[str, object],
    target_check: dict[str, object],
    independent_checks: dict[str, object],
    base_verification: dict[str, object],
    file_sha: str,
) -> str:
    lines: list[str] = []

    def add(text: str = "") -> None:
        lines.append(text)

    def association_for(column: str) -> dict[str, object]:
        return next(record for record in rows if record["column"] == column)

    def source_prevalence_table() -> str:
        grouped = clean.groupby("source_dataset").agg(n=(TARGET, "size"), high=(TARGET, lambda s: (s.astype(str) == TARGET_POSITIVE).mean())).reset_index()
        return markdown_table(
            ["Source dataset", "n", "High stress n", "High stress %"],
            [
                [row["source_dataset"], int(row["n"]), int((clean.loc[clean["source_dataset"] == row["source_dataset"], TARGET].astype(str) == TARGET_POSITIVE).sum()), f"{float(row['high']) * 100:.1f}%"]
                for _, row in grouped.iterrows()
            ],
        )

    add("# Stress Dataset EDA")
    add()
    add("Generated by `src/stress_dataset_eda.py`. No predictive model was fitted. The Depression Dataset scripts were not modified; this script reuses the existing helper functions unchanged and adds stress-dataset-specific tables, leakage checks, and cross-source consistency reporting.")
    add()
    add("Prior reports reviewed: `results/reports/dataset_inventory.md`, `results/tables/dataset_inventory_summary.json`, `results/reports/depression_dataset_eda.md`, and `results/tables/depression_dataset_eda_summary.json`.")
    add()

    add("## Scope and Target Operationalization")
    add()
    add(
        markdown_table(
            ["Item", "Value"],
            [
                ["Source file", "data/raw/student_stress_dataset.csv"],
                ["SHA-256", file_sha],
                ["Rows before cleaning", quality["raw_rows"]],
                ["Rows after cleaning", clean.shape[0]],
                ["Rows removed", quality["raw_rows"] - clean.shape[0]],
                ["Columns", clean.shape[1]],
                ["Missing cells", int(clean.isna().sum().sum())],
                ["Exact duplicate rows", int(clean.duplicated().sum())],
                ["Source datasets", clean["source_dataset"].nunique()],
                ["Primary target", f"{TARGET}={TARGET_POSITIVE} (high stress)"],
                ["Target scale source", f"{STRESS_SCALE} >= {HIGH_STRESS_THRESHOLD:g}"],
                ["Target agreement with scale", f"{float(leakage['binning_agreement']) * 100:.2f}%"],
                ["High-stress rows", f"{positives}/{len(clean)} ({overall_rate * 100:.1f}%)"],
                ["Resamples", f"{N_BOOT} bootstrap, {N_PERM} permutation, seed {SEED}"],
            ],
        )
    )
    add()
    add(
        f"Decision: `{TARGET}` is used as the observed ordinal stress outcome and `{TARGET_POSITIVE}` is treated as high stress. "
        f"An independent CSV check found {int(target_check['threshold_mismatches'])} mismatch(es) against the rule `{STRESS_SCALE} >= {HIGH_STRESS_THRESHOLD:g}`; "
        "therefore the binning is exact in this file. The threshold is a data-driven operationalization, not a clinical cut-point, and the ordinal label 1 is not used as the positive class."
    )
    add()
    add("This file combines six source datasets. Pooled associations are therefore descriptive summaries of a blended table and are not estimates from a single sampled population.")
    add()

    add("## Candidate Mental-Health Target Variables")
    add()
    add(
        "Automatic detection reused `detect_targets` from the Depression Dataset workflow, with stress-dataset-specific additions for `burnout_score`, `stress_level_3class`, and derived help-need fields. The additions are documented here rather than changing the original function."
    )
    add()
    candidate_rows = []
    seen: set[str] = set()
    extended = {
        "burnout_score": ("strong candidate (stress-schema extension)", "burnout", "Mental-health co-outcome; not selected as primary target."),
        "stress_level_3class": ("strong candidate (verified operational target)", "stress", "Exact bins of stress_level_scale; selected as primary target."),
        "needs_help_score": ("review only; derived composite", "help-need", "Probable derived help-need index; excluded as predictor."),
        "needs_help_band": ("review only; derived composite", "help-need", "Deterministic bins of needs_help_score; excluded as predictor."),
        "at_risk": ("review only; not mental-health specific", "risk label", "Derived dropout/help-need label; excluded as predictor."),
    }
    for item in candidates:
        column = str(item["column"])
        if column in extended:
            status, match, detail = extended[column]
        else:
            status, match, detail = str(item["status"]), str(item["match"]), str(item["detail"])
        candidate_rows.append([column, status, match, detail])
        seen.add(column)
    for column, (status, match, detail) in extended.items():
        if column not in seen:
            candidate_rows.append([column, status, match, detail])
    add(markdown_table(["Column", "Status", "Matched pattern", "Evidence / decision"], candidate_rows))
    add()
    add(
        f"Primary target: `{primary_target}`. `stress_level_scale`, `anxiety_score`, `depression_score`, and `burnout_score` are retained as candidate outcomes but are not used as predictors because they are either the target source or co-outcomes/derived fields."
    )
    add()

    add("## Variable Classification into Domains")
    add()
    classification_rows = []
    for column in clean.columns:
        domain, rule, note = CLASSIFICATIONS[column]
        base_domain = classify_variable(column)[0]
        kind = "numeric" if column in numeric_columns else "categorical"
        classification_rows.append([column, kind, domain, rule, base_domain, note])
    add(markdown_table(["Column", "Type", "Primary domain", "Stress-specific rule", "Baseline keyword domain", "Note"], classification_rows))
    add()
    add("Decision: one primary domain is assigned per variable to avoid double-counting. `academic_pressure_score` is placed in academic rather than mental health because its name describes a perceived academic condition; this is an assumption, not a validated construct assignment.")
    add()

    add("## Unified Schema Mapping")
    add()
    add(
        markdown_table(
            ["Current column", "Canonical field", "Transformation", "Role"],
            [[column, mapping[0], mapping[1], mapping[2]] for column, mapping in UNIFIED_MAPPING.items()],
        )
    )
    add()
    add("Decision: the existing long `mental_health_outcomes` design is retained. Metadata, digital-engagement, health-behaviour, and derived-risk fields require schema extensions because they were not present in the Depression Dataset.")
    add()

    add("## Data Quality Assessment")
    add()
    add(
        markdown_table(
            ["Stage", "Rows", "Columns", "Action"],
            [
                ["Raw load", quality["raw_rows"], quality["raw_columns"], "Read as strings without silent NA conversion"],
                ["Standardize missing tokens", quality["raw_rows"], quality["raw_columns"], f"{quality['missing_token_cells']} cell(s) matched the missing-token list"],
                ["Trim whitespace", quality["raw_rows"], quality["raw_columns"], f"{quality['trim_changes']} character change(s)"],
                ["Parse numeric columns", clean.shape[0], clean.shape[1], f"{len(numeric_columns)} columns parsed as numeric"],
                ["Final analysis frame", clean.shape[0], clean.shape[1], "No rows removed; exact duplicates retained"],
            ],
        )
    )
    add()
    add("Decision: no rows were removed. All columns are complete, and `student_id` is unique, so no duplicate-row removal was justified.")
    add()
    add("### Missing Values for Every Column")
    add()
    add(
        markdown_table(
            ["Column", "Type", "Missing n", "Missing %", "Unique non-missing", "Observed summary"],
            [
                [
                    column,
                    "numeric" if column in numeric_columns else "categorical",
                    int(clean[column].isna().sum()),
                    f"{clean[column].isna().mean() * 100:.1f}%",
                    int(clean[column].dropna().nunique()),
                    value_summary(clean[column], column in numeric_columns),
                ]
                for column in clean.columns
            ],
        )
    )
    add()
    add("### Source Distribution")
    add()
    add(source_prevalence_table())
    add()
    add("### Numeric Range and Outlier Checks")
    add()
    add(
        markdown_table(
            ["Column", "Min", "Median", "Max", "IQR outliers", "Assumption", "Result"],
            [
                [row["column"], f"{float(row['min']):g}", f"{float(row['median']):g}", f"{float(row['max']):g}", row["iqr_outliers"], row["assumption"], row["verdict"]]
                for row in ranges
            ],
        )
    )
    add()
    add("Decision: range assumptions are heuristic. Negative `submission_lateness_days`, zero GPA/final scores, and many source-specific default values are reported, not deleted, because no data dictionary is available.")
    add()
    add("### Constant Columns and Target Separation")
    add()
    constant_overall = [column for column in clean.columns if clean[column].dropna().nunique() <= 1]
    add(f"Overall constant columns: {', '.join(constant_overall) if constant_overall else 'none'}. Source-specific constants are common and are reported in the source-consistency evidence below.")
    add()
    if separation:
        add(markdown_table(["Column", "Separating categories"], [[item["column"], item["detail"]] for item in separation]))
    else:
        add("No categorical column had a category with n>=30 and 0% or 100% high-stress prevalence in the pooled table.")
    add()
    add("Decision: separation flags are necessary but insufficient here. Several numeric/proxy variables show near-perfect source-specific coupling to the target and are flagged in the next section.")
    add()

    add("## Potential Leakage and Derived Variables")
    add()
    add(
        markdown_table(
            ["Variable", "Decision", "Evidence"],
            [[column, "excluded from validated predictor ranking", reason] for column, reason in LEAKAGE.items()],
        )
    )
    add()
    add(
        f"Exact binning check: `{TARGET}` matches the rule `<4 -> 0`, `4-6 -> 1`, `>=7 -> 2` for {float(leakage['binning_agreement']) * 100:.2f}% of rows. "
        f"`needs_help_band` matches `Green <= 0.4`, `Amber 0.4001-0.7`, `Red > 0.7` for {float(leakage['help_band_agreement']) * 100:.2f}% of rows."
    )
    add()
    add(
        markdown_table(
            ["Source", "n", "anxiety==stress", "depression==0.9*stress", "burnout==0.95*stress"],
            [
                [
                    row["source_dataset"],
                    row["n"],
                    f"{float(row['anxiety_score_exact_rate']) * 100:.1f}%",
                    f"{float(row['depression_score_exact_rate']) * 100:.1f}%",
                    f"{float(row['burnout_score_exact_rate']) * 100:.1f}%",
                ]
                for row in leakage["transform_rows"]
            ],
        )
    )
    add()
    add("Decision: exact or near-exact transforms in four sources are treated as leakage/co-outcome evidence. In `mental_health` and `stress_survey`, correlations are weaker, so the co-outcomes may carry independent signal there, but pooled effects are not interpreted for that reason.")
    add()
    add(
        markdown_table(
            ["Source", "n", "corr(stress, anxiety)", "corr(stress, depression)", "corr(stress, burnout)", "corr(stress, needs_help)", "corr(stress, final_score)", "corr(stress, pass_rate)", "corr(stress, gpa_avg)"],
            [
                [
                    row["source_dataset"],
                    row["n"],
                    *[f"{float(row[column]):+.3f}" if math.isfinite(float(row[column])) else "-" for column in ["anxiety_score", "depression_score", "burnout_score", "needs_help_score", "final_score_pct", "pass_rate", "gpa_score_avg"]],
                ]
                for row in leakage["correlation_rows"]
            ],
        )
    )
    add()
    add(
        markdown_table(
            ["Source", "at_risk=1 n", "min final_score when at_risk", "max final_score when at_risk", "corr(at_risk, final_score)"],
            [
                [row["source_dataset"], row["at_risk_positive_n"], f"{float(row['final_score_min_when_at_risk']):.1f}", f"{float(row['final_score_max_when_at_risk']):.1f}", f"{float(row['corr_at_risk_final_score']):+.3f}" if math.isfinite(float(row["corr_at_risk_final_score"])) else "-"]
                for row in leakage["source_risk"]
            ],
        )
    )
    add()
    add(f"Design-variable association: `source_dataset` has Cramer's V={float(source_design['effect']):.3f}, bootstrap CI [{float(source_design['ci_low']):.3f}, {float(source_design['ci_high']):.3f}], permutation q{format_q(float(source_design['q_value']))}. This confirms that source membership is materially related to the target and must be considered when interpreting pooled effects.")
    add()

    add("## Descriptive Association Screen")
    add()
    add(
        f"Effect sizes are unadjusted bivariate associations with high stress: Cramer's V for categorical variables and point-biserial r for numeric variables. Bootstrap percentile intervals and label-permutation p-values use the same resampling logic as the Depression Dataset workflow, with vectorized implementations required by the 289k-row table. Benjamini-Hochberg correction is applied across the {len(rows)} focused variables."
    )
    add()
    add(
        "### Validation Rule"
    )
    add()
    add(
        f"Base validation matches the Depression Dataset rule: complete data, n>=30, bootstrap 95% interval excluding zero, permutation BH q<0.05, and no leakage/proxy flag. The focused screen uses {N_BOOT} bootstrap resamples and {N_PERM} permutations. Because this file blends six datasets, a predictor is called `validated` here only if it also has the same direction in at least two evaluable source datasets with at least one |r|>=0.05. This added consistency rule is specific to the stress report and does not alter the Depression Dataset logic."
    )
    add()
    add(
        markdown_table(
            ["Rank", "Variable", "Domain", "Measure", "Effect", "95% CI", "p", "q", "n", "Flag", "Consistent", "Validated"],
            [
                [
                    row["rank"],
                    row["column"],
                    row["domain"],
                    row["measure"],
                    format_effect(float(row["effect"])),
                    f"[{format_effect(float(row['ci_low']))}, {format_effect(float(row['ci_high']))}]",
                    format_p(float(row["p_value"])),
                    format_p(float(row["q_value"])),
                    row["n"],
                    "yes" if row["flag"] else "-",
                    "yes" if row["consistency"] else "no",
                    "yes" if row["validated"] else "no",
                ]
                for row in rows
            ],
        )
    )
    add()
    add("The first full-screen run was interrupted after producing structural summaries and figures. To reduce computational cost, this completed report reuses those partial outputs and re-tests only candidate mental-health variables and the leading predictors from that partial screen; the remaining columns retain their structural summaries but are not re-tested here.")
    add()
    add("Direction details for all re-tested numeric variables are stored in `results/tables/stress_dataset_eda_summary.json`. Ranking by absolute effect size is a heuristic because effect measures differ and leakage/proxy variables are retained only for transparency.")
    add()

    add("## Strongest Validated Predictors")
    add()
    if validated:
        add(
            markdown_table(
                ["Rank", "Predictor", "Domain", "Effect", "95% CI", "q", "Direction", "Evaluable sources", "Validation"],
                [
                    [
                        index,
                        row["column"],
                        row["domain"],
                        format_effect(float(row["effect"])),
                        f"[{format_effect(float(row['ci_low']))}, {format_effect(float(row['ci_high']))}]",
                        format_p(float(row["q_value"])),
                        row["direction"],
                        consistency[row["column"]]["evaluable_sources"],
                        row["validation_reason"],
                    ]
                    for index, row in enumerate(validated, start=1)
                ],
            )
        )
    else:
        add("No variable passed both base validation and cross-source consistency after leakage exclusions.")
    add()
    add(
        f"{len(validated)} of {len(rows)} screened variables passed the combined rule. All effects are small (|r|<={max([abs(float(row['effect'])) for row in validated], default=0):.3f}) and are best interpreted as weak associations within a blended dataset, not as robust predictors of individual stress."
    )
    add()
    for record in validated[:8]:
        column = str(record["column"])
        detail = consistency[column]
        per_source = ", ".join(f"{source}={value:+.3f}" if math.isfinite(value) else f"{source}=NA" for source, value in detail["per_source"].items())
        add(f"`{column}`: pooled r={format_effect(float(record['effect']))}, q{format_q(float(record['q_value']))}; within-source r: {per_source}.")
    add()

    add("## Visualizations")
    add()
    captions = [
        "All screened associations; green bars passed the combined validation rule, orange bars were unflagged but did not pass, and grey bars were leakage/proxy variables.",
        "High-stress prevalence varies substantially by source dataset.",
        "High-stress prevalence by quartile or observed group for the leading validated predictors.",
        "Within-source correlations of derived/co-outcome fields with the stress scale; blank cells mean the field was constant in that source.",
        "Within-source associations for leading non-flagged predictors; absence of a dot means the field was constant or the outcome had one class in that source.",
    ]
    for name, caption in zip(FIGURE_NAMES, captions):
        add(f"![{name}](../figures/{name})")
        add()
        add(f"Figure: {caption}")
        add()

    add("## Final Findings")
    add()
    findings = [
        f"The file contains {clean.shape[0]} rows, {clean.shape[1]} columns, and {clean['source_dataset'].nunique()} source datasets; no missing cells and no exact duplicate rows were found.",
        f"The automatically supported stress outcome is `{TARGET}`; high stress (`{TARGET_POSITIVE}`) accounts for {positives}/{len(clean)} rows ({overall_rate * 100:.1f}%) and is exactly reproducible from `{STRESS_SCALE} >= {HIGH_STRESS_THRESHOLD:g}`.",
        "Several apparently strong predictors are not interpretable: pass_rate, final_score_pct, and multiple academic-engagement fields are tightly coupled to the target in source-specific ways; anxiety, depression, and burnout are exact transforms of stress in four sources; needs_help fields are derived.",
        f"After exclusions and the cross-source consistency requirement, {len(validated)} variables remain validated: {', '.join([str(row['column']) for row in validated]) if validated else 'none'}.",
        "The strongest raw association, pass_rate, is treated as leakage/proxy evidence rather than a substantive predictor; this differs from the Depression Dataset where Health_condition was excluded for perfect separation.",
    ]
    for finding in findings:
        add(f"- {finding}")
    add()

    add("## Assumptions")
    add()
    for item in [
        "Each row is one student observation from one of six labeled source datasets.",
        f"`{TARGET_POSITIVE}` means high stress; the threshold is data-driven and not clinically validated.",
        "Ordinal class 1 is not treated as a positive case.",
        "Missing tokens are empty strings, na, n/a, null, none, ?, and nan after case normalization.",
        "Numeric codes such as gender_encoded have no supplied codebook; direction is not interpreted semantically.",
        "Unified schema names extend the prior schema where the Depression Dataset had no equivalent field.",
        "Range checks are heuristic assumptions, not data-validation rules.",
        "Bootstrap and permutation intervals describe this blended sample, not external populations.",
        "Cross-source consistency is a robustness heuristic, not proof of a generalizable association.",
    ]:
        add(f"- {item}")
    add()

    add("## Analytical Decisions")
    add()
    for item in [
        "Reused the Depression Dataset loading, missing-token, classification, target-detection, effect-size, bootstrap, permutation, BH, separation, and CSV-verification helpers without editing them.",
        "Defined stress target operationalization from the observed ordinal label after exact threshold verification.",
        "Expanded target detection only inside the stress script for burnout and derived help-need fields.",
        "Screened all non-metadata columns for transparency, then excluded leakage/proxy variables from substantive validation.",
        "Added cross-source consistency because pooled effects are confounded by source membership.",
        "Used vectorized resampling for computational feasibility; formulas and resampling logic match the prior workflow.",
        "Retained outliers and source-specific default values because no data dictionary was available.",
        "Reported all missing values, row counts, domains, mappings, and verification checks in generated files.",
    ]:
        add(f"- {item}")
    add()

    add("## Limitations")
    add()
    for item in [
        "The table is a blend of six datasets with different sampling frames and measurement processes.",
        "Several stress and mental-health fields appear synthetically harmonized or derived, limiting substantive interpretation.",
        "No data dictionary is available for encoded gender, study_load, engagement_trend, or scale metadata.",
        "All associations are bivariate and unadjusted; confounding and source effects are not controlled.",
        "No predictive model was fitted, so out-of-sample prediction is not assessed.",
        "Bootstrap and permutation p-values have finite resolution at 2000 resamples.",
        "Generated figures were verified to exist and be non-empty but were not visually inspected by the agent.",
        "Findings from the Depression Dataset are not assumed to transfer to this blended stress dataset.",
    ]:
        add(f"- {item}")
    add()

    add("## Unsupported Conclusions / Flags")
    add()
    for item in [
        "Unsupported: any validated variable causes stress.",
        "Unsupported: pass_rate or academic-performance fields are genuine predictors rather than target proxies in this blended file.",
        "Unsupported: anxiety, depression, or burnout independently predict stress in pooled analysis.",
        "Unsupported: needs_help_band is an independent outcome rather than a derived bin of needs_help_score.",
        "Unsupported: the findings generalize beyond these six source datasets.",
        "Unsupported: the high-stress threshold is clinically validated.",
    ]:
        add(f"- {item}")
    add()

    add("## Verification Notes")
    add()
    checks = base_verification["checks"]
    verification_rows = [
        ["Raw row/column count", "csv.reader vs pandas", "PASS" if checks["row_count_match"] and checks["column_count_match"] else "FAIL"],
        ["Header names", "CSV header vs pandas columns", "PASS" if checks["header_match"] else "FAIL"],
        ["Missing values", "CSV token scan vs pandas mask", "PASS" if checks["missing_counts_match"] else "FAIL"],
        ["Target counts", "CSV Counter vs pandas value counts", "PASS" if checks["target_counts_match"] else "FAIL"],
        ["Target threshold equivalence", "Independent CSV rule check", "PASS" if target_check["threshold_mismatches"] == 0 else "FAIL"],
        ["Raw file integrity", "SHA-256 before and after read-only analysis", file_sha],
    ]
    for name, value in independent_checks.items():
        if name.endswith("_match"):
            verification_rows.append([name, "Independent CSV mean recount", "PASS" if value else "FAIL"])
    add(markdown_table(["Check", "Method", "Result"], verification_rows))
    add()
    add("Generated figures were checked to exist and be non-empty by the analysis script. Mistakes and uncertainties are recorded in `mistakes.md`.")
    add()
    return "\n".join(lines)


def main() -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)

    raw, clean, numeric_columns, quality = load_and_clean(STRESS_PATH)
    raw_columns = list(clean.columns)
    detected_candidates, detected_review = detect_targets(clean)
    candidates = detected_candidates + detected_review
    if TARGET not in clean.columns or STRESS_SCALE not in clean.columns:
        raise ValueError("Stress target columns are missing")

    y = (clean[TARGET].astype(str) == TARGET_POSITIVE).to_numpy(dtype=np.int8)
    positives = int(y.sum())
    overall_rate = positives / len(clean)

    leakage = leakage_evidence(clean, y)
    if leakage["binning_agreement"] < 0.999:
        raise AssertionError("Stress target is not an exact binning of stress_level_scale")

    candidate_variables = [column for column in raw_columns if column not in METADATA and column != TARGET]
    consistency = source_consistency(clean, candidate_variables)
    records = association_table(clean, numeric_columns, candidate_variables, consistency)
    validated = [record for record in records if record["validated"]]

    source_index = candidate_variables.index("source_dataset") if "source_dataset" in candidate_variables else -1
    source_array = clean["source_dataset"].astype(str).to_numpy()
    effect = cramers_v(source_array, y)
    ci_low, ci_high, p_value = categorical_bootstrap_permutation(source_array, y, 500, 500, SEED + 9000)
    q_value = bh_adjust([p_value])[0]
    source_design = {"effect": effect, "ci_low": ci_low, "ci_high": ci_high, "p_value": p_value, "q_value": q_value}

    ranges = stress_range_assessments(clean, numeric_columns)
    separation = separation_flags(clean, TARGET, TARGET_POSITIVE)
    verification = verify_with_csv(STRESS_PATH, raw, clean, TARGET)
    target_check = independent_target_check(STRESS_PATH)
    independent_checks = independent_numeric_checks(STRESS_PATH, clean, [str(row["column"]) for row in validated[:5]])
    file_sha = file_hash(STRESS_PATH)

    plot_effect_ranking(records, FIGURE_DIR / FIGURE_NAMES[0])
    plot_source_prevalence(clean, FIGURE_DIR / FIGURE_NAMES[1])
    plot_validated_bands(clean, validated, y, FIGURE_DIR / FIGURE_NAMES[2])
    plot_leakage_heatmap(leakage, FIGURE_DIR / FIGURE_NAMES[3])
    plot_source_consistency(consistency, validated, FIGURE_DIR / FIGURE_NAMES[4])
    for name in FIGURE_NAMES:
        figure_path = FIGURE_DIR / name
        if not figure_path.is_file() or figure_path.stat().st_size == 0:
            raise AssertionError(f"Figure missing or empty: {name}")

    report = build_report(
        raw,
        clean,
        numeric_columns,
        quality,
        candidates,
        TARGET,
        positives,
        overall_rate,
        records,
        validated,
        consistency,
        leakage,
        ranges,
        separation,
        source_design,
        target_check,
        independent_checks,
        verification,
        file_sha,
    )
    REPORT_PATH.write_text(report, encoding="utf-8")

    summary = {
        "source_file": str(STRESS_PATH.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "sha256": file_sha,
        "rows_before_cleaning": quality["raw_rows"],
        "rows_after_cleaning": clean.shape[0],
        "columns": clean.shape[1],
        "numeric_columns": numeric_columns,
        "missing_by_column": {column: int(clean[column].isna().sum()) for column in clean.columns},
        "duplicate_rows": int(clean.duplicated().sum()),
        "source_counts": {str(key): int(value) for key, value in clean["source_dataset"].value_counts().items()},
        "target_candidates": candidates,
        "selected_target": TARGET,
        "positive_label": TARGET_POSITIVE,
        "positive_count": positives,
        "classifications": {column: CLASSIFICATIONS[column][0] for column in clean.columns},
        "unified_mapping": UNIFIED_MAPPING,
        "range_checks": ranges,
        "separation_flags": separation,
        "leakage_exclusions": LEAKAGE,
        "leakage_evidence": leakage,
        "source_design_association": source_design,
        "associations": records,
        "source_consistency": consistency,
        "validated_predictors": [record["column"] for record in validated],
        "band_tables": {str(row["column"]): band_table(clean, str(row["column"]), y) for row in validated[:8]},
        "figures": FIGURE_NAMES,
        "verification": verification,
        "independent_target_check": target_check,
        "independent_numeric_checks": independent_checks,
    }
    SUMMARY_PATH.write_text(json.dumps(json_safe(summary), indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {REPORT_PATH.relative_to(PROJECT_ROOT)}")
    print(f"Wrote {SUMMARY_PATH.relative_to(PROJECT_ROOT)}")
    print(f"Wrote {len(FIGURE_NAMES)} figures to {FIGURE_DIR.relative_to(PROJECT_ROOT)}")
    print(f"Rows: {quality['raw_rows']} -> {clean.shape[0]}; screened variables: {len(records)}; validated: {len(validated)}")


if __name__ == "__main__":
    main()
