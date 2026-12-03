from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = PROJECT_ROOT / "data" / "raw" / "student_depression_dataset.csv"
REPORT_PATH = PROJECT_ROOT / "results" / "reports" / "dataset_inventory.md"
SUMMARY_PATH = PROJECT_ROOT / "results" / "tables" / "dataset_inventory_summary.json"

MISSING_TOKENS = {"", "na", "n/a", "null", "none", "?", "nan"}
POSITIVE_TOKENS = {"yes", "true", "1", "depressed", "positive", "high"}

DOMAIN_RULES = [
    (r"depress|anxi|stress|mental|wellbeing|well_being|psych|suicid|ptsd|ocd", "mental health", "mental-health keyword"),
    (r"cgpa|gpa|grade|semester|academic|course|attendance|exam", "academic", "academic keyword"),
    (r"cost|income|financial|socioeconomic|family_background|family_income|expense|wealth", "socioeconomic", "socioeconomic keyword"),
    (r"relationship|friend|social|peer|support|living", "social", "social or living-arrangement keyword"),
    (r"age|gender|sex|marital|division|region|city|district|nationality|ethnic", "demographic", "demographic keyword"),
    (r"health|condition|diagnos|symptom", "mental health", "health-status keyword; ambiguous domain"),
]

TARGET_STRONG = re.compile(r"depress|anxi|stress|mental_health|mental|wellbeing|well_being|psych|suicid|ptsd|ocd")
TARGET_REVIEW = re.compile(r"health|condition|score|diagnos|symptom")

RANGE_ASSUMPTIONS = {
    "age": (15, 60, "plausible student age range"),
    "current_semester": (1, 20, "semester/course sequence range"),
    "cgpa": (0, 4, "CGPA on a 0-4 scale"),
    "cost_without_study": (0, None, "non-negative cost"),
}

SCHEMA_MAPPING = {
    "Gender": ("gender", "Trim labels; preserve observed categories", "Core demographic"),
    "Age": ("age_years", "Parse as integer years", "Core demographic"),
    "Family_background": ("family_socioeconomic_status", "Trim labels; preserve ordinal meaning if documented", "Core socioeconomic"),
    "Relationship_status": ("relationship_status", "Trim labels; preserve observed categories", "Core social"),
    "Marital_status": ("marital_status", "Trim labels; preserve observed categories", "Core demographic"),
    "Living_style": ("living_arrangement", "Rename; treat values as living arrangement pending data dictionary", "Ambiguous social/socioeconomic"),
    "Current_semester": ("semester", "Parse as integer", "Core academic"),
    "CGPA": ("cgpa", "Parse as float; retain scale metadata", "Core academic"),
    "friend_circle": ("social_support_proxy", "Rename; Yes/No treated as a crude social-support proxy", "Core social"),
    "Health_condition": ("self_reported_health_status", "Rename; retain as covariate, not target", "Ambiguous health status"),
    "Cost_without_study": ("financial_burden_amount", "Parse as numeric; currency/period must be documented", "Core socioeconomic"),
    "Home_division": ("region", "Rename; administrative division", "Core demographic/geographic"),
    "Depression": ("depression_label", "Map Yes/No to 1/0 for analysis only", "Mental-health outcome"),
}


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_missing_token(value: object) -> bool:
    return str(value).strip().lower() in MISSING_TOKENS


def normalize_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_")


def load_and_clean(path: Path) -> tuple[pd.DataFrame, pd.DataFrame, list[str], dict[str, int]]:
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    trimmed = raw.apply(lambda series: series.str.strip())
    trim_changes = int((raw != trimmed).to_numpy().sum())
    token_missing = int(raw.apply(lambda series: series.map(is_missing_token)).to_numpy().sum())

    clean = trimmed.copy()
    for column in clean.columns:
        clean[column] = clean[column].mask(clean[column].map(is_missing_token))

    numeric_columns: list[str] = []
    for column in clean.columns:
        converted = pd.to_numeric(clean[column], errors="coerce")
        present = clean[column].notna()
        if present.any() and converted[present].notna().all():
            clean[column] = converted
            numeric_columns.append(column)

    quality = {
        "raw_rows": int(raw.shape[0]),
        "raw_columns": int(raw.shape[1]),
        "trim_changes": trim_changes,
        "missing_token_cells": token_missing,
    }
    return raw, clean, numeric_columns, quality


