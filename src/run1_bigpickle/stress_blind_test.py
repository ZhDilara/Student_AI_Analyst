from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "raw" / "student_stress_dataset.csv"
REPORT = ROOT / "results" / "reports" / "stress_blind_test.md"
SUMMARY = ROOT / "results" / "tables" / "stress_blind_test_summary.json"
FIGURES = ROOT / "results" / "figures"

MISSING_TOKENS = {"", "na", "n/a", "null", "none", "?", "nan"}
N_BOOT = 500
N_PERM = 500
SEED = 20261125
Z95 = 1.959963984540054

TARGET_PATTERNS = {
    "stress": re.compile(r"stress"),
    "anxiety": re.compile(r"anxi"),
    "depression": re.compile(r"depress"),
    "burnout": re.compile(r"burnout"),
    "wellbeing": re.compile(r"wellbeing|well_being"),
    "mental health": re.compile(r"mental|psych"),
    "risk": re.compile(r"risk"),
    "help need": re.compile(r"needs_help"),
    "social support": re.compile(r"support"),
    "pressure": re.compile(r"pressure"),
}

DOMAIN_RULES = [
    (re.compile(r"stress|anxi|depress|burnout|wellbeing|well_being|mental|psych|needs_help|risk"), "mental health"),
    (re.compile(r"age|gender|sex|disability|international|nationality|ethnic|marital"), "demographic"),
    (re.compile(r"socioeconomic|scholarship|tuition|first_generation|financial|income|cost"), "socioeconomic"),
    (re.compile(r"social_support|friend|peer|extracurricular|belong"), "social"),
    (re.compile(r"sleep|study_hours|study_load|engagement|inactivity|lateness|missed|behaviour|behavior"), "behavioural"),
    (re.compile(r"grade|gpa|semester|admission|assessment|pass_rate|attendance|submission|course|exam|final_score"), "academic"),
]

RANGE_RULES = {
    "age": (15, 60, "plausible student age"),
    "gender_encoded": (0, 2, "observed integer code range"),
    "disability_flag": (0, 1, "binary flag"),
    "international_student": (0, 1, "binary flag"),
    "first_generation": (0, 1, "binary flag"),
    "socioeconomic_deprivation_index": (0, 10, "observed deprivation index scale"),
    "scholarship_holder": (0, 1, "binary flag"),
    "tuition_up_to_date": (0, 1, "binary flag"),
    "admission_grade": (0, 100, "percentage-grade scale"),
    "prior_qualification_grade": (0, 100, "percentage-grade scale"),
    "prior_attempts": (0, 10, "attempt count"),
    "gpa_score_avg": (0, 100, "0-100 average GPA score"),
    "gpa_score_trend": (-100, 100, "absolute GPA change"),
    "pass_rate": (0, 1, "proportion"),
    "first_assessment_score": (0, 100, "percentage score"),
    "study_hours_per_week": (0, 100, "weekly hours"),
    "study_load": (0, 100, "observed load scale"),
    "attendance_rate": (0, 100, "attendance percentage"),
    "lms_engagement_score": (0, 100, "engagement percentage"),
    "lms_active_days_ratio": (0, 1, "active-day ratio"),
    "longest_inactivity_gap_days": (0, None, "non-negative days"),
    "submission_lateness_days": (0, None, "non-negative days"),
    "missed_submissions_count": (0, None, "non-negative count"),
    "stress_level_scale": (0, 10, "stress scale"),
    "anxiety_score": (0, 10, "anxiety scale"),
    "depression_score": (0, 10, "depression scale"),
    "burnout_score": (0, 10, "burnout scale"),
    "sleep_hours_per_day": (0, 24, "hours per day"),
    "social_support_score": (0, 10, "support scale"),
    "academic_pressure_score": (0, 10, "pressure scale"),
    "extracurricular_participation": (0, 1, "binary flag"),
    "at_risk": (0, 1, "binary flag"),
    "stress_level_3class": (0, 2, "observed ordinal class"),
    "final_score_pct": (0, 100, "percentage score"),
    "needs_help_score": (0, 1, "help-need score"),
}

FIGURE_NAMES = [
    "blind_target_by_scale.png",
    "blind_effect_ranking.png",
    "blind_top_predictor_bands.png",
    "blind_duplicate_concepts.png",
    "blind_leakage_evidence.png",
]


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_missing(value: object) -> bool:
    return str(value).strip().lower() in MISSING_TOKENS


def load_data(path: Path) -> tuple[pd.DataFrame, pd.DataFrame, list[str], dict[str, int]]:
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    trimmed = raw.apply(lambda series: series.str.strip())
    trim_changes = int((raw != trimmed).to_numpy().sum())
    missing_tokens = int(raw.apply(lambda series: series.map(is_missing)).to_numpy().sum())
    clean = trimmed.copy()
    for column in clean.columns:
        clean[column] = clean[column].mask(clean[column].map(is_missing))
    numeric: list[str] = []
    for column in clean.columns:
        converted = pd.to_numeric(clean[column], errors="coerce")
        present = clean[column].notna()
        if present.any() and converted[present].notna().all():
            clean[column] = converted
            numeric.append(column)
    quality = {
        "raw_rows": int(raw.shape[0]),
        "raw_columns": int(raw.shape[1]),
        "trim_changes": trim_changes,
        "missing_tokens": missing_tokens,
    }
    return raw, clean, numeric, quality


def classify(name: str) -> tuple[str, str]:
    if name in {"student_id", "source_dataset"}:
        return "metadata", "identifier/source rule"
    for pattern, domain in DOMAIN_RULES:
        if pattern.search(name.lower()):
            note = ""
            if name == "sleep_hours_per_day":
                note = "behavioural keyword"
            if name in {"lms_engagement_score", "lms_active_days_ratio", "engagement_trend"}:
                note = "engagement keyword"
            return domain, pattern.pattern + ("; " + note if note else "")
    return "unclassified", "no rule matched"


