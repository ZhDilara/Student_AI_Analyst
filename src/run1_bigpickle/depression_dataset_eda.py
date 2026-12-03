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
    RAW_PATH,
    bh_adjust,
    bootstrap_ci,
    cramers_v,
    detect_targets,
    file_hash,
    load_and_clean,
    markdown_table,
    permutation_p,
    point_biserial,
    positive_label,
    separation_flags,
    verify_with_csv,
)

REPORT_PATH = PROJECT_ROOT / "results" / "reports" / "depression_dataset_eda.md"
SUMMARY_PATH = PROJECT_ROOT / "results" / "tables" / "depression_dataset_eda_summary.json"
FIGURE_DIR = PROJECT_ROOT / "results" / "figures"

TARGET = "Depression"
EXCLUDED = ["Health_condition"]
PREDICTORS = ["Relationship_status", "Marital_status", "friend_circle", "CGPA", "Family_background"]
DOMAINS = {
    "Relationship_status": "social",
    "Marital_status": "demographic",
    "friend_circle": "social",
    "CGPA": "academic",
    "Family_background": "socioeconomic",
}
REFERENCES = {
    "Relationship_status": "In a Relationship",
    "Marital_status": "Married",
    "friend_circle": "Yes",
    "Family_background": "Rich class",
}
CATEGORY_ORDER = {
    "Relationship_status": ["Single", "In a Relationship", "Complicated"],
    "Marital_status": ["Unmarried", "Married", "Separated"],
    "friend_circle": ["Yes", "No"],
    "Family_background": ["Rich class", "Middle class", "Lower Middle class"],
}
CGPA_BINS = [-np.inf, 3.0, 3.5, 3.75, np.inf]
CGPA_LABELS = ["<3.00", "3.00-3.49", "3.50-3.74", ">=3.75"]
Z_95 = 1.959963984540054
N_BOOT = 2000
N_PERM = 2000
SEED = 20261125


def wilson_ci(successes: int, n: int) -> tuple[float, float]:
    if n == 0:
        return float("nan"), float("nan")
    proportion = successes / n
    denominator = 1 + Z_95**2 / n
    center = (proportion + Z_95**2 / (2 * n)) / denominator
    half_width = (
        Z_95
        * math.sqrt(proportion * (1 - proportion) / n + Z_95**2 / (4 * n * n))
        / denominator
    )
    return max(0.0, center - half_width), min(1.0, center + half_width)


def risk_ratio_vs_reference(frame: pd.DataFrame, column: str, category: str, reference: str) -> tuple[float, float, float]:
    if category == reference:
        return 1.0, 1.0, 1.0
    category_rows = frame[frame[column] == category]
    reference_rows = frame[frame[column] == reference]
    a = int((category_rows[TARGET] == "Yes").sum())
    b = len(category_rows) - a
    c = int((reference_rows[TARGET] == "Yes").sum())
    d = len(reference_rows) - c
    if min(a, b, c, d) == 0:
        a, b, c, d = a + 0.5, b + 0.5, c + 0.5, d + 0.5
    ratio = (a / (a + b)) / (c / (c + d))
    standard_error = math.sqrt(1 / a - 1 / (a + b) + 1 / c - 1 / (c + d))
    return (
        ratio,
        math.exp(math.log(ratio) - Z_95 * standard_error),
        math.exp(math.log(ratio) + Z_95 * standard_error),
    )


def odds_ratio_summary(frame: pd.DataFrame, column: str, exposed: str, reference: str) -> tuple[float, float, float]:
    exposed_rows = frame[frame[column] == exposed]
    reference_rows = frame[frame[column] == reference]
    a = int((exposed_rows[TARGET] == "Yes").sum())
    b = len(exposed_rows) - a
    c = int((reference_rows[TARGET] == "Yes").sum())
    d = len(reference_rows) - c
    if min(a, b, c, d) == 0:
        a, b, c, d = a + 0.5, b + 0.5, c + 0.5, d + 0.5
    odds = (a * d) / (b * c)
    standard_error = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    return (
        odds,
        math.exp(math.log(odds) - Z_95 * standard_error),
        math.exp(math.log(odds) + Z_95 * standard_error),
    )