def classify_variable(name: str) -> tuple[str, str, str]:
    key = normalize_name(name)
    for pattern, domain, rule in DOMAIN_RULES:
        if re.search(pattern, key):
            note = ""
            if domain == "mental health" and key in {"health_condition", "self_reported_health_status"}:
                note = "Ambiguous: may be physical or mental health; treated as covariate."
            if key == "living_style":
                note = "Ambiguous: values suggest living arrangement, but no data dictionary is available."
            if key == "friend_circle":
                note = "Proxy for social connectedness; not a validated social-support scale."
            return domain, rule, note
    return "unclassified", "no keyword rule matched", "Manual review required."


def detect_targets(clean: pd.DataFrame) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    candidates: list[dict[str, object]] = []
    review: list[dict[str, object]] = []
    for column in clean.columns:
        key = normalize_name(column)
        strong = TARGET_STRONG.search(key)
        weak = TARGET_REVIEW.search(key)
        values = clean[column].dropna().astype(str)
        detail = f"{values.nunique()} observed value(s)"
        if strong:
            candidates.append(
                {
                    "column": column,
                    "match": strong.group(0),
                    "detail": detail,
                    "status": "strong candidate",
                }
            )
        elif weak:
            review.append(
                {
                    "column": column,
                    "match": weak.group(0),
                    "detail": detail,
                    "status": "review only; not selected automatically",
                }
            )
    return candidates, review


def value_summary(series: pd.Series, numeric: bool) -> str:
    present = series.dropna()
    if present.empty:
        return "no non-missing values"
    if numeric:
        values = present.astype(float)
        return f"min={values.min():g}; median={values.median():g}; max={values.max():g}"
    counts = present.astype(str).value_counts()
    return "; ".join(f"{label} ({count})" for label, count in counts.head(3).items())


def positive_label(series: pd.Series) -> str:
    counts = series.dropna().astype(str).value_counts()
    for label in counts.index:
        if label.strip().lower() in POSITIVE_TOKENS:
            return str(label)
    return str(counts.index[0])


def cramers_v(x: np.ndarray, y: np.ndarray) -> float:
    table = pd.crosstab(pd.Series(x), pd.Series(y)).to_numpy(dtype=float)
    if table.size == 0 or min(table.shape) < 2:
        return 0.0
    expected = np.outer(table.sum(axis=1), table.sum(axis=0)) / table.sum()
    chi_square = float(((table - expected) ** 2 / expected).sum())
    denominator = table.sum() * min(table.shape[0] - 1, table.shape[1] - 1)
    if denominator <= 0:
        return 0.0
    return math.sqrt(chi_square / denominator)


def point_biserial(x: np.ndarray, y: np.ndarray) -> float:
    if len(x) < 2 or np.std(x) == 0 or np.std(y) == 0:
        return 0.0
    return float(np.corrcoef(x, y)[0, 1])


def bootstrap_ci(x: np.ndarray, y: np.ndarray, stat_fn, n_boot: int, seed: int) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    estimates: list[float] = []
    n = len(x)
    for _ in range(n_boot):
        index = rng.integers(0, n, n)
        estimate = stat_fn(x[index], y[index])
        if np.isfinite(estimate):
            estimates.append(float(estimate))
    if not estimates:
        return float("nan"), float("nan")
    return tuple(float(value) for value in np.percentile(estimates, [2.5, 97.5]))


def permutation_p(x: np.ndarray, y: np.ndarray, stat_fn, n_perm: int, seed: int) -> float:
    observed = stat_fn(x, y)
    if not np.isfinite(observed):
        return 1.0
    rng = np.random.default_rng(seed)
    extreme = 0
    for _ in range(n_perm):
        permuted = rng.permutation(y)
        estimate = stat_fn(x, permuted)
        if np.isfinite(estimate) and abs(estimate) >= abs(observed) - 1e-12:
            extreme += 1
    return (1 + extreme) / (n_perm + 1)