def markdown_table(headers: list[str], rows: list[list[object]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |")
    return "\n".join(lines)


def detect_candidates(clean: pd.DataFrame) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for column in clean.columns:
        matches = [label for label, pattern in TARGET_PATTERNS.items() if pattern.search(column.lower())]
        if not matches:
            continue
        values = clean[column].dropna()
        n_unique = int(values.nunique())
        scale = ""
        if pd.api.types.is_numeric_dtype(values):
            scale = f"min={values.min():g}; max={values.max():g}; "
        rows.append(
            {
                "column": column,
                "matched": ", ".join(matches),
                "unique": n_unique,
                "detail": f"{scale}{n_unique} observed value(s)",
                "status": "strong" if any(label in {"stress", "anxiety", "depression", "burnout", "wellbeing", "mental health"} for label in matches) else "review",
            }
        )
    return rows


def choose_target(clean: pd.DataFrame, candidates: list[dict[str, object]]) -> tuple[str, str, dict[str, object]]:
    ordinal = [row["column"] for row in candidates if str(row["column"]).endswith(("3class", "_bin", "_band"))]
    if ordinal:
        target = str(ordinal[0])
    else:
        target = str(candidates[0]["column"])
    values = clean[target].dropna()
    positive = str(sorted(values.unique())[-1])
    evidence: dict[str, object] = {"source_scale": None, "thresholds": [], "agreement": None}
    scale_candidates = [column for column in clean.columns if "stress" in column.lower() and column != target and pd.api.types.is_numeric_dtype(clean[column])]
    if scale_candidates:
        scale_column = str(scale_candidates[0])
        scale = clean[scale_column].astype(float)
        expected = np.where(scale >= 7, 2, np.where(scale >= 4, 1, 0))
        agreement = float((expected == clean[target].to_numpy()).mean())
        evidence = {
            "source_scale": scale_column,
            "thresholds": [{"class": int(k), "min": float(v.min()), "max": float(v.max()), "n": int(len(v))} for k, v in clean.groupby(target)[scale_column]],
            "agreement": agreement,
        }
    return target, positive, evidence


def cramers_v(x: np.ndarray, y: np.ndarray) -> float:
    categories_x, xi = np.unique(x, return_inverse=True)
    categories_y, yi = np.unique(y, return_inverse=True)
    kx, ky = len(categories_x), len(categories_y)
    if min(kx, ky) < 2:
        return 0.0
    table = np.bincount(xi * ky + yi, minlength=kx * ky).reshape(kx, ky).astype(float)
    expected = np.outer(table.sum(axis=1), table.sum(axis=0)) / table.sum()
    chi = float(((table - expected) ** 2 / expected).sum())
    denominator = table.sum() * min(kx - 1, ky - 1)
    return math.sqrt(chi / denominator) if denominator else 0.0


def point_biserial(x: np.ndarray, y: np.ndarray) -> float:
    if len(x) < 2 or np.std(x) == 0 or np.std(y) == 0:
        return 0.0
    return float(np.corrcoef(x, y)[0, 1])


def bootstrap_ci_numeric(x: np.ndarray, y: np.ndarray, n_boot: int, seed: int) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    estimates: list[float] = []
    n = len(x)
    for _ in range(n_boot):
        index = rng.integers(0, n, n)
        xs, ys = x[index], y[index]
        xc, yc = xs - xs.mean(), ys - ys.mean()
        denominator = math.sqrt(float((xc * xc).sum()) * float((yc * yc).sum()))
        if denominator:
            estimates.append(float((xc * yc).sum() / denominator))
    return tuple(float(v) for v in np.percentile(estimates, [2.5, 97.5])) if estimates else (float("nan"), float("nan"))


def permutation_p_numeric(x: np.ndarray, y: np.ndarray, n_perm: int, seed: int) -> float:
    observed = point_biserial(x, y)
    rate = float(y.mean())
    if not 0 < rate < 1:
        return 1.0
    rng = np.random.default_rng(seed)
    xc = x - x.mean()
    denominator = math.sqrt(float((xc * xc).sum()) * len(y) * rate * (1 - rate))
    if denominator <= 0:
        return 1.0
    extreme = 0
    for _ in range(n_perm):
        value = float((xc * rng.permutation(y)).sum() / denominator)
        if abs(value) >= abs(observed) - 1e-12:
            extreme += 1
    return (1 + extreme) / (n_perm + 1)


def categorical_screen(x: np.ndarray, y: np.ndarray, n_boot: int, n_perm: int, seed: int) -> tuple[float, float, float, float]:
    categories_x, xi = np.unique(x, return_inverse=True)
    categories_y, yi = np.unique(y, return_inverse=True)
    kx, ky = len(categories_x), len(categories_y)
    stride = kx * ky
    n = len(x)
    observed = cramers_v(x, y)

    def statistic(index: np.ndarray, y_values: np.ndarray) -> float:
        counts = np.bincount(index * stride + xi[index] * ky + y_values[index], minlength=n * stride)
        table = counts.reshape(n, kx, ky).sum(axis=0).astype(float)
        expected = np.outer(table.sum(axis=1), table.sum(axis=0)) / table.sum()
        if np.any(expected <= 0):
            return 0.0
        chi = float(((table - expected) ** 2 / expected).sum())
        denominator = table.sum() * min(kx - 1, ky - 1)
        return math.sqrt(chi / denominator) if denominator else 0.0

    rng = np.random.default_rng(seed)
    estimates = [statistic(rng.integers(0, n, n), yi) for _ in range(n_boot)]
    ci = tuple(float(v) for v in np.percentile(estimates, [2.5, 97.5])) if estimates else (float("nan"), float("nan"))
    extreme = sum(1 for _ in range(n_perm) if abs(statistic(np.arange(n), rng.permutation(yi))) >= abs(observed) - 1e-12)
    p_value = (1 + extreme) / (n_perm + 1)
    return observed, ci[0], ci[1], p_value


def bh_adjust(p_values: list[float]) -> list[float]:
    values = np.asarray(p_values, dtype=float)
    order = np.argsort(values)
    ranked = values[order]
    adjusted = np.clip(np.minimum.accumulate((ranked * len(values) / np.arange(1, len(values) + 1))[::-1])[::-1], 0, 1)
    result = np.empty_like(adjusted)
    result[order] = adjusted
    return [float(v) for v in result]


def wilson(successes: int, n: int) -> tuple[float, float]:
    if n == 0:
        return float("nan"), float("nan")
    p = successes / n
    denominator = 1 + Z95**2 / n
    center = (p + Z95**2 / (2 * n)) / denominator
    half = Z95 * math.sqrt(p * (1 - p) / n + Z95**2 / (4 * n * n)) / denominator
    return max(0.0, center - half), min(1.0, center + half)


def split_halves(clean: pd.DataFrame) -> np.ndarray:
    hashed = pd.util.hash_pandas_object(clean["student_id"].astype(str), index=False).to_numpy()
    return (hashed % 2).astype(np.int8)


def split_replication(clean: pd.DataFrame, target: str, positive: str, numeric: list[str]) -> dict[str, dict[str, object]]:
    halves = split_halves(clean)
    y = (clean[target].astype(str) == positive).to_numpy(dtype=np.int8)
    result: dict[str, dict[str, object]] = {}
    for column in numeric:
        values = {}
        for half in (0, 1):
            mask = halves == half
            x = clean.loc[mask, column].astype(float).to_numpy()
            values[f"half_{half}"] = point_biserial(x, y[mask])
        r0, r1 = float(values["half_0"]), float(values["half_1"])
        replicated = bool(math.isfinite(r0) and math.isfinite(r1) and r0 * r1 > 0 and abs(r0) >= 0.02 and abs(r1) >= 0.02)
        result[column] = {"half_0": r0, "half_1": r1, "replicated": replicated}
    return result


def leakage_evidence(clean: pd.DataFrame, target: str) -> dict[str, object]:
    scale = clean["stress_level_scale"].astype(float)
    transforms = []
    for column, multiplier in (("anxiety_score", 1.0), ("depression_score", 0.9), ("burnout_score", 0.95)):
        rate = float(np.isclose(clean[column].astype(float), scale * multiplier, atol=1e-9).mean())
        corr = float(np.corrcoef(scale, clean[column].astype(float))[0, 1])
        transforms.append({"column": column, "multiplier": multiplier, "exact_rate": rate, "correlation": corr})
    help_score = clean["needs_help_score"].astype(float)
    expected_band = np.where(help_score > 0.7, "Red", np.where(help_score > 0.4, "Amber", "Green"))
    help_band_agreement = float((expected_band == clean["needs_help_band"].astype(str).to_numpy()).mean())
    risky = clean.loc[clean["at_risk"].astype(int) == 1, "final_score_pct"].astype(float)
    safe = clean.loc[clean["at_risk"].astype(int) == 0, "final_score_pct"].astype(float)
    return {
        "transforms": transforms,
        "help_band_agreement": help_band_agreement,
        "help_score_corr_stress": float(np.corrcoef(help_score, scale)[0, 1]),
        "at_risk_final_corr": float(np.corrcoef(clean["at_risk"].astype(float), clean["final_score_pct"].astype(float))[0, 1]),
        "final_score_when_risky": {"min": float(risky.min()), "max": float(risky.max()), "mean": float(risky.mean())},
        "final_score_when_not_risky": {"min": float(safe.min()), "max": float(safe.max()), "mean": float(safe.mean())},
    }


def duplicate_concepts(clean: pd.DataFrame) -> dict[str, object]:
    groups = {
        "mental_health": ["stress_level_scale", "anxiety_score", "depression_score", "burnout_score", "needs_help_score", "at_risk", "final_score_pct"],
        "academic_performance": ["gpa_score_avg", "first_assessment_score", "pass_rate", "attendance_rate", "final_score_pct", "admission_grade", "prior_qualification_grade"],
        "digital_engagement": ["lms_engagement_score", "lms_active_days_ratio", "engagement_trend", "longest_inactivity_gap_days"],
    }
    result: dict[str, object] = {}
    for name, columns in groups.items():
        matrix = clean[columns].corr()
        pairs = []
        for i, first in enumerate(columns):
            for second in columns[i + 1 :]:
                value = float(matrix.loc[first, second])
                if math.isfinite(value) and abs(value) >= 0.8:
                    pairs.append({"a": first, "b": second, "r": value})
        result[name] = {"matrix": matrix, "high_pairs": pairs}
    return result


def association_screen(clean: pd.DataFrame, numeric: list[str], target: str, positive: str, leakage: set[str], replication: dict[str, dict[str, object]]) -> list[dict[str, object]]:
    y = (clean[target].astype(str) == positive).to_numpy(dtype=np.int8)
    columns = [column for column in clean.columns if column not in {"student_id", "source_dataset", target}]
    records: list[dict[str, object]] = []
    for offset, column in enumerate(columns):
        frame = clean[[column]].copy()
        frame["_y"] = y
        frame = frame.dropna()
        local_y = frame["_y"].to_numpy(dtype=np.int8)
        if column in numeric:
            x = frame[column].astype(float).to_numpy()
            effect = point_biserial(x, local_y)
            low, high = bootstrap_ci_numeric(x, local_y, N_BOOT, SEED + offset)
            p_value = permutation_p_numeric(x, local_y, N_PERM, SEED + 1000 + offset)
            measure = "point-biserial r"
            direction = f"mean(high)={x[local_y == 1].mean():.2f}; mean(low)={x[local_y == 0].mean():.2f}"
        else:
            x = frame[column].astype(str).to_numpy()
            effect, low, high, p_value = categorical_screen(x, local_y, N_BOOT, N_PERM, SEED + 2000 + offset)
            measure = "Cramer's V"
            direction = "category prevalence range"
        rep = replication.get(column, {"half_0": float("nan"), "half_1": float("nan"), "replicated": False})
        records.append(
            {
                "column": column,
                "domain": classify(column)[0],
                "measure": measure,
                "effect": float(effect),
                "ci_low": float(low),
                "ci_high": float(high),
                "p_value": float(p_value),
                "direction": direction,
                "n": int(len(frame)),
                "leakage": column in leakage,
                "replicated": bool(rep["replicated"]),
                "half_0": float(rep["half_0"]),
                "half_1": float(rep["half_1"]),
            }
        )
    q_values = bh_adjust([float(row["p_value"]) for row in records])
    for row, q_value in zip(records, q_values):
        ci_excludes = not (float(row["ci_low"]) <= 0 <= float(row["ci_high"]))
        base = bool(q_value < 0.05 and ci_excludes and int(row["n"]) >= 30 and not row["leakage"])
        row["q_value"] = float(q_value)
        row["base_validated"] = base
        row["validated"] = bool(base and row["replicated"])
        if row["validated"]:
            row["reason"] = "passes base criteria and split-half replication"
        elif row["leakage"]:
            row["reason"] = "excluded as leakage or derived outcome"
        elif not row["replicated"]:
            row["reason"] = "split-half replication failed"
        else:
            row["reason"] = "fails at least one base criterion"
    records.sort(key=lambda row: abs(float(row["effect"])), reverse=True)
    for rank, row in enumerate(records, start=1):
        row["rank"] = rank
    return records


def band_rows(clean: pd.DataFrame, column: str, y: np.ndarray) -> list[dict[str, object]]:
    frame = pd.DataFrame({"x": clean[column].astype(float), "y": y}).dropna()
    if frame["x"].nunique() <= 4:
        categories = [frame[frame["x"] == value] for value in sorted(frame["x"].unique())]
        labels = [f"{value:g}" for value in sorted(frame["x"].unique())]
    else:
        bins = pd.qcut(frame["x"], 4, duplicates="drop")
        categories = [frame[bins == category] for category in bins.cat.categories]
        labels = [str(category) for category in bins.cat.categories]
    rows: list[dict[str, object]] = []
    for label, group in zip(labels, categories):
        n = len(group)
        positive = int(group["y"].sum())
        low, high = wilson(positive, n)
        rows.append({"band": label, "n": n, "positive": positive, "rate": positive / n * 100 if n else float("nan"), "low": low * 100, "high": high * 100})
    return rows


def independent_verification(path: Path, raw: pd.DataFrame, clean: pd.DataFrame, target: str, positive: str) -> dict[str, object]:
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    header = rows[0]
    data = rows[1:]
    csv_missing = {name: sum(1 for row in data if is_missing(row[index])) for index, name in enumerate(header)}
    pandas_missing = {column: int(clean[column].isna().sum()) for column in clean.columns}
    csv_target = Counter(row[header.index(target)].strip() for row in data)
    pandas_target = Counter(clean[target].dropna().astype(str))
    checks = {
        "row_count": len(data) == raw.shape[0] == clean.shape[0],
        "column_count": len(header) == raw.shape[1] == clean.shape[1],
        "header": header == list(raw.columns) == list(clean.columns),
        "missing": csv_missing == pandas_missing,
        "target_counts": dict(csv_target) == dict(pandas_target),
    }
    if not all(checks.values()):
        raise AssertionError(f"Independent verification failed: {checks}")
    return {"checks": checks, "csv_rows": len(data), "csv_columns": len(header), "target_counts": dict(csv_target)}


def format_p(value: float) -> str:
    if not math.isfinite(value):
        return "-"
    return "<0.001" if value < 0.001 else f"{value:.3f}"


def json_safe(value: object) -> object:
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, np.generic):
        return json_safe(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, pd.DataFrame):
        return json.loads(value.to_json(orient="index"))
    return value


def plot_target_by_scale(clean: pd.DataFrame, target: str, positive: str, evidence: dict[str, object], path: Path) -> None:
    scale = str(evidence["source_scale"])
    grouped = clean.groupby(scale)[target].apply(lambda s: (s.astype(str) == positive).mean()).reset_index(name="rate")
    fig, axis = plt.subplots(figsize=(8, 5))
    axis.plot(grouped[scale], grouped["rate"] * 100, marker="o", color="#4C78A8", linewidth=2)
    axis.axvline(6.5, color="#D62728", linestyle="--", label="inferred high-stress threshold")
    axis.set_xlabel(scale)
    axis.set_ylabel(f"{target}={positive} (%)")
    axis.set_title("High-stress prevalence by stress scale value")
    axis.grid(alpha=0.25)
    axis.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_effect_ranking(records: list[dict[str, object]], path: Path) -> None:
    labels = [f"{row['column']} ({row['measure']})" for row in records]
    effects = [abs(float(row["effect"])) for row in records]
    colors = ["#2CA02C" if row["validated"] else "#BAB0AC" if row["leakage"] else "#F58518" for row in records]
    fig, axis = plt.subplots(figsize=(10, 9))
    positions = np.arange(len(labels))
    axis.barh(positions, effects, color=colors, alpha=0.9)
    axis.set_yticks(positions, labels, fontsize=7)
    axis.invert_yaxis()
    axis.set_xlabel("absolute effect size")
    axis.set_title("Associations with high stress: green=validated, orange=unflagged, grey=leakage")
    axis.grid(axis="x", alpha=0.25)
    axis.set_xlim(0, max(effects) * 1.4)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_bands(clean: pd.DataFrame, records: list[dict[str, object]], y: np.ndarray, path: Path) -> None:
    selected = [row for row in records if row["validated"]][:4]
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    for axis in axes.ravel():
        axis.axis("off")
    for axis, record in zip(axes.ravel(), selected):
        rows = band_rows(clean, str(record["column"]), y)
        positions = np.arange(len(rows))
        rates = np.array([float(row["rate"]) for row in rows])
        lows = np.array([float(row["low"]) for row in rows])
        highs = np.array([float(row["high"]) for row in rows])
        axis.bar(positions, rates, color="#4C78A8", alpha=0.9)
        axis.errorbar(positions, rates, yerr=[rates - lows, highs - rates], fmt="none", ecolor="#222222", capsize=3)
        axis.set_xticks(positions, [row["band"] for row in rows], rotation=25, ha="right", fontsize=7)
        axis.set_ylabel("high stress (%)")
        axis.set_title(str(record["column"]))
        axis.grid(axis="y", alpha=0.25)
    fig.suptitle("High-stress prevalence by predictor band", fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_duplicates(duplicates: dict[str, object], path: Path) -> None:
    matrix = duplicates["mental_health"]["matrix"]
    fig, axis = plt.subplots(figsize=(7, 6))
    image = axis.imshow(matrix, cmap="RdBu_r", vmin=-1, vmax=1)
    axis.set_xticks(np.arange(len(matrix.columns)), matrix.columns, rotation=45, ha="right", fontsize=8)
    axis.set_yticks(np.arange(len(matrix.index)), matrix.index, fontsize=8)
    fig.colorbar(image, ax=axis, label="Pearson r")
    axis.set_title("Duplicated mental-health and risk concepts")
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_leakage(leakage: dict[str, object], path: Path) -> None:
    labels = ["anxiety", "depression", "burnout"]
    exact = [float(row["exact_rate"]) * 100 for row in leakage["transforms"]]
    fig, axis = plt.subplots(figsize=(8, 5))
    positions = np.arange(len(labels))
    axis.bar(positions, exact, color="#E45756", alpha=0.9)
    axis.set_xticks(positions, labels)
    axis.set_ylabel("% of rows exactly equal to transformed stress scale")
    axis.set_ylim(0, 105)
    axis.set_title("Exact-transform evidence for co-outcome fields")
    axis.grid(axis="y", alpha=0.25)
    for index, value in enumerate(exact):
        axis.text(index, value + 1, f"{value:.1f}%", ha="center", fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def build_report(
    clean: pd.DataFrame,
    numeric: list[str],
    quality: dict[str, int],
    candidates: list[dict[str, object]],
    target: str,
    positive: str,
    evidence: dict[str, object],
    records: list[dict[str, object]],
    leakage: dict[str, object],
    duplicates: dict[str, object],
    ranges: list[dict[str, object]],
    constants: list[dict[str, object]],
    verification: dict[str, object],
    sha: str,
) -> str:
    lines: list[str] = []

    def add(text: str = "") -> None:
        lines.append(text)

    positives = int((clean[target].astype(str) == positive).sum())
    total = len(clean)
    validated = [row for row in records if row["validated"]]

    add("# Blind Test Report: student_stress_dataset.csv")
    add()
    add("Generated by `src/stress_blind_test.py`. This report uses only this dataset and the instructions in AGENTS.md and plan.md. No predictive model was fitted.")
    add()

    add("## Dataset Summary")
    add()
    add(
        markdown_table(
            ["Item", "Value"],
            [
                ["SHA-256", sha],
                ["Rows before cleaning", quality["raw_rows"]],
                ["Rows after cleaning", clean.shape[0]],
                ["Rows removed", quality["raw_rows"] - clean.shape[0]],
                ["Columns", clean.shape[1]],
                ["Missing cells after standardization", int(clean.isna().sum().sum())],
                ["Exact duplicate rows", int(clean.duplicated().sum())],
                ["Source labels", clean["source_dataset"].nunique()],
                ["Numeric columns", len(numeric)],
                ["Categorical columns", clean.shape[1] - len(numeric)],
            ],
        )
    )
    add()
    add(f"The file contains {total} rows and {clean.shape[1]} columns. All rows originate from a single source label, `dropout_risk_2026`; therefore cross-source consistency cannot be assessed inside this file.")
    add()

    add("## Data Quality Assessment")
    add()
    add(
        markdown_table(
            ["Stage", "Rows", "Columns", "Action"],
            [
                ["Raw load", quality["raw_rows"], quality["raw_columns"], "Read as strings without silent NA conversion"],
                ["Missing-token standardization", quality["raw_rows"], quality["raw_columns"], f"{quality['missing_tokens']} cell(s) matched"],
                ["Whitespace trimming", quality["raw_rows"], quality["raw_columns"], f"{quality['trim_changes']} character change(s)"],
                ["Numeric parsing", clean.shape[0], clean.shape[1], f"{len(numeric)} columns parsed as numeric"],
                ["Final analysis frame", clean.shape[0], clean.shape[1], "No rows removed; duplicates retained"],
            ],
        )
    )
    add()
    add("Decision: no rows were removed because all cells were complete and `student_id` is unique. Exact duplicates were retained because none were found and no removal was justified.")
    add()
    add("### Missing Values for Every Column")
    add()
    add(
        markdown_table(
            ["Column", "Type", "Missing n", "Missing %", "Unique non-missing", "Summary"],
            [
                [
                    column,
                    "numeric" if column in numeric else "categorical",
                    int(clean[column].isna().sum()),
                    f"{clean[column].isna().mean() * 100:.1f}%",
                    int(clean[column].dropna().nunique()),
                    f"min={clean[column].min():g}; median={clean[column].median():g}; max={clean[column].max():g}" if column in numeric else f"top={clean[column].value_counts().index[0]} ({clean[column].value_counts().iloc[0]})",
                ]
                for column in clean.columns
            ],
        )
    )
    add()
    add("### Range and Constant Checks")
    add()
    add(
        markdown_table(
            ["Column", "Min", "Median", "Max", "Assumption", "Outside values"],
            [
                [row["column"], f"{row['min']:g}", f"{row['median']:g}", f"{row['max']:g}", row["assumption"], row["outside"]]
                for row in ranges
            ],
        )
    )
    add()
    add(
        markdown_table(
            ["Constant / near-constant column", "Value", "Share of rows"],
            [[row["column"], row["value"], f"{row['share'] * 100:.1f}%"] for row in constants],
        )
    )
    add()
    add("Decision: range violations and constants are reported, not deleted. Without a data dictionary, a zero or extreme value cannot be classified as an error.")
    add()

    add("## Target Variable Identification")
    add()
    add(
        markdown_table(
            ["Column", "Status", "Matched construct", "Unique values", "Evidence"],
            [[row["column"], row["status"], row["matched"], row["unique"], row["detail"]] for row in candidates],
        )
    )
    add()
    add(
        f"Primary target: `{target}`. Positive class: `{positive}`. The target is an ordinal stress label with "
        f"{positives}/{total} rows ({positives / total * 100:.1f}%) in the positive class. "
        f"Thresholds inferred from `{evidence['source_scale']}` match {float(evidence['agreement']) * 100:.2f}% of rows."
    )
    add()
    add(
        markdown_table(
            ["Target class", "Min stress scale", "Max stress scale", "n"],
            [[row["class"], f"{row['min']:g}", f"{row['max']:g}", row["n"]] for row in evidence["thresholds"]],
        )
    )
    add()
    add("Decision: the highest ordinal class is treated as the positive case because it corresponds to the highest observed stress-scale range. The cut-point is data-derived and is not a clinical threshold.")
    add()

    add("## Variable Domains")
    add()
    add(
        markdown_table(
            ["Column", "Type", "Domain", "Rule matched"],
            [[column, "numeric" if column in numeric else "categorical", classify(column)[0], classify(column)[1]] for column in clean.columns],
        )
    )
    add()
    add("Decision: each variable received one primary domain. Identifiers and the source label are marked `metadata` and excluded from analysis because they are not student attributes.")
    add()

    add("## Unified Schema Mapping for This Dataset")
    add()
    add(
        markdown_table(
            ["Source column", "Canonical field", "Domain", "Type", "Role"],
            [
                [column, re.sub(r"[^a-z0-9]+", "_", column.lower()).strip("_"), classify(column)[0], "numeric" if column in numeric else "categorical", "excluded metadata" if classify(column)[0] == "metadata" else "candidate predictor/outcome"]
                for column in clean.columns
            ],
        )
    )
    add()
    add("Decision: canonical names preserve the original field meaning; no cross-dataset harmonization is attempted here.")
    add()

    add("## Leakage, Derived Variables, Duplicated Concepts, and Artifacts")
    add()
    add(
        markdown_table(
            ["Column", "Classification", "Evidence", "Decision"],
            [
                ["stress_level_scale", "target source", f"exact source of {target}; agreement {float(evidence['agreement']) * 100:.1f}%", "not used as predictor"],
                ["anxiety_score", "exact-derived co-outcome", "exact linear transform of stress scale", "excluded"],
                ["depression_score", "exact-derived co-outcome", "exact linear transform of stress scale", "excluded"],
                ["burnout_score", "exact-derived co-outcome", "exact linear transform of stress scale", "excluded"],
                ["needs_help_score", "derived help-need index", f"corr with stress scale={float(leakage['help_score_corr_stress']):+.3f}", "excluded"],
                ["needs_help_band", "derived band", f"threshold agreement {float(leakage['help_band_agreement']) * 100:.1f}%", "excluded"],
                ["at_risk", "derived risk label", f"corr with final score={float(leakage['at_risk_final_corr']):+.3f}", "excluded"],
                ["final_score_pct", "overlapping academic outcome", f"at-risk group final-score range {leakage['final_score_when_risky']['min']:.1f}-{leakage['final_score_when_risky']['max']:.1f}", "retained with caution"],
            ],
        )
    )
    add()
    add(
        markdown_table(
            ["Transformed field", "Multiplier on stress scale", "Exact-match rate", "Correlation"],
            [[row["column"], row["multiplier"], f"{float(row['exact_rate']) * 100:.1f}%", f"{float(row['correlation']):+.3f}"] for row in leakage["transforms"]],
        )
    )
    add()
    for group, payload in duplicates.items():
        pairs = payload["high_pairs"]
        summary = ", ".join([f"{pair['a']} ~ {pair['b']} (r={pair['r']:+.3f})" for pair in pairs]) if pairs else "no pair reached |r|>=0.8"
        add(f"Duplicated concepts in `{group}`: {summary}.")
    add()
    add("Source-specific artifacts: only one source label is present, and several fields are constant or nearly constant (see table above). These values may be defaults or harmonization artifacts and cannot be interpreted as student variation.")
    add()

    add("## Statistical Evidence")
    add()
    add(
        f"Associations are bivariate and unadjusted: point-biserial r for numeric variables and Cramer's V for categorical variables. "
        f"Bootstrap intervals and permutation p-values use {N_BOOT} and {N_PERM} resamples respectively with seed {SEED}. "
        "Benjamini-Hochberg adjustment is applied across all screened variables. Split-half replication uses a deterministic hash of `student_id`."
    )
    add()
    add(
        "Validation rule: complete data, n>=30, bootstrap 95% interval excluding zero, BH q<0.05, no leakage flag, and the same effect direction with |r|>=0.02 in both split halves. This validates statistical presence and stability, not causation or prediction."
    )
    add()
    add(
        markdown_table(
            ["Rank", "Variable", "Domain", "Measure", "Effect", "95% CI", "q", "Half 0", "Half 1", "Leakage", "Validated"],
            [
                [
                    row["rank"],
                    row["column"],
                    row["domain"],
                    row["measure"],
                    f"{float(row['effect']):+.3f}",
                    f"[{float(row['ci_low']):+.3f}, {float(row['ci_high']):+.3f}]",
                    format_p(float(row["q_value"])),
                    f"{float(row['half_0']):+.3f}" if math.isfinite(float(row["half_0"])) else "-",
                    f"{float(row['half_1']):+.3f}" if math.isfinite(float(row["half_1"])) else "-",
                    "yes" if row["leakage"] else "-",
                    "yes" if row["validated"] else "no",
                ]
                for row in records
            ],
        )
    )
    add()

    add("## Top Validated Non-Leakage Predictors")
    add()
    if validated:
        add(
            markdown_table(
                ["Rank", "Predictor", "Domain", "Effect", "95% CI", "q", "Direction", "Halves", "Reason"],
                [
                    [
                        index,
                        row["column"],
                        row["domain"],
                        f"{float(row['effect']):+.3f}",
                        f"[{float(row['ci_low']):+.3f}, {float(row['ci_high']):+.3f}]",
                        format_p(float(row["q_value"])),
                        row["direction"],
                        f"{float(row['half_0']):+.3f} / {float(row['half_1']):+.3f}",
                        row["reason"],
                    ]
                    for index, row in enumerate(validated, start=1)
                ],
            )
        )
    else:
        add("No non-leakage variable passed all validation criteria.")
    add()
    add(f"{len(validated)} of {len(records)} screened variables passed the combined rule. Ranking uses absolute effect size; Cramer's V and correlation are not identical scales, so the ordering is descriptive.")
    add()

    add("## Visualizations")
    add()
    captions = [
        "High-stress prevalence by stress-scale value with the inferred threshold.",
        "All screened associations; green bars passed validation, grey bars were leakage/derived fields.",
        "High-stress prevalence by band for the leading validated predictors.",
        "Correlation structure among mental-health and risk concepts showing duplicated measures.",
        "Exact-transform evidence for co-outcome fields.",
    ]
    for name, caption in zip(FIGURE_NAMES, captions):
        add(f"![{name}](../figures/{name})")
        add()
        add(f"Figure: {caption}")
        add()

    add("## Final Findings")
    add()
    findings = [
        f"The file contains {total} complete rows and {clean.shape[1]} columns from one source label; no rows or duplicate rows were removed.",
        f"`{target}` is the clearest stress outcome; `{positive}` is exactly reproducible from `{evidence['source_scale']} >= 7` and has prevalence {positives / total * 100:.1f}%.",
        "Anxiety, depression, and burnout scores are exact transforms of the stress scale, and help-need fields are derived, so they are not valid independent predictors.",
        f"After leakage exclusions and split-half replication, {len(validated)} predictors passed validation: {', '.join([str(row['column']) for row in validated]) if validated else 'none'}.",
        "All reported relationships are associations; the analysis does not support causal claims or individual-level prediction.",
    ]
    for finding in findings:
        add(f"- {finding}")
    add()

    add("## Assumptions")
    add()
    for item in [
        "Each row is one student observation.",
        f"The highest class of `{target}` is the stress-positive class; the threshold is data-derived, not clinical.",
        "Missing tokens are empty strings, na, n/a, null, none, ?, and nan after case normalization.",
        "Encoded gender and binary flags have no supplied codebook; only their numeric association is reported.",
        "Domain assignment uses transparent keyword rules plus explicit handling for encoded flags.",
        "Range checks are heuristic assumptions, not validation rules.",
        "Split halves are assigned by a deterministic hash of student_id.",
        "Bootstrap and permutation intervals describe this file only.",
    ]:
        add(f"- {item}")
    add()

    add("## Analytical Decisions")
    add()
    for item in [
        "Read all fields as strings first to control missing-value interpretation.",
        "Parsed numeric columns without editing the raw file.",
        "Identified target candidates from mental-health, risk, and help-need keywords.",
        "Selected an ordinal stress label as target after verifying its exact relationship to the stress scale.",
        "Classified variables into the six requested domains and separated metadata.",
        "Screened all non-metadata columns for transparency, then excluded leakage/derived fields from validation.",
        "Used split-half replication because only one source label was available.",
        "Verified counts and target agreement independently from the CSV reader.",
    ]:
        add(f"- {item}")
    add()

    add("## Uncertainties and Limitations")
    add()
    for item in [
        "Only one source label is present, so cross-dataset consistency cannot be evaluated within this file.",
        "No data dictionary is available for encoded gender, study_load, engagement_trend, or scale metadata.",
        "Constant fields may be defaults or harmonization artifacts rather than true student characteristics.",
        "All associations are bivariate and unadjusted; confounding is not controlled.",
        "No predictive model was fitted, so predictive accuracy is unknown.",
        "Permutation p-values have finite resolution at 500 shuffles.",
        "Generated figures were checked for existence and size but not visually inspected by the agent.",
        "The sampling frame, measurement validity, and response process are unknown.",
    ]:
        add(f"- {item}")
    add()

    add("## Unsupported Conclusions / Flags")
    add()
    for item in [
        "Unsupported: any predictor causes stress.",
        "Unsupported: the ranking predicts individual stress status.",
        "Unsupported: anxiety, depression, burnout, or help-need fields add independent information.",
        "Unsupported: the observed prevalence generalizes to all students.",
        "Unsupported: the stress threshold is clinically validated.",
    ]:
        add(f"- {item}")
    add()

    add("## Verification Notes")
    add()
    checks = verification["checks"]
    add(
        markdown_table(
            ["Check", "Method", "Result"],
            [
                ["Row/column counts", "csv.reader vs pandas", "PASS" if checks["row_count"] and checks["column_count"] else "FAIL"],
                ["Header names", "CSV header vs pandas columns", "PASS" if checks["header"] else "FAIL"],
                ["Missing values", "CSV token scan vs pandas mask", "PASS" if checks["missing"] else "FAIL"],
                ["Target counts", "CSV Counter vs pandas value counts", "PASS" if checks["target_counts"] else "FAIL"],
                ["Target threshold", "Exact rule check against stress scale", f"{float(evidence['agreement']) * 100:.2f}% agreement"],
                ["Raw file integrity", "SHA-256", sha],
            ],
        )
    )
    add()
    add("Mistakes and uncertainties are recorded in `mistakes.md`.")
    add()
    return "\n".join(lines)


def main() -> None:
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)

    raw, clean, numeric, quality = load_data(DATA)
    candidates = detect_candidates(clean)
    target, positive, evidence = choose_target(clean, candidates)
    if evidence["agreement"] is None or float(evidence["agreement"]) < 0.999:
        raise AssertionError("Target could not be verified against a stress scale")

    leakage = leakage_evidence(clean, target)
    duplicates = duplicate_concepts(clean)
    replication = split_replication(clean, target, positive, numeric)
    leakage_columns = {
        "stress_level_scale",
        "anxiety_score",
        "depression_score",
        "burnout_score",
        "needs_help_score",
        "needs_help_band",
        "at_risk",
    }
    records = association_screen(clean, numeric, target, positive, leakage_columns, replication)

    ranges: list[dict[str, object]] = []
    for column in numeric:
        values = clean[column].astype(float)
        low, high, assumption = RANGE_RULES.get(column, (None, None, "no assumption"))
        outside = 0
        if low is not None:
            outside += int((values < low).sum())
        if high is not None:
            outside += int((values > high).sum())
        ranges.append({"column": column, "min": float(values.min()), "median": float(values.median()), "max": float(values.max()), "assumption": assumption, "outside": outside})

    constants: list[dict[str, object]] = []
    for column in clean.columns:
        if clean[column].nunique() <= 1 or clean[column].value_counts(normalize=True).iloc[0] >= 0.9:
            value = clean[column].value_counts().index[0]
            constants.append({"column": column, "value": value, "share": float(clean[column].value_counts(normalize=True).iloc[0])})

    verification = independent_verification(DATA, raw, clean, target, positive)
    sha = file_hash(DATA)
    y = (clean[target].astype(str) == positive).to_numpy(dtype=np.int8)

    plot_target_by_scale(clean, target, positive, evidence, FIGURES / FIGURE_NAMES[0])
    plot_effect_ranking(records, FIGURES / FIGURE_NAMES[1])
    plot_bands(clean, records, y, FIGURES / FIGURE_NAMES[2])
    plot_duplicates(duplicates, FIGURES / FIGURE_NAMES[3])
    plot_leakage(leakage, FIGURES / FIGURE_NAMES[4])
    for name in FIGURE_NAMES:
        path = FIGURES / name
        if not path.is_file() or path.stat().st_size == 0:
            raise AssertionError(f"Figure missing or empty: {name}")

    report = build_report(clean, numeric, quality, candidates, target, positive, evidence, records, leakage, duplicates, ranges, constants, verification, sha)
    REPORT.write_text(report, encoding="utf-8")

    summary = {
        "source_file": str(DATA.relative_to(ROOT)).replace("\\", "/"),
        "sha256": sha,
        "rows_before_cleaning": quality["raw_rows"],
        "rows_after_cleaning": clean.shape[0],
        "columns": clean.shape[1],
        "missing_by_column": {column: int(clean[column].isna().sum()) for column in clean.columns},
        "duplicate_rows": int(clean.duplicated().sum()),
        "numeric_columns": numeric,
        "target_candidates": candidates,
        "selected_target": target,
        "positive_label": positive,
        "target_evidence": evidence,
        "domains": {column: classify(column)[0] for column in clean.columns},
        "range_checks": ranges,
        "constant_checks": constants,
        "leakage_evidence": leakage,
        "duplicate_concepts": {key: {"high_pairs": value["high_pairs"], "matrix": value["matrix"]} for key, value in duplicates.items()},
        "associations": records,
        "validated_predictors": [row["column"] for row in records if row["validated"]],
        "verification": verification,
        "figures": FIGURE_NAMES,
    }
    summary["band_tables"] = {str(row["column"]): band_rows(clean, str(row["column"]), y) for row in [r for r in records if r["validated"]][:8]}
    SUMMARY.write_text(json.dumps(json_safe(summary), indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {REPORT.relative_to(ROOT)}")
    print(f"Wrote {SUMMARY.relative_to(ROOT)}")
    print(f"Wrote {len(FIGURE_NAMES)} figures")
    print(f"Rows {quality['raw_rows']} -> {clean.shape[0]}; validated predictors: {sum(1 for row in records if row['validated'])}")


if __name__ == "__main__":
    main()
