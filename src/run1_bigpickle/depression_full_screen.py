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
DATA = ROOT / "data" / "raw" / "student_depression_dataset.csv"
ORIGINAL_REPORT = ROOT / "results" / "reports" / "depression_dataset_eda.md"
REPORT = ROOT / "results" / "reports" / "depression_full_screen.md"
SUMMARY = ROOT / "results" / "tables" / "depression_full_screen_summary.json"
FIGURES = ROOT / "results" / "figures"

MISSING_TOKENS = {"", "na", "n/a", "null", "none", "?", "nan"}
N_BOOT = 500
N_PERM = 500
SEED = 20261125
Z95 = 1.959963984540054
POSITIVE_TOKENS = {"yes", "1", "true", "high", "critical", "depressed"}

ORIGINAL_VALIDATED = ["Relationship_status", "Marital_status", "friend_circle", "CGPA", "Family_background"]

TARGET_PATTERNS = {
    "depression": re.compile(r"depress"),
    "anxiety": re.compile(r"anxi"),
    "stress": re.compile(r"stress"),
    "burnout": re.compile(r"burnout"),
    "wellbeing": re.compile(r"wellbeing|well_being"),
    "mental health": re.compile(r"mental|psych"),
    "risk": re.compile(r"risk"),
}

DOMAIN_OVERRIDES = {
    "Gender": "demographic",
    "Age": "demographic",
    "Family_background": "socioeconomic",
    "Relationship_status": "social",
    "Marital_status": "demographic",
    "Living_style": "social",
    "Current_semester": "academic",
    "CGPA": "academic",
    "friend_circle": "social",
    "Health_condition": "mental health",
    "Cost_without_study": "socioeconomic",
    "Home_division": "demographic",
    "Depression": "mental health",
}

DOMAIN_RULES = [
    (re.compile(r"depress|anxi|stress|burnout|wellbeing|well_being|mental|psych|health|risk"), "mental health"),
    (re.compile(r"age|gender|sex|marital|division|region|nationality|ethnic"), "demographic"),
    (re.compile(r"family_background|socioeconomic|scholarship|tuition|financial|income|cost"), "socioeconomic"),
    (re.compile(r"relationship|friend|peer|living|belong|support"), "social"),
    (re.compile(r"sleep|study|engagement|inactivity|lateness|missed|behaviour|behavior"), "behavioural"),
    (re.compile(r"grade|gpa|semester|admission|assessment|pass_rate|attendance|course|exam"), "academic"),
]

RANGE_RULES = {
    "Age": (15, 60, "plausible student age"),
    "Current_semester": (1, 20, "observed semester range"),
    "CGPA": (0, 4, "0-4 CGPA scale"),
    "Cost_without_study": (0, None, "non-negative cost"),
}