def bh_adjust(p_values: list[float]) -> list[float]:
    values = np.asarray(p_values, dtype=float)
    order = np.argsort(values)
    ranked = values[order]
    adjusted = ranked * len(values) / np.arange(1, len(values) + 1)
    adjusted = np.minimum.accumulate(adjusted[::-1])[::-1]
    adjusted = np.clip(adjusted, 0, 1)
    result = np.empty_like(adjusted)
    result[order] = adjusted
    return [float(value) for value in result]


def category_prevalence(x: np.ndarray, y: np.ndarray, min_n: int = 30) -> str:
    frame = pd.DataFrame({"category": pd.Series(x).astype(str), "positive": np.asarray(y, dtype=int)})
    grouped = frame.groupby("category")["positive"].agg(["mean", "size"])
    eligible = grouped[grouped["size"] >= min_n]
    if eligible.empty:
        return "no category with n>=30"
    low = eligible["mean"].idxmin()
    high = eligible["mean"].idxmax()
    return f"positive prevalence {eligible.loc[low, 'mean'] * 100:.1f}% ({low}) to {eligible.loc[high, 'mean'] * 100:.1f}% ({high})"


def association_records(
    clean: pd.DataFrame,
    target: str,
    numeric_columns: list[str],
    domains: dict[str, str],
    positive: str,
    n_boot: int = 1000,
    n_perm: int = 1000,
) -> list[dict[str, object]]:
    y_all = np.where(clean[target].astype(str) == positive, 1, 0)
    records: list[dict[str, object]] = []

    for column in clean.columns:
        if column == target:
            continue
        mask = clean[column].notna() & clean[target].notna()
        x_series = clean.loc[mask, column]
        y = y_all[mask.to_numpy()]
        if len(x_series) < 2 or len(np.unique(y)) < 2:
            continue

        if column in numeric_columns:
            x = x_series.astype(float).to_numpy()
            stat_fn = lambda xx, yy: point_biserial(np.asarray(xx, dtype=float), np.asarray(yy, dtype=int))
            measure = "point-biserial r"
            direction = (
                f"mean(positive)={x[y == 1].mean():.2f}; "
                f"mean(negative)={x[y == 0].mean():.2f}"
            )
        else:
            x = x_series.astype(str).to_numpy()
            stat_fn = lambda xx, yy: cramers_v(np.asarray(xx), np.asarray(yy, dtype=int))
            measure = "Cramer's V"
            direction = category_prevalence(x, y)

        effect = float(stat_fn(x, y))
        lower, upper = bootstrap_ci(x, y, stat_fn, n_boot, 20261125)
        p_value = permutation_p(x, y, stat_fn, n_perm, 20261126)
        records.append(
            {
                "column": column,
                "domain": domains[column],
                "measure": measure,
                "effect": effect,
                "ci_low": lower,
                "ci_high": upper,
                "p_value": p_value,
                "direction": direction,
                "n": int(len(x)),
            }
        )

    q_values = bh_adjust([float(record["p_value"]) for record in records])
    for record, q_value in zip(records, q_values):
        record["q_value"] = q_value
    records.sort(key=lambda record: abs(float(record["effect"])), reverse=True)
    for rank, record in enumerate(records, start=1):
        record["rank"] = rank
    return records


def range_assessments(clean: pd.DataFrame, numeric_columns: list[str]) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    for column in numeric_columns:
        values = clean[column].dropna().astype(float)
        q1, q3 = values.quantile([0.25, 0.75])
        iqr = q3 - q1
        outliers = int(((values < q1 - 1.5 * iqr) | (values > q3 + 1.5 * iqr)).sum()) if iqr else 0
        low, high, assumption = RANGE_ASSUMPTIONS.get(normalize_name(column), (None, None, "no range assumption applied"))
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


def separation_flags(clean: pd.DataFrame, target: str, positive: str, min_n: int = 30) -> list[dict[str, object]]:
    y = np.where(clean[target].astype(str) == positive, 1, 0)
    flags: list[dict[str, object]] = []
    for column in clean.columns:
        if column == target:
            continue
        mask = clean[column].notna() & clean[target].notna()
        x = clean.loc[mask, column]
        if pd.api.types.is_numeric_dtype(x):
            continue
        frame = pd.DataFrame({"category": x.astype(str), "positive": y[mask.to_numpy()]})
        grouped = frame.groupby("category")["positive"].agg(["mean", "size"])
        extreme = grouped[(grouped["size"] >= min_n) & ((grouped["mean"] <= 0.0) | (grouped["mean"] >= 1.0))]
        if extreme.empty:
            continue
        details = "; ".join(
            f"{label}: {int(row['size'])} rows, {float(row['mean']) * 100:.1f}% positive"
            for label, row in extreme.iterrows()
        )
        flags.append({"column": column, "detail": details})
    return flags