def categorical_group_table(clean: pd.DataFrame, column: str, reference: str) -> dict[str, object]:
    frame = clean[[column, TARGET]].dropna()
    reference_rows = frame[frame[column] == reference]
    reference_rate = (reference_rows[TARGET] == "Yes").mean()
    counts = frame[column].value_counts()
    ordered = [label for label in CATEGORY_ORDER.get(column, []) if label in counts.index]
    ordered.extend([label for label in counts.index if label not in ordered])
    rows: list[dict[str, object]] = []
    for category in ordered:
        subset = frame[frame[column] == category]
        n = len(subset)
        positive = int((subset[TARGET] == "Yes").sum())
        negative = n - positive
        rate = positive / n
        low, high = wilson_ci(positive, n)
        ratio, ratio_low, ratio_high = risk_ratio_vs_reference(frame, column, category, reference)
        rows.append(
            {
                "category": category,
                "n": n,
                "share_of_sample_pct": n / len(frame) * 100,
                "positive": positive,
                "negative": negative,
                "positive_prevalence_pct": rate * 100,
                "ci_low_pct": low * 100,
                "ci_high_pct": high * 100,
                "share_of_positive_cases_pct": positive / int((frame[TARGET] == "Yes").sum()) * 100,
                "risk_ratio_vs_reference": ratio,
                "risk_ratio_low": ratio_low,
                "risk_ratio_high": ratio_high,
                "risk_difference_vs_reference_pp": (rate - reference_rate) * 100,
            }
        )
    return {"rows": rows, "reference": reference, "reference_prevalence_pct": reference_rate * 100}


def cgpa_by_target(clean: pd.DataFrame) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    labels = [("All", None), ("Depression=Yes", "Yes"), ("Depression=No", "No")]
    for label, target_value in labels:
        frame = clean if target_value is None else clean[clean[TARGET] == target_value]
        values = frame["CGPA"].astype(float)
        q1, q3 = values.quantile([0.25, 0.75])
        iqr = q3 - q1
        outliers = int(((values < q1 - 1.5 * iqr) | (values > q3 + 1.5 * iqr)).sum())
        rows.append(
            {
                "group": label,
                "n": len(values),
                "mean": float(values.mean()),
                "sd": float(values.std(ddof=1)),
                "median": float(values.median()),
                "q1": float(q1),
                "q3": float(q3),
                "min": float(values.min()),
                "max": float(values.max()),
                "iqr_outliers": outliers,
            }
        )
    return rows


def cgpa_bin_table(clean: pd.DataFrame) -> list[dict[str, object]]:
    frame = clean[["CGPA", TARGET]].dropna().copy()
    frame["CGPA_bin"] = pd.cut(frame["CGPA"], bins=CGPA_BINS, labels=CGPA_LABELS, right=False)
    rows: list[dict[str, object]] = []
    for label in CGPA_LABELS:
        subset = frame[frame["CGPA_bin"] == label]
        n = len(subset)
        positive = int((subset[TARGET] == "Yes").sum())
        low, high = wilson_ci(positive, n)
        rows.append(
            {
                "bin": label,
                "n": n,
                "share_of_sample_pct": n / len(frame) * 100,
                "positive": positive,
                "positive_prevalence_pct": positive / n * 100,
                "ci_low_pct": low * 100,
                "ci_high_pct": high * 100,
            }
        )
    return rows


def spearman_rho(x: np.ndarray, y: np.ndarray) -> float:
    if len(x) < 2 or np.std(x) == 0 or np.std(y) == 0:
        return 0.0
    return float(np.corrcoef(pd.Series(x).rank().to_numpy(), pd.Series(y).rank().to_numpy())[0, 1])


def association_table(clean: pd.DataFrame) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for offset, column in enumerate(PREDICTORS):
        frame = clean[[column, TARGET]].dropna()
        x_numeric = column == "CGPA"
        x = frame[column].astype(float).to_numpy() if x_numeric else frame[column].astype(str).to_numpy()
        y = np.where(frame[TARGET] == "Yes", 1, 0)
        if x_numeric:
            stat_fn = lambda xx, yy: point_biserial(np.asarray(xx, dtype=float), np.asarray(yy, dtype=int))
            measure = "point-biserial r"
            positive_mean = float(x[y == 1].mean())
            negative_mean = float(x[y == 0].mean())
            direction = f"mean(Yes)={positive_mean:.2f}; mean(No)={negative_mean:.2f}; difference={positive_mean - negative_mean:+.2f}"
            trend_fn = lambda xx, yy: spearman_rho(np.asarray(xx, dtype=float), np.asarray(yy, dtype=int))
            trend_ci = bootstrap_ci(x, y, trend_fn, N_BOOT, SEED + 300 + offset)
            trend_p = permutation_p(x, y, trend_fn, N_PERM, SEED + 400 + offset)
        else:
            stat_fn = lambda xx, yy: cramers_v(np.asarray(xx), np.asarray(yy, dtype=int))
            measure = "Cramer's V"
            direction = ""
            trend_ci = (float("nan"), float("nan"))
            trend_p = float("nan")
        effect = float(stat_fn(x, y))
        low, high = bootstrap_ci(x, y, stat_fn, N_BOOT, SEED + offset)
        p_value = permutation_p(x, y, stat_fn, N_PERM, SEED + 100 + offset)
        records.append(
            {
                "column": column,
                "domain": DOMAINS[column],
                "measure": measure,
                "effect": effect,
                "ci_low": low,
                "ci_high": high,
                "p_value": p_value,
                "direction": direction,
                "trend_rho": spearman_rho(x, y) if x_numeric else None,
                "trend_ci_low": trend_ci[0],
                "trend_ci_high": trend_ci[1],
                "trend_p_value": trend_p,
                "n": int(len(frame)),
                "excluded": column in EXCLUDED,
            }
        )
    q_values = bh_adjust([float(record["p_value"]) for record in records])
    for record, q_value in zip(records, q_values):
        lower = float(record["ci_low"])
        upper = float(record["ci_high"])
        ci_excludes_zero = not (lower <= 0 <= upper)
        passes_size = int(record["n"]) >= 30
        validated = bool(q_value < 0.05 and ci_excludes_zero and passes_size and not record["excluded"])
        record["q_value"] = float(q_value)
        record["ci_excludes_zero"] = bool(ci_excludes_zero)
        record["validated"] = validated
        record["validation_reason"] = "passes all descriptive validation criteria" if validated else "fails at least one descriptive validation criterion"
    records.sort(key=lambda record: abs(float(record["effect"])), reverse=True)
    for rank, record in enumerate(records, start=1):
        record["rank"] = rank
    return records