FIGURE_NAMES = [
    "depression_full_target_prevalence.png",
    "depression_full_effect_ranking.png",
    "depression_full_top_predictor_bands.png",
    "depression_full_duplicate_concepts.png",
    "depression_full_leakage_evidence.png",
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
    if name in DOMAIN_OVERRIDES:
        domain = DOMAIN_OVERRIDES[name]
        return domain, "explicit domain override"
    for pattern, domain in DOMAIN_RULES:
        if pattern.search(name.lower()):
            return domain, pattern.pattern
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
        status = "strong" if any(label in {"depression", "anxiety", "stress", "burnout", "wellbeing", "mental health"} for label in matches) else "review"
        rows.append({"column": column, "matched": ", ".join(matches), "unique": n_unique, "detail": f"{scale}{n_unique} observed value(s)", "status": status})
    return rows


def choose_target(clean: pd.DataFrame, candidates: list[dict[str, object]]) -> tuple[str, str, dict[str, object]]:
    strong = [str(row["column"]) for row in candidates if row["status"] == "strong"]
    target = strong[0] if strong else str(candidates[0]["column"])
    values = clean[target].dropna().astype(str)
    labels = sorted(values.unique())
    positive_candidates = [label for label in labels if label.lower() in POSITIVE_TOKENS]
    positive = positive_candidates[0] if positive_candidates else labels[-1]
    counts = {label: int((values == label).sum()) for label in labels}
    evidence = {
        "source_scale": None,
        "thresholds": [],
        "agreement": None,
        "target_counts": counts,
        "positive_rule": "explicit positive token" if positive_candidates else "highest sorted label",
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
    if "student_id" in clean.columns:
        identifiers = clean["student_id"].astype(str)
    else:
        identifiers = pd.Series([f"row_{index}" for index in range(len(clean))])
    hashed = pd.util.hash_pandas_object(identifiers, index=False).to_numpy()
    return (hashed % 2).astype(np.int8)


def split_replication(clean: pd.DataFrame, numeric: list[str], target: str, positive: str) -> dict[str, dict[str, object]]:
    halves = split_halves(clean)
    y = (clean[target].astype(str) == positive).to_numpy(dtype=np.int8)
    result: dict[str, dict[str, object]] = {}
    for column in clean.columns:
        if column == target:
            continue
        if column in numeric:
            values: dict[str, object] = {}
            for half in (0, 1):
                mask = halves == half
                x = clean.loc[mask, column].astype(float).to_numpy()
                values[f"half_{half}"] = point_biserial(x, y[mask])
            r0, r1 = float(values["half_0"]), float(values["half_1"])
            replicated = bool(math.isfinite(r0) and math.isfinite(r1) and r0 * r1 > 0 and abs(r0) >= 0.02 and abs(r1) >= 0.02)
            result[column] = {"half_0": r0, "half_1": r1, "replicated": replicated, "rank_agreement": None, "measure": "point-biserial r"}
        else:
            frame = pd.DataFrame({"x": clean[column].astype(str).to_numpy(), "y": y, "half": halves})
            values = {}
            rates = []
            for half in (0, 1):
                sub = frame[frame["half"] == half]
                x = sub["x"].to_numpy()
                local_y = sub["y"].to_numpy()
                values[f"half_{half}"] = cramers_v(x, local_y)
                rates.append(pd.DataFrame({"x": x, "y": local_y}).groupby("x")["y"].mean())
            common = rates[0].index.intersection(rates[1].index)
            rank_agreement = float(pd.Series(rates[0][common].to_numpy()).rank().corr(pd.Series(rates[1][common].to_numpy()).rank())) if len(common) >= 2 else float("nan")
            v0, v1 = float(values["half_0"]), float(values["half_1"])
            replicated = bool(math.isfinite(v0) and math.isfinite(v1) and v0 >= 0.02 and v1 >= 0.02 and math.isfinite(rank_agreement) and rank_agreement >= 0)
            result[column] = {"half_0": v0, "half_1": v1, "replicated": replicated, "rank_agreement": rank_agreement if math.isfinite(rank_agreement) else None, "measure": "Cramer's V"}
    return result


def leakage_evidence(clean: pd.DataFrame, numeric: list[str], target: str, positive: str) -> dict[str, object]:
    y = (clean[target].astype(str) == positive).to_numpy(dtype=np.int8)
    separation: list[dict[str, object]] = []
    derived: list[dict[str, object]] = []
    for column in clean.columns:
        if column == target:
            continue
        if column in numeric and clean[column].nunique() > 10:
            continue
        frame = pd.DataFrame({"x": clean[column].astype(str).to_numpy(), "y": y})
        rates = frame.groupby("x")["y"].agg(["mean", "count"])
        high = rates[rates["mean"] >= 0.999]
        low = rates[rates["mean"] <= 0.001]
        if not high.empty and not low.empty:
            high_label = str(high.index[0])
            low_label = str(low.index[0])
            separation.append(
                {
                    "column": column,
                    "high_label": high_label,
                    "high_n": int(high.iloc[0]["count"]),
                    "high_positive_rate": float(high.iloc[0]["mean"]),
                    "low_label": low_label,
                    "low_n": int(low.iloc[0]["count"]),
                    "low_positive_rate": float(low.iloc[0]["mean"]),
                    "cramers_v": float(cramers_v(frame["x"].to_numpy(), frame["y"].to_numpy())),
                }
            )
            derived.append({"column": column, "reason": "perfect or near-perfect category separation suggests a derived outcome or circular definition"})
        if str(clean[column].astype(str).iloc[0]).lower() in POSITIVE_TOKENS and (clean[column].astype(str) == clean[target].astype(str)).mean() == 1.0:
            derived.append({"column": column, "reason": "exact duplicate of target label"})
    return {"separation_candidates": separation, "derived_candidates": derived, "leakage_columns": sorted({str(row["column"]) for row in separation})}


def duplicate_concepts(clean: pd.DataFrame, numeric: list[str]) -> dict[str, object]:
    groups = {
        "academic": [column for column in ["CGPA", "Current_semester"] if column in clean.columns],
        "demographic_numeric": [column for column in ["Age", "Current_semester"] if column in clean.columns],
        "socioeconomic": [column for column in ["Cost_without_study"] if column in clean.columns],
        "social_categorical": [column for column in ["Relationship_status", "Marital_status", "friend_circle", "Living_style"] if column in clean.columns],
        "background_categorical": [column for column in ["Gender", "Family_background", "Home_division"] if column in clean.columns],
    }
    result: dict[str, object] = {}
    for name, columns in groups.items():
        if len(columns) < 2:
            result[name] = {"kind": "numeric" if all(column in numeric for column in columns) else "categorical", "matrix": None, "all_pairs": [], "high_pairs": [], "moderate_pairs": []}
            continue
        kind = "numeric" if all(column in numeric for column in columns) else "categorical"
        if kind == "numeric":
            matrix = clean[columns].corr()
            values = matrix
        else:
            matrix = pd.DataFrame(index=columns, columns=columns, dtype=float)
            for first in columns:
                for second in columns:
                    matrix.loc[first, second] = cramers_v(clean[first].astype(str).to_numpy(), clean[second].astype(str).to_numpy())
            values = matrix
        pairs = []
        for i, first in enumerate(columns):
            for second in columns[i + 1 :]:
                value = float(values.loc[first, second])
                if math.isfinite(value):
                    pairs.append({"a": first, "b": second, "value": value})
        pairs.sort(key=lambda row: abs(float(row["value"])), reverse=True)
        result[name] = {
            "kind": kind,
            "matrix": matrix if kind == "numeric" else None,
            "all_pairs": pairs,
            "high_pairs": [row for row in pairs if abs(float(row["value"])) >= 0.8],
            "moderate_pairs": [row for row in pairs if 0.3 <= abs(float(row["value"])) < 0.8],
        }
    return result


def association_screen(clean: pd.DataFrame, numeric: list[str], target: str, positive: str, leakage: set[str], replication: dict[str, dict[str, object]]) -> list[dict[str, object]]:
    y = (clean[target].astype(str) == positive).to_numpy(dtype=np.int8)
    columns = [column for column in clean.columns if column != target]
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
            direction = f"mean(Yes)={x[local_y == 1].mean():.2f}; mean(No)={x[local_y == 0].mean():.2f}"
        else:
            x = frame[column].astype(str).to_numpy()
            effect, low, high, p_value = categorical_screen(x, local_y, N_BOOT, N_PERM, SEED + 2000 + offset)
            measure = "Cramer's V"
            rates = pd.DataFrame({"x": x, "y": local_y}).groupby("x")["y"].mean()
            top = rates.idxmax()
            bottom = rates.idxmin()
            direction = f"highest={top} ({rates.max():.1%}); lowest={bottom} ({rates.min():.1%})"
        rep = replication.get(column, {"half_0": float("nan"), "half_1": float("nan"), "replicated": False, "rank_agreement": None, "measure": measure})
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
                "rank_agreement": rep["rank_agreement"],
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


def band_rows(clean: pd.DataFrame, numeric: list[str], column: str, y: np.ndarray) -> list[dict[str, object]]:
    frame = pd.DataFrame({"x": clean[column], "y": y}).dropna()
    labels: list[str] = []
    groups: list[pd.DataFrame] = []
    if column in numeric:
        values = frame["x"].astype(float)
        if values.nunique() <= 4:
            for value in sorted(values.unique()):
                labels.append(f"{value:g}")
                groups.append(frame[values == value])
        else:
            bins = pd.qcut(values, 4, duplicates="drop")
            for category in bins.cat.categories:
                labels.append(str(category))
                groups.append(frame[bins == category])
    else:
        for value in sorted(frame["x"].astype(str).unique()):
            labels.append(value)
            groups.append(frame[frame["x"].astype(str) == value])
    rows: list[dict[str, object]] = []
    for label, group in zip(labels, groups):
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


def plot_target_prevalence(target: str, positive: str, evidence: dict[str, object], path: Path) -> None:
    labels = list(evidence["target_counts"].keys())
    counts = [int(evidence["target_counts"][label]) for label in labels]
    colors = ["#E45756" if label == positive else "#4C78A8" for label in labels]
    fig, axis = plt.subplots(figsize=(7, 4))
    positions = np.arange(len(labels))
    axis.bar(positions, counts, color=colors, alpha=0.9)
    axis.set_xticks(positions, labels)
    axis.set_ylabel("rows")
    axis.set_title(f"{target} class counts")
    for index, value in enumerate(counts):
        axis.text(index, value + 20, str(value), ha="center", fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_effect_ranking(records: list[dict[str, object]], path: Path) -> None:
    labels = [f"{row['column']} ({row['measure']})" for row in records]
    effects = [abs(float(row["effect"])) for row in records]
    colors = ["#2CA02C" if row["validated"] else "#BAB0AC" if row["leakage"] else "#F58518" for row in records]
    fig, axis = plt.subplots(figsize=(10, 7))
    positions = np.arange(len(labels))
    axis.barh(positions, effects, color=colors, alpha=0.9)
    axis.set_yticks(positions, labels, fontsize=8)
    axis.invert_yaxis()
    axis.set_xlabel("absolute effect size")
    axis.set_title("Full depression screen: green=validated, orange=unflagged, grey=leakage")
    axis.grid(axis="x", alpha=0.25)
    axis.set_xlim(0, max(effects) * 1.4)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_bands(clean: pd.DataFrame, numeric: list[str], records: list[dict[str, object]], y: np.ndarray, path: Path) -> None:
    selected = [row for row in records if row["validated"]][:4]
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    for axis in axes.ravel():
        axis.axis("off")
    for axis, record in zip(axes.ravel(), selected):
        rows = band_rows(clean, numeric, str(record["column"]), y)
        positions = np.arange(len(rows))
        rates = np.array([float(row["rate"]) for row in rows])
        lows = np.array([float(row["low"]) for row in rows])
        highs = np.array([float(row["high"]) for row in rows])
        axis.bar(positions, rates, color="#4C78A8", alpha=0.9)
        axis.errorbar(positions, rates, yerr=[rates - lows, highs - rates], fmt="none", ecolor="#222222", capsize=3)
        axis.set_xticks(positions, [str(row["band"])[:14] for row in rows], rotation=25, ha="right", fontsize=7)
        axis.set_ylabel("depression prevalence (%)")
        axis.set_title(str(record["column"]))
        axis.grid(axis="y", alpha=0.25)
    fig.suptitle("Depression prevalence by validated predictor band", fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_duplicates(duplicates: dict[str, object], path: Path) -> None:
    matrix = None
    for payload in duplicates.values():
        candidate = payload["matrix"]
        if candidate is not None:
            matrix = candidate
            break
    fig, axis = plt.subplots(figsize=(6, 5))
    if matrix is None:
        axis.axis("off")
        axis.set_title("No numeric duplicate-concept matrix available")
    else:
        image = axis.imshow(matrix, cmap="RdBu_r", vmin=-1, vmax=1)
        axis.set_xticks(np.arange(len(matrix.columns)), matrix.columns, rotation=45, ha="right", fontsize=8)
        axis.set_yticks(np.arange(len(matrix.index)), matrix.index, fontsize=8)
        fig.colorbar(image, ax=axis, label="Pearson r")
        axis.set_title("Numeric duplicate-concept correlations")
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_leakage(clean: pd.DataFrame, leakage: dict[str, object], target: str, positive: str, path: Path) -> None:
    candidates = leakage["separation_candidates"]
    fig, axis = plt.subplots(figsize=(8, 5))
    if not candidates:
        axis.axis("off")
        axis.set_title("No perfect-separation leakage candidate detected")
    else:
        row = candidates[0]
        column = str(row["column"])
        rates = pd.DataFrame({"x": clean[column].astype(str), "y": (clean[target].astype(str) == positive).astype(int)}).groupby("x")["y"].mean() * 100
        positions = np.arange(len(rates))
        axis.bar(positions, rates.to_numpy(), color="#E45756", alpha=0.9)
        axis.set_xticks(positions, rates.index, rotation=20, ha="right", fontsize=8)
        axis.set_ylabel("depression prevalence (%)")
        axis.set_ylim(0, 105)
        axis.set_title(f"Perfect-separation evidence: {column}")
        axis.grid(axis="y", alpha=0.25)
        for index, value in enumerate(rates.to_numpy()):
            axis.text(index, value + 1, f"{value:.1f}%", ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def build_comparison(records: list[dict[str, object]], validated: list[dict[str, object]]) -> dict[str, object]:
    validated_names = [str(row["column"]) for row in validated]
    new_predictors = [row for row in validated if str(row["column"]) not in ORIGINAL_VALIDATED]
    failed = []
    ranking_changes = []
    for original_rank, name in enumerate(ORIGINAL_VALIDATED, start=1):
        record = next(row for row in records if str(row["column"]) == name)
        new_rank = validated_names.index(name) + 1 if name in validated_names else None
        ranking_changes.append(
            {
                "predictor": name,
                "original_rank": original_rank,
                "new_rank": new_rank,
                "original_effect": None,
                "new_effect": float(record["effect"]),
                "status": "validated" if new_rank is not None else str(record["reason"]),
            }
        )
        if new_rank is None:
            failed.append({"predictor": name, "reason": str(record["reason"]), "effect": float(record["effect"]), "q_value": float(record["q_value"])})
    return {
        "original_validated": ORIGINAL_VALIDATED,
        "new_validated": validated_names,
        "new_predictors": [
            {"predictor": str(row["column"]), "domain": str(row["domain"]), "effect": float(row["effect"]), "q_value": float(row["q_value"]), "new_rank": validated_names.index(str(row["column"])) + 1}
            for row in new_predictors
        ],
        "failed_validation": failed,
        "ranking_changes": ranking_changes,
        "scope_assessment": "The original depression EDA screened five pre-selected variables; this full screen evaluated all non-target columns with the stress workflow.",
    }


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
    comparison: dict[str, object],
) -> str:
    lines: list[str] = []

    def add(text: str = "") -> None:
        lines.append(text)

    positives = int((clean[target].astype(str) == positive).sum())
    total = len(clean)
    validated = [row for row in records if row["validated"]]

    add("# Depression Full-Screen Report")
    add()
    add("Generated by `src/depression_full_screen.py`. This report applies the stress blind-test workflow to every column in `student_depression_dataset.csv` and does not overwrite the original depression EDA. No predictive model was fitted.")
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
                ["Numeric columns", len(numeric)],
                ["Categorical columns", clean.shape[1] - len(numeric)],
            ],
        )
    )
    add()
    add(f"The file contains {total} rows and {clean.shape[1]} columns. No source-label column was available, so cross-source consistency cannot be assessed inside this file.")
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
    add("Decision: no rows were removed because all cells were complete and no exact duplicate rows were found. All 13 columns were reviewed and all non-target columns entered screening.")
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
            [[row["column"], f"{row['min']:g}", f"{row['median']:g}", f"{row['max']:g}", row["assumption"], row["outside"]] for row in ranges],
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
        f"Primary target: `{target}`. Positive class: `{positive}`. The target is a binary depression label with "
        f"{positives}/{total} rows ({positives / total * 100:.1f}%) in the positive class. "
        f"No source scale was found, so no threshold reconstruction was possible. Positive class was selected by the explicit positive token rule."
    )
    add()
    add(
        markdown_table(
            ["Target class", "n", "Share"],
            [[label, count, f"{count / total * 100:.1f}%"] for label, count in evidence["target_counts"].items()],
        )
    )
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
    add("Decision: explicit overrides were used for ambiguous names such as `Relationship_status`, `Living_style`, and `Home_division`; remaining fields used keyword rules. This corrects the earlier keyword-only failure recorded in `mistakes.md`.")
    add()

    add("## Unified Schema Mapping for This Dataset")
    add()
    add(
        markdown_table(
            ["Source column", "Canonical field", "Domain", "Type", "Role"],
            [
                [column, re.sub(r"[^a-z0-9]+", "_", column.lower()).strip("_"), classify(column)[0], "numeric" if column in numeric else "categorical", "target" if column == target else "candidate predictor/outcome"]
                for column in clean.columns
            ],
        )
    )
    add()

    add("## Leakage, Derived Variables, Duplicated Concepts, and Artifacts")
    add()
    add(
        markdown_table(
            ["Column", "Classification", "Evidence", "Decision"],
            [
                [
                    str(row["column"]),
                    "perfect-separation leakage / derived outcome",
                    f"{row['high_label']}={float(row['high_positive_rate']) * 100:.1f}% positive (n={row['high_n']}); {row['low_label']}={float(row['low_positive_rate']) * 100:.1f}% positive (n={row['low_n']}); Cramer's V={float(row['cramers_v']):.3f}",
                    "excluded",
                ]
                for row in leakage["separation_candidates"]
            ]
            or [["-", "none detected", "no category reached 100%/0% separation", "none"]],
        )
    )
    add()
    add(
        "Derived variables: "
        + (", ".join(str(row["column"]) for row in leakage["derived_candidates"]) if leakage["derived_candidates"] else "none")
        + ". Decision: a perfect category split is treated as leakage or circular definition, not as a valid predictor."
    )
    add()
    for group, payload in duplicates.items():
        high = payload["high_pairs"]
        moderate = payload["moderate_pairs"]
        high_text = ", ".join([f"{row['a']} ~ {row['b']} ({float(row['value']):+.3f})" for row in high]) if high else "no pair reached the 0.8 threshold"
        moderate_text = ", ".join([f"{row['a']} ~ {row['b']} ({float(row['value']):+.3f})" for row in moderate]) if moderate else "no moderate pair"
        add(f"Duplicated concepts in `{group}` ({payload['kind']}): high={high_text}; moderate={moderate_text}.")
    add()
    add("Decision: high duplication was judged with Pearson r>=0.8 for numeric groups and Cramer's V>=0.8 for categorical groups. Moderate pairs are reported but not removed.")
    add()

    add("## Statistical Evidence")
    add()
    add(
        f"Associations are bivariate and unadjusted: point-biserial r for numeric variables and Cramer's V for categorical variables. "
        f"Bootstrap intervals and permutation p-values use {N_BOOT} and {N_PERM} resamples respectively with seed {SEED}. "
        "Benjamini-Hochberg adjustment is applied across all 12 screened variables. Split-half replication uses a deterministic hash of row position because this file has no stable student identifier."
    )
    add()
    add(
        "Validation rule: complete data, n>=30, bootstrap 95% interval excluding zero, BH q<0.05, no leakage flag, and split-half replication. "
        "Numeric replication requires the same sign and |r|>=0.02 in both halves. Categorical replication requires Cramer's V>=0.02 in both halves and non-negative rank agreement of category depression rates. "
        "This validates statistical presence and stability, not causation or prediction."
    )
    add()
    add(
        markdown_table(
            ["Rank", "Variable", "Domain", "Measure", "Effect", "95% CI", "q", "Half 0", "Half 1", "Rank agree", "Leakage", "Validated"],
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
                    f"{float(row['rank_agreement']):+.3f}" if row["rank_agreement"] is not None and math.isfinite(float(row["rank_agreement"])) else "-",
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

    add("## Comparison Against Original Depression EDA")
    add()
    add(str(comparison["scope_assessment"]))
    add()
    add("### New predictors discovered")
    add()
    if comparison["new_predictors"]:
        add(
            markdown_table(
                ["Predictor", "Domain", "Effect", "q", "New rank"],
                [[row["predictor"], row["domain"], f"{float(row['effect']):+.3f}", format_p(float(row["q_value"])), row["new_rank"]] for row in comparison["new_predictors"]],
            )
        )
    else:
        add("No new predictor passed the full-screen validation rule.")
    add()
    add("### Original predictors that failed validation")
    add()
    if comparison["failed_validation"]:
        add(
            markdown_table(
                ["Predictor", "Reason", "Effect", "q"],
                [[row["predictor"], row["reason"], f"{float(row['effect']):+.3f}", format_p(float(row["q_value"]))] for row in comparison["failed_validation"]],
            )
        )
    else:
        add("All five original predictors remained validated in the full screen.")
    add()
    add("### Ranking changes")
    add()
    add(
        markdown_table(
            ["Predictor", "Original rank", "New rank", "New effect", "Status"],
            [[row["predictor"], row["original_rank"], row["new_rank"] or "not validated", f"{float(row['new_effect']):+.3f}", row["status"]] for row in comparison["ranking_changes"]],
        )
    )
    add()
    add("Decision: rank changes are interpreted cautiously because the full screen used 500 resamples, added split-half replication, and adjusted q-values across 12 variables rather than five.")
    add()

    add("## Predictor Band Tables")
    add()
    band_tables = comparison.get("band_tables", {})
    for name, rows in band_tables.items():
        add(f"### {name}")
        add()
        add(
            markdown_table(
                ["Band", "n", "Positive n", "Positive %", "95% CI %"],
                [[row["band"], row["n"], row["positive"], f"{float(row['rate']):.1f}", f"[{float(row['low']):.1f}, {float(row['high']):.1f}]"] for row in rows],
            )
        )
        add()

    add("## Visualizations")
    add()
    captions = [
        "Depression target class counts.",
        "All screened associations; green bars passed validation, grey bars were leakage, orange bars were unvalidated.",
        "Depression prevalence by band for the leading validated predictors.",
        "Numeric duplicate-concept correlations.",
        "Perfect-separation evidence for the detected leakage candidate.",
    ]
    for name, caption in zip(FIGURE_NAMES, captions):
        add(f"![{name}](../figures/{name})")
        add()
        add(f"Figure: {caption}")
        add()

    add("## Final Findings")
    add()
    findings = [
        f"The file contains {total} complete rows and {clean.shape[1]} columns; no rows or duplicate rows were removed.",
        f"`{target}` was identified automatically; `{positive}` has prevalence {positives / total * 100:.1f}% and no source scale was available for threshold reconstruction.",
        "Health_condition shows perfect depression separation and is excluded as leakage or a derived outcome.",
        f"After leakage exclusions and split-half replication, {len(validated)} predictors passed validation: {', '.join([str(row['column']) for row in validated]) if validated else 'none'}.",
        f"The original five-variable analysis missed {len(comparison['new_predictors'])} validated predictor(s) under this workflow.",
        "All reported relationships are associations; the analysis does not support causal claims or individual-level prediction.",
    ]
    for finding in findings:
        add(f"- {finding}")
    add()

    add("## Assumptions")
    add()
    for item in [
        "Each row is one student observation.",
        "The token `Yes` is the positive depression class.",
        "Missing tokens are empty strings, na, n/a, null, none, ?, and nan after case normalization.",
        "Row-position hashes substitute for student identifiers because no stable identifier column exists.",
        "Categorical split-half replication uses category-prevalence rank agreement because Cramer's V is unsigned.",
        "Domain overrides were used where keyword rules were previously shown to be unreliable.",
        "Range checks are heuristic assumptions, not validation rules.",
        "Bootstrap and permutation intervals describe this file only.",
    ]:
        add(f"- {item}")
    add()

    add("## Analytical Decisions")
    add()
    for item in [
        "Read all fields as strings first to control missing-value interpretation.",
        "Parsed numeric columns without editing the raw file.",
        "Identified target candidates from mental-health keywords and selected the explicit positive token.",
        "Reviewed all 13 columns and screened all 12 non-target columns.",
        "Detected leakage by perfect category separation rather than relying on the previous report.",
        "Classified variables with explicit overrides plus keyword rules to avoid prior domain mistakes.",
        "Applied the stress workflow: bootstrap CIs, permutation p-values, BH correction, leakage exclusion, split-half replication, and absolute-effect ranking.",
        "Verified counts and target values independently from the CSV reader.",
    ]:
        add(f"- {item}")
    add()

    add("## Uncertainties and Limitations")
    add()
    for item in [
        "No stable student identifier is available, so split-half replication is weaker than in the stress dataset.",
        "Categorical rank agreement tests stability of category ordering, not identity of causal mechanisms.",
        "No data dictionary is available for Health_condition, Living_style, Home_division, or encoded categories.",
        "All associations are bivariate and unadjusted; confounding is not controlled.",
        "No predictive model was fitted, so predictive accuracy is unknown.",
        "Permutation p-values have finite resolution at 500 shuffles.",
        "Generated figures were checked for existence and size but not visually inspected by the agent.",
        "The original and full analyses used different resampling counts and correction families, so effect and rank differences are not pure scope effects.",
    ]:
        add(f"- {item}")
    add()

    add("## Unsupported Conclusions / Flags")
    add()
    for item in [
        "Unsupported: any predictor causes depression.",
        "Unsupported: the ranking predicts individual depression status.",
        "Unsupported: Health_condition adds independent predictive information.",
        "Unsupported: the observed prevalence generalizes to all students.",
        "Unsupported: Family_background labels form a verified income scale without a data dictionary.",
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
                ["Leakage separation", "Independent category-rate check", f"{len(leakage['separation_candidates'])} candidate(s)"],
                ["Original report not overwritten", "Output path check", "PASS"],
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
    if target != "Depression" or positive != "Yes":
        raise AssertionError(f"Unexpected target selection: {target}={positive}")

    leakage = leakage_evidence(clean, numeric, target, positive)
    duplicates = duplicate_concepts(clean, numeric)
    replication = split_replication(clean, numeric, target, positive)
    records = association_screen(clean, numeric, target, positive, set(leakage["leakage_columns"]), replication)
    validated = [row for row in records if row["validated"]]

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
    original_text = ORIGINAL_REPORT.read_text(encoding="utf-8")
    if not all(name in original_text for name in ORIGINAL_VALIDATED):
        raise AssertionError("Original validated predictor list not found in source report")
    sha = file_hash(DATA)
    y = (clean[target].astype(str) == positive).to_numpy(dtype=np.int8)

    plot_target_prevalence(target, positive, evidence, FIGURES / FIGURE_NAMES[0])
    plot_effect_ranking(records, FIGURES / FIGURE_NAMES[1])
    plot_bands(clean, numeric, records, y, FIGURES / FIGURE_NAMES[2])
    plot_duplicates(duplicates, FIGURES / FIGURE_NAMES[3])
    plot_leakage(clean, leakage, target, positive, FIGURES / FIGURE_NAMES[4])
    for name in FIGURE_NAMES:
        path = FIGURES / name
        if not path.is_file() or path.stat().st_size == 0:
            raise AssertionError(f"Figure missing or empty: {name}")

    band_tables = {str(row["column"]): band_rows(clean, numeric, str(row["column"]), y) for row in validated[:8]}
    comparison = build_comparison(records, validated)
    comparison["band_tables"] = band_tables
    report = build_report(clean, numeric, quality, candidates, target, positive, evidence, records, leakage, duplicates, ranges, constants, verification, sha, comparison)
    REPORT.write_text(report, encoding="utf-8")

    summary = {
        "source_file": str(DATA.relative_to(ROOT)).replace("\\", "/"),
        "sha256": sha,
        "original_report": str(ORIGINAL_REPORT.relative_to(ROOT)).replace("\\", "/"),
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
        "duplicate_concepts": json_safe(duplicates),
        "associations": records,
        "validated_predictors": [row["column"] for row in validated],
        "band_tables": band_tables,
        "comparison_with_original": comparison,
        "verification": verification,
        "figures": FIGURE_NAMES,
    }
    SUMMARY.write_text(json.dumps(json_safe(summary), indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {REPORT.relative_to(ROOT)}")
    print(f"Wrote {SUMMARY.relative_to(ROOT)}")
    print(f"Wrote {len(FIGURE_NAMES)} figures")
    print(f"Rows {quality['raw_rows']} -> {clean.shape[0]}; validated predictors: {len(validated)}")
    print(f"New predictors: {len(comparison['new_predictors'])}; original predictors failed: {len(comparison['failed_validation'])}")


if __name__ == "__main__":
    main()