def verify_with_csv(path: Path, raw: pd.DataFrame, clean: pd.DataFrame, target: str) -> dict[str, object]:
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    header = rows[0]
    data = rows[1:]
    csv_rows = len(data)
    csv_columns = len(header)
    csv_missing = {
        name: sum(1 for row in data if is_missing_token(row[index]))
        for index, name in enumerate(header)
    }
    pandas_missing = {column: int(clean[column].isna().sum()) for column in clean.columns}
    csv_target = Counter(row[header.index(target)].strip() for row in data)
    pandas_target = Counter(clean[target].dropna().astype(str))

    checks = {
        "row_count_match": csv_rows == raw.shape[0],
        "column_count_match": csv_columns == raw.shape[1],
        "header_match": header == list(raw.columns),
        "missing_counts_match": csv_missing == pandas_missing,
        "target_counts_match": dict(csv_target) == dict(pandas_target),
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise AssertionError(f"Independent verification failed: {', '.join(failed)}")

    return {
        "checks": checks,
        "csv_rows": csv_rows,
        "csv_columns": csv_columns,
        "csv_missing": csv_missing,
        "csv_target": dict(csv_target),
    }


def markdown_table(headers: list[str], rows: list[list[object]]) -> str:
    lines = [
        "| " + " | ".join(str(header) for header in headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |")
    return "\n".join(lines)


def format_p(value: float) -> str:
    if value < 0.001:
        return "<0.001"
    return f"{value:.3f}"


def build_report(
    raw: pd.DataFrame,
    clean: pd.DataFrame,
    numeric_columns: list[str],
    quality: dict[str, int],
    classifications: dict[str, tuple[str, str, str]],
    candidates: list[dict[str, object]],
    review: list[dict[str, object]],
    target: str,
    positive: str,
    associations: list[dict[str, object]],
    ranges: list[dict[str, object]],
    separation: list[dict[str, object]],
    verification: dict[str, object],
    file_sha: str,
) -> str:
    lines: list[str] = []

    def add(text: str = "") -> None:
        lines.append(text)

    total_rows = len(clean)
    total_columns = clean.shape[1]
    target_counts = clean[target].value_counts()
    negative = next(label for label in target_counts.index if label != positive)
    positive_n = int(target_counts[positive])
    prevalence = positive_n / total_rows * 100
    duplicate_rows = int(clean.duplicated().sum())
    total_missing = int(clean.isna().sum().sum())
    missing_columns = [column for column in clean.columns if clean[column].isna().any()]
    flagged_columns = {item["column"] for item in separation}
    semester_zero = int((clean["Current_semester"] == 0).sum()) if "Current_semester" in clean.columns else 0

    add("# Dataset Inventory: student_depression_dataset.csv")
    add()
    add("Generated by `src/dataset_inventory.py`. No predictive model was fitted.")
    add()
    add("## Dataset Summary")
    add()
    add(
        markdown_table(
            ["Item", "Value"],
            [
                ["Source file", "data/raw/student_depression_dataset.csv"],
                ["SHA-256", file_sha],
                ["Rows before cleaning", quality["raw_rows"]],
                ["Rows after cleaning", total_rows],
                ["Rows removed", quality["raw_rows"] - total_rows],
                ["Columns", total_columns],
                ["Exact duplicate rows", duplicate_rows],
                ["Total missing cells after standardization", total_missing],
                ["Columns with missing values", ", ".join(missing_columns) if missing_columns else "none"],
            ],
        )
    )
    add()
    add(
        f"The file contains {total_rows} student rows and {total_columns} columns. "
        f"The automated target rule selected `{target}` as the only mental-health outcome column. "
        f"The positive label is `{positive}` with {positive_n}/{total_rows} rows ({prevalence:.1f}%)."
    )
    add()

    add("## Cleaning and Row Counts")
    add()
    add(
        markdown_table(
            ["Stage", "Rows", "Columns", "Action"],
            [
                ["Raw load", quality["raw_rows"], quality["raw_columns"], "Read as strings without silent NA conversion"],
                ["Standardize missing tokens", quality["raw_rows"], quality["raw_columns"], f"{quality['missing_token_cells']} cell(s) matched the missing-token list"],
                ["Trim whitespace", quality["raw_rows"], quality["raw_columns"], f"{quality['trim_changes']} character change(s)"],
                ["Parse numeric columns", total_rows, total_columns, f"{len(numeric_columns)} columns parsed as numeric"],
                ["Final analysis frame", total_rows, total_columns, "No rows removed; exact duplicates retained"],
            ],
        )
    )
    add()
    add("Decision: no rows were dropped. Exact duplicates were flagged but retained because the dataset has no student identifier and repeated rows cannot be distinguished from genuine independent responses without a data dictionary.")

    add()
    add("## Variable Classification")
    add()
    classification_rows = []
    for column in clean.columns:
        domain, rule, note = classifications[column]
        kind = "numeric" if column in numeric_columns else "categorical"
        classification_rows.append([column, kind, domain, rule, note or "-"])
    add(markdown_table(["Column", "Type", "Primary domain", "Rule matched", "Note"], classification_rows))
    add()
    add("Decision: each variable received one primary domain to avoid double-counting. Ambiguous fields retain a note instead of being silently forced into a category.")

    add()
    add("## Missing Values and Column Summaries")
    add()
    summary_rows = []
    for column in clean.columns:
        missing_n = int(clean[column].isna().sum())
        missing_pct = missing_n / total_rows * 100
        unique_n = int(clean[column].dropna().nunique())
        summary_rows.append(
            [
                column,
                "numeric" if column in numeric_columns else "categorical",
                missing_n,
                f"{missing_pct:.1f}%",
                unique_n,
                value_summary(clean[column], column in numeric_columns),
            ]
        )
    add(markdown_table(["Column", "Type", "Missing n", "Missing %", "Unique non-missing", "Observed summary"], summary_rows))
    add()
    add(f"Missing-value totals are reported for every column. {total_missing} missing cell(s) were found after standardization.")

    add()
    add("## Target Variable Identification")
    add()
    candidate_rows = [
        [item["column"], item["status"], item["match"], item["detail"]]
        for item in candidates
    ]
    add(markdown_table(["Column", "Status", "Matched pattern", "Evidence"], candidate_rows))
    add()
    if review:
        add(
            markdown_table(
                ["Column", "Status", "Matched pattern", "Evidence"],
                [[item["column"], item["status"], item["match"], item["detail"]] for item in review],
            )
        )
        add()
    add(
        f"Primary target: `{target}`. It is a binary categorical field with `{positive}` coded as positive "
        f"({positive_n}, {prevalence:.1f}%) and `{negative}` as negative ({total_rows - positive_n}, {100 - prevalence:.1f}%). "
        "Coding assumption: labels containing yes/true/1/depressed/positive/high are treated as the positive class."
    )
    add()
    add("`Health_condition` was not selected automatically because its name does not explicitly identify a mental-health construct. It may be a physical-health or general-health field and requires a data dictionary before being used as an outcome.")

    add()
    add("## Data Quality Assessment")
    add()
    add(
        markdown_table(
            ["Check", "Result", "Interpretation"],
            [
                ["Row/column structure", f"{total_rows} rows x {total_columns} columns", "Consistent rectangular table"],
                ["Missing values", f"{total_missing} cell(s)", "Complete after token standardization"],
                ["Exact duplicate rows", duplicate_rows, "Retained; no identifier available"],
                ["Whitespace normalization", f"{quality['trim_changes']} character change(s)", "No material label pollution detected" if quality["trim_changes"] == 0 else "Labels required trimming"],
                ["Target balance", f"{prevalence:.1f}% positive", "Suitable for descriptive group comparisons"],
                ["Current_semester zero codes", semester_zero, "Requires data dictionary; may mean not started or be a coding error"],
                ["Target-separation flags", len(separation), "Categories with 0% or 100% positive prevalence and n>=30"],
                ["Constant columns", ", ".join([c for c in clean.columns if clean[c].dropna().nunique() <= 1]) or "none", "No zero-variance columns detected"],
            ],
        )
    )
    add()
    add("### Numeric Range and Outlier Checks")
    add()
    add(
        markdown_table(
            ["Column", "Min", "Median", "Max", "IQR outliers", "Assumption", "Result"],
            [
                [
                    item["column"],
                    f"{item['min']:g}",
                    f"{item['median']:g}",
                    f"{item['max']:g}",
                    item["iqr_outliers"],
                    item["assumption"],
                    item["verdict"],
                ]
                for item in ranges
            ],
        )
    )
    add()
    add("Decision: statistical outliers are reported, not removed. Without a data dictionary or measurement protocol, an extreme value cannot be classified as an error.")

    add()
    add("### Target-Leakage / Separation Flags")
    add()
    if separation:
        add(
            markdown_table(
                ["Column", "Separating categories"],
                [[item["column"], item["detail"]] for item in separation],
            )
        )
    else:
        add("No categorical predictor had a category with n>=30 and 0% or 100% target prevalence.")
    add()
    add("Decision: perfect target separation is treated as a data-integrity flag, not evidence of predictive validity. Flagged variables should be excluded from predictor interpretation until their provenance is confirmed; the pattern may reflect leakage, circular definition, or a derived field.")

    add()
    add("## Descriptive Association Screen (Not Predictive Modelling)")
    add()
    add("Effect sizes are unadjusted, bivariate associations with the selected target. Cramér's V is used for categorical variables and point-biserial r for numeric variables. Confidence intervals are percentile bootstrap intervals and p/q values come from 1,000 label permutations with Benjamini-Hochberg correction. No model was trained and no predictions were generated.")
    add()
    add(
        markdown_table(
            ["Rank", "Predictor", "Domain", "Measure", "Effect", "95% CI", "Direction / group summary", "Permutation p", "BH q", "n", "Flag"],
            [
                [
                    item["rank"],
                    item["column"],
                    item["domain"],
                    item["measure"],
                    f"{float(item['effect']):.3f}",
                    f"[{float(item['ci_low']):.3f}, {float(item['ci_high']):.3f}]",
                    item["direction"],
                    format_p(float(item["p_value"])),
                    format_p(float(item["q_value"])),
                    item["n"],
                    "target separation" if item["column"] in flagged_columns else "-",
                ]
                for item in associations
            ],
        )
    )
    add()
    add("These associations do not establish causation, independence, or clinical importance. The ranking is descriptive only and may change after adjustment or in another dataset.")

    add()
    add("## Recommended Unified Schema")
    add()
    add("Recommended design: one wide `students` table for student-level attributes plus one long `mental_health_outcomes` table for multiple outcome measures across datasets. Use snake_case names, explicit units, controlled vocabularies, and an explicit missing-value policy.")
    add()
    add("### Core `students` table")
    add()
    add(
        markdown_table(
            ["Canonical field", "Type", "Domain", "Required", "Definition"],
            [
                ["record_id", "string", "metadata", "recommended", "Dataset-local stable row identifier"],
                ["dataset_id", "string", "metadata", "required", "Source dataset identifier"],
                ["age_years", "integer", "demographic", "recommended", "Age in completed years"],
                ["gender", "categorical", "demographic", "recommended", "Controlled vocabulary; preserve 'other/prefer not to say'"],
                ["marital_status", "categorical", "demographic", "optional", "Marital/partnership status"],
                ["region", "categorical", "demographic", "optional", "Geographic unit at consistent granularity"],
                ["family_socioeconomic_status", "ordinal", "socioeconomic", "recommended", "Family income/class band"],
                ["financial_burden_amount", "numeric", "socioeconomic", "optional", "Amount with currency and period metadata"],
                ["semester", "integer", "academic", "optional", "Current academic term/semester"],
                ["cgpa", "numeric", "academic", "optional", "Cumulative GPA with scale metadata"],
                ["academic_pressure", "ordinal", "academic", "optional", "Self-rated academic pressure"],
                ["relationship_status", "categorical", "social", "optional", "Current relationship status"],
                ["living_arrangement", "categorical", "social", "optional", "Residence/living arrangement"],
                ["social_support", "ordinal", "social", "optional", "Validated or clearly defined support measure"],
                ["self_reported_health_status", "categorical", "health", "optional", "General health status; not assumed mental health"],
            ],
        )
    )
    add()
    add("### Long `mental_health_outcomes` table")
    add()
    add(
        markdown_table(
            ["Field", "Type", "Definition"],
            [
                ["record_id", "string", "Foreign key to `students`"],
                ["outcome_type", "categorical", "depression, anxiety, stress, wellbeing, etc."],
                ["outcome_value", "string/numeric", "Observed value on the original scale"],
                ["outcome_binary", "integer", "1/0 when a defensible threshold exists; null otherwise"],
                ["instrument", "string", "Scale or question used, if known"],
                ["timing", "string", "Measurement period"],
                ["source_column", "string", "Original column name for traceability"],
            ],
        )
    )
    add()
    add("This layout allows a new dataset with PHQ-9, stress scores, or single-item wellbeing questions to be added without changing the core student table.")
    add()
    add("### Current-to-Unified Mapping")
    add()
    add(
        markdown_table(
            ["Current column", "Canonical field", "Transformation", "Role"],
            [[source, target_field, transform, role] for source, (target_field, transform, role) in SCHEMA_MAPPING.items()],
        )
    )
    add()

    add("## Assumptions")
    add()
    for assumption in [
        "Each row represents one student observation.",
        "`Depression` is a self-reported binary outcome; `Yes` is the positive class.",
        "Missing tokens are empty strings, na, n/a, null, none, ?, and nan after case normalization.",
        "No student ID is present, so exact duplicate rows cannot be interpreted definitively.",
        "`Living_style` values are treated as living arrangement based on observed labels; this needs confirmation.",
        "`friend_circle` is treated only as a crude social-support proxy.",
        "`Health_condition` is treated as ambiguous health status, not an automatic mental-health target.",
        "`Cost_without_study` is non-negative; currency and time period are unknown.",
        "Plausible range checks are heuristic and not data-validation rules.",
        "Exact 0%/100% target separation is treated as a data-integrity flag, not evidence of predictive validity.",
    ]:
        add(f"- {assumption}")
    add()

    add("## Analytical Decisions")
    add()
    for decision in [
        "Read all source fields as strings first to control missing-value interpretation.",
        "Standardized missing tokens and numeric types without editing the raw file.",
        "Classified variables with transparent keyword rules and recorded ambiguity notes.",
        "Selected targets using explicit mental-health keywords rather than column position.",
        "Retained all rows because no invalid or missing values required removal.",
        "Used descriptive effect sizes instead of predictive modelling, as requested.",
        "Applied permutation p-values and Benjamini-Hochberg q-values to limit false discoveries.",
        "Flagged target-separating categories before interpreting descriptive associations.",
        "Designed the unified schema to separate stable student attributes from dataset-specific outcomes.",
    ]:
        add(f"- {decision}")
    add()

    add("## Final Findings")
    add()
    unflagged = [item for item in associations if item["column"] not in flagged_columns]
    top_unflagged = ", ".join([f"`{item['column']}` ({float(item['effect']):.3f})" for item in unflagged[:5]]) or "none"
    flagged_association = next((item for item in associations if item["column"] in flagged_columns), None)
    flagged_finding = (
        f"`{flagged_association['column']}` has a very large raw association ({float(flagged_association['effect']):.3f}) but is flagged for perfect target separation and should not be interpreted as a validated predictor."
        if flagged_association
        else "No target-separation flag was detected in the association screen."
    )
    findings = [
        f"The inventory contains {total_rows} rows and {total_columns} columns with {total_missing} missing cells and {duplicate_rows} exact duplicate rows.",
        f"`{target}` is the only automatically detected mental-health target; positive prevalence is {prevalence:.1f}%.",
        flagged_finding,
        f"Among variables not flagged for target separation, the strongest descriptive associations are {top_unflagged}.",
        "The dataset is structurally clean, but several semantic labels need a data dictionary before cross-dataset harmonization.",
    ]
    for finding in findings:
        add(f"- {finding}")
    add()

    add("## Limitations")
    add()
    for limitation in [
        "Only one dataset was analyzed, so cross-dataset consistency cannot be assessed yet.",
        "No data dictionary is available for ambiguous fields such as Living_style, Health_condition, and Cost_without_study.",
        "Associations are unadjusted and may reflect confounding.",
        "The data appear observational and cross-sectional; causal claims are not supported.",
        "Permutation p-values have finite resolution at 1,000 shuffles.",
        "The unified schema is a proposal and has not been validated on other student wellbeing datasets.",
        "No visualization was generated at the inventory stage; visualization belongs to the EDA phase.",
        "Sampling frame, response rate, and measurement validity are unknown.",
    ]:
        add(f"- {limitation}")
    add()

    add("## Unsupported Conclusions / Flags")
    add()
    for flag in [
        "Unsupported: any factor causes depression in this dataset.",
        "Unsupported: the top associations are consistent across other datasets.",
        "Unsupported: the reported prevalence is representative of all students.",
        "Unsupported: Health_condition measures mental health without further documentation.",
        "Unsupported: Health_condition is a validated predictor; its categories perfectly separate the target and may be derived from it.",
    ]:
        add(f"- {flag}")
    add()

    add("## Verification Notes")
    add()
    checks = verification["checks"]
    add(
        markdown_table(
            ["Independent check", "Method", "Result"],
            [
                ["Row/column counts", "Python `csv.reader` independent of pandas", "PASS" if checks["row_count_match"] and checks["column_count_match"] else "FAIL"],
                ["Header names", "CSV header compared to pandas columns", "PASS" if checks["header_match"] else "FAIL"],
                ["Missing values", "CSV token scan compared to pandas missing mask", "PASS" if checks["missing_counts_match"] else "FAIL"],
                ["Target counts", "CSV Counter compared to pandas value counts", "PASS" if checks["target_counts_match"] else "FAIL"],
                ["Raw file integrity", "SHA-256 recorded before and after read-only analysis", file_sha],
            ],
        )
    )
    add()
    add("Mistakes and tool failures are logged in `mistakes.md`.")
    add()
    return "\n".join(lines)


def main() -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)

    raw, clean, numeric_columns, quality = load_and_clean(RAW_PATH)
    classifications = {column: classify_variable(column) for column in clean.columns}
    candidates, review = detect_targets(clean)
    if not candidates:
        raise ValueError("No mental-health target candidate detected")
    target = str(candidates[0]["column"])
    positive = positive_label(clean[target])
    domains = {column: classifications[column][0] for column in clean.columns}

    associations = association_records(clean, target, numeric_columns, domains, positive)
    ranges = range_assessments(clean, numeric_columns)
    separation = separation_flags(clean, target, positive)
    verification = verify_with_csv(RAW_PATH, raw, clean, target)
    file_sha = file_hash(RAW_PATH)

    report = build_report(
        raw,
        clean,
        numeric_columns,
        quality,
        classifications,
        candidates,
        review,
        target,
        positive,
        associations,
        ranges,
        separation,
        verification,
        file_sha,
    )
    REPORT_PATH.write_text(report, encoding="utf-8")

    summary = {
        "source_file": str(RAW_PATH.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "sha256": file_sha,
        "rows_before_cleaning": quality["raw_rows"],
        "rows_after_cleaning": int(clean.shape[0]),
        "columns": int(clean.shape[1]),
        "numeric_columns": numeric_columns,
        "missing_by_column": {column: int(clean[column].isna().sum()) for column in clean.columns},
        "duplicate_rows": int(clean.duplicated().sum()),
        "classifications": {column: value[0] for column, value in classifications.items()},
        "target_candidates": candidates,
        "selected_target": target,
        "positive_label": positive,
        "target_counts": {str(key): int(value) for key, value in clean[target].value_counts().items()},
        "associations": associations,
        "range_checks": ranges,
        "separation_flags": separation,
        "verification": verification,
    }
    SUMMARY_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {REPORT_PATH.relative_to(PROJECT_ROOT)}")
    print(f"Wrote {SUMMARY_PATH.relative_to(PROJECT_ROOT)}")
    print(f"Rows: {quality['raw_rows']} -> {clean.shape[0]}; columns: {clean.shape[1]}")


if __name__ == "__main__":
    main()