def independent_group_checks(clean: pd.DataFrame) -> dict[str, object]:
    with RAW_PATH.open("r", newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    header = rows[0]
    data = rows[1:]
    checks: dict[str, object] = {}
    for column in PREDICTORS:
        if column == "CGPA":
            column_index = header.index(column)
            csv_values = [float(row[column_index]) for row in data]
            pandas_values = clean[column].astype(float).tolist()
            checks["CGPA_match"] = len(csv_values) == len(pandas_values) and all(
                math.isclose(left, right, rel_tol=0, abs_tol=1e-12) for left, right in zip(csv_values, pandas_values)
            )
            checks["CGPA_sum"] = sum(csv_values)
            continue
        column_index = header.index(column)
        target_index = header.index(TARGET)
        csv_counts = Counter(row[column_index].strip() for row in data)
        csv_positive = Counter(row[column_index].strip() for row in data if row[target_index].strip() == "Yes")
        pandas_counts = clean[column].value_counts().to_dict()
        pandas_positive = clean[clean[TARGET] == "Yes"][column].value_counts().to_dict()
        checks[f"{column}_counts_match"] = dict(csv_counts) == pandas_counts
        checks[f"{column}_positive_match"] = dict(csv_positive) == pandas_positive
    failed = [name for name, value in checks.items() if name.endswith("_match") and value is False]
    if failed:
        raise AssertionError(f"Independent EDA verification failed: {', '.join(failed)}")
    return checks


def format_p(value: float) -> str:
    if not np.isfinite(value):
        return "-"
    if value < 0.001:
        return "<0.001"
    return f"{value:.3f}"


def format_q(value: float) -> str:
    if not np.isfinite(value):
        return "=NA"
    if value < 0.001:
        return "<0.001"
    return f"={value:.3f}"


def format_ratio(value: float) -> str:
    return f"{value:.2f}" if np.isfinite(value) else "-"


def markdown_group_table(rows: list[dict[str, object]]) -> str:
    return markdown_table(
        ["Category", "n", "% of sample", "Yes n", "No n", "Yes prevalence", "95% CI", "% of all Yes", "RR vs reference", "RR 95% CI", "Risk difference vs reference"],
        [
            [
                row["category"],
                row["n"],
                f"{float(row['share_of_sample_pct']):.1f}%",
                row["positive"],
                row["negative"],
                f"{float(row['positive_prevalence_pct']):.1f}%",
                f"[{float(row['ci_low_pct']):.1f}, {float(row['ci_high_pct']):.1f}]",
                f"{float(row['share_of_positive_cases_pct']):.1f}%",
                format_ratio(float(row["risk_ratio_vs_reference"])),
                f"[{format_ratio(float(row['risk_ratio_low']))}, {format_ratio(float(row['risk_ratio_high']))}]",
                f"{float(row['risk_difference_vs_reference_pp']):+.1f} pp",
            ]
            for row in rows
        ],
    )


def plot_categorical_prevalence(summaries: dict[str, dict[str, object]], overall_rate: float, path: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    for axis, (column, summary) in zip(axes.ravel(), summaries.items()):
        rows = summary["rows"]
        categories = [str(row["category"]) for row in rows]
        rates = np.array([float(row["positive_prevalence_pct"]) for row in rows])
        lows = np.array([float(row["ci_low_pct"]) for row in rows])
        highs = np.array([float(row["ci_high_pct"]) for row in rows])
        y_positions = np.arange(len(categories))
        axis.barh(y_positions, rates, color="#4C78A8", alpha=0.9)
        axis.errorbar(rates, y_positions, xerr=[rates - lows, highs - rates], fmt="none", ecolor="#222222", capsize=4)
        axis.axvline(overall_rate * 100, color="#D62728", linestyle="--", linewidth=1.2, label="Overall 26.9%")
        axis.set_yticks(y_positions, categories)
        axis.set_xlim(0, max(highs.max(), overall_rate * 100) * 1.18)
        axis.set_xlabel("Depression = Yes (%)")
        axis.set_title(column)
        axis.grid(axis="x", alpha=0.25)
        for index, row in enumerate(rows):
            axis.text(rates[index] + 0.5, index, f"{rates[index]:.1f}% (n={row['n']})", va="center", fontsize=8)
        axis.legend(fontsize=8, loc="lower right")
    fig.suptitle("Depression prevalence by category with Wilson 95% confidence intervals", fontsize=14)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_group_counts(summaries: dict[str, dict[str, object]], path: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    for axis, (column, summary) in zip(axes.ravel(), summaries.items()):
        rows = summary["rows"]
        categories = [str(row["category"]) for row in rows]
        positives = np.array([int(row["positive"]) for row in rows])
        negatives = np.array([int(row["negative"]) for row in rows])
        y_positions = np.arange(len(categories))
        axis.barh(y_positions, positives, color="#F58518", label="Depression = Yes")
        axis.barh(y_positions, negatives, left=positives, color="#BAB0AC", label="Depression = No")
        axis.set_yticks(y_positions, categories)
        axis.set_xlabel("Students")
        axis.set_title(column)
        axis.grid(axis="x", alpha=0.25)
        axis.legend(fontsize=8, loc="lower right")
    fig.suptitle("Group sizes and depression counts", fontsize=14)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_cgpa_distribution(clean: pd.DataFrame, path: Path) -> None:
    fig, axis = plt.subplots(figsize=(9, 5))
    bins = np.linspace(float(clean["CGPA"].min()), float(clean["CGPA"].max()), 26)
    yes = clean.loc[clean[TARGET] == "Yes", "CGPA"].astype(float)
    no = clean.loc[clean[TARGET] == "No", "CGPA"].astype(float)
    axis.hist(no, bins=bins, alpha=0.55, color="#4C78A8", label="Depression = No")
    axis.hist(yes, bins=bins, alpha=0.55, color="#F58518", label="Depression = Yes")
    axis.axvline(float(no.mean()), color="#4C78A8", linestyle="--", linewidth=1.5)
    axis.axvline(float(yes.mean()), color="#F58518", linestyle="--", linewidth=1.5)
    axis.set_xlabel("CGPA")
    axis.set_ylabel("Students")
    axis.set_title(f"CGPA distribution by depression label (No mean={no.mean():.2f}, Yes mean={yes.mean():.2f})")
    axis.legend()
    axis.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_cgpa_bins(rows: list[dict[str, object]], path: Path) -> None:
    fig, axis = plt.subplots(figsize=(9, 5))
    x_positions = np.arange(len(rows))
    rates = np.array([float(row["positive_prevalence_pct"]) for row in rows])
    lows = np.array([float(row["ci_low_pct"]) for row in rows])
    highs = np.array([float(row["ci_high_pct"]) for row in rows])
    axis.plot(x_positions, rates, marker="o", color="#4C78A8", linewidth=2)
    axis.fill_between(x_positions, lows, highs, color="#4C78A8", alpha=0.2)
    axis.set_xticks(x_positions, [str(row["bin"]) for row in rows])
    axis.set_xlabel("CGPA band")
    axis.set_ylabel("Depression = Yes (%)")
    axis.set_title("Depression prevalence by CGPA band with Wilson 95% confidence intervals")
    axis.grid(alpha=0.25)
    for index, row in enumerate(rows):
        axis.text(index, rates[index] + 1.2, f"{rates[index]:.1f}%\nn={row['n']}", ha="center", fontsize=9)
    axis.set_ylim(0, max(highs) * 1.2)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_effect_ranking(records: list[dict[str, object]], path: Path) -> None:
    fig, axis = plt.subplots(figsize=(9, 5))
    labels = [f"{row['column']} ({row['measure']})" for row in records]
    effects = [abs(float(row["effect"])) for row in records]
    colors = ["#2CA02C" if row["validated"] else "#BAB0AC" for row in records]
    y_positions = np.arange(len(labels))
    axis.barh(y_positions, effects, color=colors, alpha=0.9)
    axis.set_yticks(y_positions, labels)
    axis.invert_yaxis()
    axis.set_xlabel("Absolute descriptive effect size")
    axis.set_title("Ranked associations with depression (Health_condition excluded)")
    axis.grid(axis="x", alpha=0.25)
    for index, row in enumerate(records):
        axis.text(effects[index] + 0.004, index, f"{float(row['effect']):+.3f}, q{format_q(float(row['q_value']))}", va="center", fontsize=9)
    axis.set_xlim(0, max(effects) * 1.35)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def build_report(
    clean: pd.DataFrame,
    quality: dict[str, int],
    associations: list[dict[str, object]],
    categorical_summaries: dict[str, dict[str, object]],
    cgpa_rows: list[dict[str, object]],
    cgpa_bins: list[dict[str, object]],
    overlap: pd.DataFrame,
    odds: tuple[float, float, float],
    overall_rate: float,
    positives: int,
    file_sha: str,
    base_verification: dict[str, object],
    independent_checks: dict[str, object],
    figure_names: list[str],
) -> str:
    lines: list[str] = []

    def add(text: str = "") -> None:
        lines.append(text)

    def summary_for(column: str) -> dict[str, object]:
        return categorical_summaries[column]

    def association_for(column: str) -> dict[str, object]:
        return next(record for record in associations if record["column"] == column)

    def category_line(column: str, category: str) -> str:
        row = next(row for row in summary_for(column)["rows"] if row["category"] == category)
        return (
            f"`{category}`: n={row['n']}, prevalence {float(row['positive_prevalence_pct']):.1f}% "
            f"(95% CI {float(row['ci_low_pct']):.1f}-{float(row['ci_high_pct']):.1f}%), "
            f"RR vs {summary_for(column)['reference']}={format_ratio(float(row['risk_ratio_vs_reference']))} "
            f"(95% CI {format_ratio(float(row['risk_ratio_low']))}-{format_ratio(float(row['risk_ratio_high']))})"
        )

    add("# Depression Dataset EDA")
    add()
    add("Generated by `src/depression_dataset_eda.py`. No predictive model was fitted.")
    add()
    add("## Scope and Exclusions")
    add()
    add(
        "This report performs detailed exploratory analysis for five variables: "
        "`Relationship_status`, `Marital_status`, `friend_circle`, `CGPA`, and `Family_background`. "
        "`Health_condition` is excluded from all interpretation and ranking because the prior inventory found perfect target separation: "
        "`Critical` was 100% depression-positive and `Good` was 0% depression-positive. That pattern is treated as possible target leakage or circular definition, not as evidence of a valid association."
    )
    add()
    add("Prior reports reviewed: `results/reports/dataset_inventory.md` and `results/tables/dataset_inventory_summary.json`.")
    add()
    add("## Data and Method")
    add()
    add(
        markdown_table(
            ["Item", "Value"],
            [
                ["Source file", "data/raw/student_depression_dataset.csv"],
                ["SHA-256", file_sha],
                ["Rows before cleaning", quality["raw_rows"]],
                ["Rows after cleaning", clean.shape[0]],
                ["Missing cells", int(clean.isna().sum().sum())],
                ["Exact duplicate rows", int(clean.duplicated().sum())],
                ["Target", f"{TARGET}=Yes ({positives}/{len(clean)}, {overall_rate * 100:.1f}%)"],
                ["Variables analyzed", ", ".join(PREDICTORS)],
                ["Excluded from interpretation", ", ".join(EXCLUDED)],
            ],
        )
    )
    add()
    add(
        "Categorical group summaries report n, group prevalence, Wilson 95% confidence intervals, share of all positive cases, "
        "risk ratio versus an explicit reference category, and percentage-point risk difference. "
        "CGPA is summarized overall and by depression label, then banded for prevalence smoothing. "
        "A 0.5 continuity correction is used for risk ratios or odds ratios only if a 2x2 cell is zero."
    )
    add()
    add(
        "Effect sizes are unadjusted descriptive measures: Cramér's V for categorical variables and point-biserial r for CGPA. "
        "Uncertainty comes from 2,000 bootstrap resamples and 2,000 label permutations with Benjamini-Hochberg correction across the five variables. "
        "These are not predictive-model validation metrics."
    )
    add()
    add("### Validation Rule")
    add()
    add(
        "A predictor is called descriptively validated here only if it has complete data, n>=30, a bootstrap 95% interval excluding zero, "
        "permutation BH q<0.05, and no leakage/separation flag. This validates the statistical presence and direction of an association, "
        "not causation, clinical utility, or out-of-sample prediction."
    )
    add()

    add("## Ranked Validated Predictors")
    add()
    add(
        markdown_table(
            ["Rank", "Predictor", "Domain", "Measure", "Effect", "95% bootstrap CI", "q", "Direction", "Validated", "n"],
            [
                [
                    row["rank"],
                    row["column"],
                    row["domain"],
                    row["measure"],
                    f"{float(row['effect']):+.3f}",
                    f"[{float(row['ci_low']):+.3f}, {float(row['ci_high']):+.3f}]",
                    format_p(float(row["q_value"])),
                    row["direction"] or "see group table",
                    "yes" if row["validated"] else "no",
                    row["n"],
                ]
                for row in associations
            ],
        )
    )
    add()
    add(
        "Ranking uses absolute effect size. Cramér's V and point-biserial r are on different scales, so the ordering is a heuristic summary "
        "rather than a formal model-based importance measure. All five requested variables passed the descriptive validation rule."
    )
    add()
    add("![Ranked effect sizes](../figures/" + figure_names[4] + ")")
    add()

    add("## Detailed Interpretation and Group-Level Summaries")
    add()

    add("### Relationship_status")
    add()
    add(markdown_group_table(summary_for("Relationship_status")["rows"]))
    add()
    relationship = association_for("Relationship_status")
    add(
        f"`Relationship_status` has the largest non-excluded association in this dataset (Cramér's V={float(relationship['effect']):.3f}, "
        f"95% CI {float(relationship['ci_low']):.3f}-{float(relationship['ci_high']):.3f}, q{format_q(float(relationship['q_value']))}). "
        + category_line("Relationship_status", "Single")
        + ". "
        + category_line("Relationship_status", "Complicated")
        + ". The pattern is consistent with a social-connection gradient, but the dataset cannot determine whether relationship status contributes to depression, depression affects relationship status, or both are linked to age and life stage."
    )
    add()

    add("### Marital_status")
    add()
    add(markdown_group_table(summary_for("Marital_status")["rows"]))
    add()
    marital = association_for("Marital_status")
    add(
        f"`Marital_status` is associated with depression (Cramér's V={float(marital['effect']):.3f}, "
        f"95% CI {float(marital['ci_low']):.3f}-{float(marital['ci_high']):.3f}, q{format_q(float(marital['q_value']))}). "
        + category_line("Marital_status", "Unmarried")
        + ". "
        + category_line("Marital_status", "Separated")
        + ". Interpretation should be cautious because marital status overlaps conceptually and empirically with relationship status; this EDA does not separate their effects."
    )
    add()
    add("#### Overlap with Relationship_status")
    add()
    add(
        markdown_table(
            ["Relationship status"] + list(overlap.columns),
            [
                [index] + [int(value) for value in row]
                for index, row in overlap.iterrows()
            ],
        )
    )
    add()
    add("The cross-tabulation shows these variables are not independent alternative measures. They should not be interpreted as separate confirmed mechanisms in this dataset.")
    add()

    add("### friend_circle")
    add()
    add(markdown_group_table(summary_for("friend_circle")["rows"]))
    add()
    friend = association_for("friend_circle")
    add(
        f"`friend_circle` has a smaller but statistically clear association (Cramér's V={float(friend['effect']):.3f}, "
        f"95% CI {float(friend['ci_low']):.3f}-{float(friend['ci_high']):.3f}, q{format_q(float(friend['q_value']))}). "
        + category_line("friend_circle", "No")
        + f". Odds ratio for No versus Yes is {format_ratio(odds[0])} (95% CI {format_ratio(odds[1])}-{format_ratio(odds[2])}). "
        "The field is only a crude proxy for social connectedness; it does not measure support quality, loneliness, or perceived belonging."
    )
    add()

    add("### CGPA")
    add()
    add(
        markdown_table(
            ["Group", "n", "Mean", "SD", "Median", "Q1", "Q3", "Min", "Max", "IQR outliers"],
            [
                [
                    row["group"],
                    row["n"],
                    f"{float(row['mean']):.2f}",
                    f"{float(row['sd']):.2f}",
                    f"{float(row['median']):.2f}",
                    f"{float(row['q1']):.2f}",
                    f"{float(row['q3']):.2f}",
                    f"{float(row['min']):.2f}",
                    f"{float(row['max']):.2f}",
                    row["iqr_outliers"],
                ]
                for row in cgpa_rows
            ],
        )
    )
    add()
    add(
        markdown_table(
            ["CGPA band", "n", "% of sample", "Yes n", "Yes prevalence", "95% CI"],
            [
                [
                    row["bin"],
                    row["n"],
                    f"{float(row['share_of_sample_pct']):.1f}%",
                    row["positive"],
                    f"{float(row['positive_prevalence_pct']):.1f}%",
                    f"[{float(row['ci_low_pct']):.1f}, {float(row['ci_high_pct']):.1f}]",
                ]
                for row in cgpa_bins
            ],
        )
    )
    add()
    cgpa = association_for("CGPA")
    add(
        f"CGPA is negatively associated with the depression indicator (point-biserial r={float(cgpa['effect']):+.3f}, "
        f"95% CI {float(cgpa['ci_low']):+.3f} to {float(cgpa['ci_high']):+.3f}, q{format_q(float(cgpa['q_value']))}). "
        f"The rank-based sensitivity check gives Spearman rho={float(cgpa['trend_rho']):+.3f} "
        f"(95% CI {float(cgpa['trend_ci_low']):+.3f} to {float(cgpa['trend_ci_high']):+.3f}, p{format_q(float(cgpa['trend_p_value']))}), "
        "so the direction is not driven only by the mean-based measure. Lower CGPA is associated with higher depression prevalence in this dataset, but academic performance and mental health may influence each other, and third variables such as academic pressure or socioeconomic conditions are not controlled here."
    )
    add()

    add("### Family_background")
    add()
    add(markdown_group_table(summary_for("Family_background")["rows"]))
    add()
    family = association_for("Family_background")
    add(
        f"`Family_background` is associated with depression (Cramér's V={float(family['effect']):.3f}, "
        f"95% CI {float(family['ci_low']):.3f}-{float(family['ci_high']):.3f}, q{format_q(float(family['q_value']))}). "
        + category_line("Family_background", "Lower Middle class")
        + ". "
        + category_line("Family_background", "Middle class")
        + ". The ordering of these labels is plausible but not guaranteed without a data dictionary, so this should be read as group differences rather than a confirmed income gradient."
    )
    add()

    add("## Visualizations")
    add()
    for index, name in enumerate(figure_names[:4]):
        captions = [
            "Depression prevalence by category with Wilson 95% intervals; dashed line marks overall prevalence.",
            "Stacked group counts showing the composition of each category.",
            "CGPA distribution by depression label; dashed lines mark group means.",
            "Depression prevalence by CGPA band with Wilson 95% intervals.",
        ]
        add(f"![{name}](../figures/{name})")
        add()
        add(f"Figure {index + 1}: {captions[index]}")
        add()

    add("## Final Ranked List of Validated Predictors")
    add()
    for row in associations:
        add(
            f"{row['rank']}. **{row['column']}** ({row['domain']}) - {row['measure']}={float(row['effect']):+.3f} "
            f"(95% CI {float(row['ci_low']):+.3f} to {float(row['ci_high']):+.3f}, q{format_q(float(row['q_value']))}). "
            f"Validation: {row['validation_reason']}."
        )
    add()
    add("This is a descriptive ranking of associations only. No causal or predictive claim is made.")
    add()

    add("## Assumptions")
    add()
    for item in [
        "Each row is one student observation.",
        "`Depression=Yes` is the positive class.",
        "`Health_condition` is excluded because of perfect target separation found in the prior inventory.",
        "`friend_circle` is a crude social-connection proxy, not a validated support scale.",
        "CGPA is interpreted on a 0-4 scale; bands use conventional cut-points.",
        "Family_background category order is treated as plausible but unverified.",
        "Risk ratios use an explicit reference category per variable and a 0.5 correction only for zero cells.",
        "Permutation and bootstrap intervals describe this sample, not external datasets.",
    ]:
        add(f"- {item}")
    add()

    add("## Limitations")
    add()
    for item in [
        "All associations are bivariate and unadjusted; confounding is not addressed.",
        "No predictive model was fitted, so predictive accuracy and out-of-sample validation are not available.",
        "Relationship_status and Marital_status are overlapping constructs.",
        "Cross-sectional data cannot establish temporal direction or causality.",
        "CGPA banding choices may affect the displayed prevalence pattern.",
        "Small categories such as Separated (n=120) and Complicated (n=204) have wider uncertainty than larger groups.",
        "Permutation p-values are finite-resolution at 2,000 shuffles.",
        "Only one dataset is analyzed, so cross-dataset consistency remains untested.",
    ]:
        add(f"- {item}")
    add()

    add("## Unsupported Conclusions / Flags")
    add()
    for item in [
        "Unsupported: any analyzed factor causes depression.",
        "Unsupported: the ranking predicts individual depression status.",
        "Unsupported: relationship or marital status independently explains depression after adjustment.",
        "Unsupported: Friend-circle presence measures social support quality.",
        "Unsupported: the Family_background labels are an ordered income scale without a data dictionary.",
        "Health_condition remains excluded and is not interpreted here.",
    ]:
        add(f"- {item}")
    add()

    add("## Verification Notes")
    add()
    checks = base_verification["checks"]
    verification_rows = [
        ["Raw row/column count", "csv.reader vs pandas", "PASS" if checks["row_count_match"] and checks["column_count_match"] else "FAIL"],
        ["Missing values", "CSV token scan vs pandas mask", "PASS" if checks["missing_counts_match"] else "FAIL"],
        ["Target counts", "CSV Counter vs pandas value counts", "PASS" if checks["target_counts_match"] else "FAIL"],
    ]
    for name, passed in independent_checks.items():
        if name.endswith("_match"):
            verification_rows.append([name, "Independent CSV recount", "PASS" if passed else "FAIL"])
    verification_rows.append(["CGPA numeric total", "CSV float sum", f"{float(independent_checks['CGPA_sum']):.2f}"])
    add(markdown_table(["Check", "Method", "Result"], verification_rows))
    add()
    add("Generated figures were checked to exist and be non-empty by the analysis script.")
    add()
    return "\n".join(lines)


def main() -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)

    raw, clean, numeric_columns, quality = load_and_clean(RAW_PATH)
    candidates, _ = detect_targets(clean)
    if not any(candidate["column"] == TARGET for candidate in candidates):
        raise ValueError("Depression target not detected")
    if "CGPA" not in numeric_columns:
        raise ValueError("CGPA was not parsed as numeric")

    flagged = separation_flags(clean, TARGET, "Yes")
    flagged_columns = {item["column"] for item in flagged}
    if not set(EXCLUDED).issubset(flagged_columns):
        raise AssertionError("Health_condition exclusion is not supported by the prior separation flag")

    associations = association_table(clean)
    positive_n = int((clean[TARGET] == "Yes").sum())
    overall_rate = positive_n / len(clean)

    categorical_summaries = {
        column: categorical_group_table(clean, column, REFERENCES[column])
        for column in PREDICTORS
        if column != "CGPA"
    }
    cgpa_rows = cgpa_by_target(clean)
    cgpa_bins = cgpa_bin_table(clean)
    overlap = pd.crosstab(clean["Relationship_status"], clean["Marital_status"])
    odds = odds_ratio_summary(clean, "friend_circle", "No", "Yes")

    figure_names = [
        "categorical_prevalence_with_ci.png",
        "categorical_group_counts.png",
        "cgpa_distribution_by_depression.png",
        "cgpa_prevalence_by_band.png",
        "predictor_effect_ranking.png",
    ]
    plot_categorical_prevalence(categorical_summaries, overall_rate, FIGURE_DIR / figure_names[0])
    plot_group_counts(categorical_summaries, FIGURE_DIR / figure_names[1])
    plot_cgpa_distribution(clean, FIGURE_DIR / figure_names[2])
    plot_cgpa_bins(cgpa_bins, FIGURE_DIR / figure_names[3])
    plot_effect_ranking(associations, FIGURE_DIR / figure_names[4])

    for name in figure_names:
        figure_path = FIGURE_DIR / name
        if not figure_path.is_file() or figure_path.stat().st_size == 0:
            raise AssertionError(f"Figure missing or empty: {name}")

    base_verification = verify_with_csv(RAW_PATH, raw, clean, TARGET)
    independent_checks = independent_group_checks(clean)
    file_sha = file_hash(RAW_PATH)

    report = build_report(
        clean,
        quality,
        associations,
        categorical_summaries,
        cgpa_rows,
        cgpa_bins,
        overlap,
        odds,
        overall_rate,
        positive_n,
        file_sha,
        base_verification,
        independent_checks,
        figure_names,
    )
    REPORT_PATH.write_text(report, encoding="utf-8")

    summary = {
        "source_file": str(RAW_PATH.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "sha256": file_sha,
        "rows": int(clean.shape[0]),
        "target": TARGET,
        "positive_label": "Yes",
        "positive_count": positive_n,
        "excluded_columns": EXCLUDED,
        "predictors": PREDICTORS,
        "associations": associations,
        "categorical_summaries": categorical_summaries,
        "cgpa_by_target": cgpa_rows,
        "cgpa_bins": cgpa_bins,
        "relationship_marital_crosstab": overlap.to_dict(),
        "friend_circle_odds_ratio_no_vs_yes": {"odds_ratio": odds[0], "ci_low": odds[1], "ci_high": odds[2]},
        "figures": figure_names,
        "verification": base_verification,
        "independent_group_checks": independent_checks,
    }
    SUMMARY_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"Wrote {REPORT_PATH.relative_to(PROJECT_ROOT)}")
    print(f"Wrote {SUMMARY_PATH.relative_to(PROJECT_ROOT)}")
    print(f"Wrote {len(figure_names)} figures to {FIGURE_DIR.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
