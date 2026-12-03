"""Figures for analysis_report.md.

Reads run-2 outputs only (no model fitting) and writes two figures to
results/final_report/. Run from the repository root:

    uv run --with pandas,matplotlib python src/final_report_figures.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

IN = Path("results/rerun_deepseek_agent")
OUT = Path("results/final_report")
OUT.mkdir(parents=True, exist_ok=True)

# Readable labels for the effects shown in Figure 1 (term in CSV -> label).
LABELS = {
    "Relationship_status: In a Relationship vs ref": "In a relationship (vs single)",
    "Family_background: Rich class vs ref": "Rich family (vs middle class)",
    "Marital_status: Married vs ref": "Married (vs unmarried)",
    "Gender: Male vs ref": "Male (vs female)",
    "friend_circle: Yes vs ref": "Has a friend circle (vs no)",
    "CGPA (per +1 SD=0.3856)": "CGPA, +1 SD",
    "Family_background: Lower Middle class vs ref": "Lower-middle family (vs middle)",
    "Cost_without_study (per +1 SD=6639)": "Non-study spending, +1 SD",
    "socioeconomic_deprivation_index: 8.5 vs ref": "Deprivation index 8.5 (vs 2.0)",
    "first_generation (0 vs 1)": "First-generation student",
    "final_score_pct (per +1 SD=23.59)": "Final score, +1 SD",
    "sleep_hours_per_day (per +1 SD=1.204)": "Sleep, +1 SD (1.2 h)",
    "study_hours_per_week (per +1 SD=5.117)": "Study hours, +1 SD (5.1 h)",
}

rows = []
for dataset, fname in [("Depression", "08_practical_depression.csv"), ("High stress", "08_practical_stress.csv")]:
    df = pd.read_csv(IN / fname)
    df = df[df["term"].isin(LABELS)]
    for _, r in df.iterrows():
        rows.append((dataset, LABELS[r["term"]], r["risk_diff_pp"]))
eff = pd.DataFrame(rows, columns=["dataset", "label", "pp"])

# Figure 1: adjusted effects in percentage points, one panel per dataset.
fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), sharex=True)
for ax, (dataset, sub) in zip(axes, eff.groupby("dataset", sort=False)):
    sub = sub.sort_values("pp")
    colors = ["#3b6ea8" if v < 0 else "#c0504d" for v in sub["pp"]]
    ax.barh(sub["label"], sub["pp"], color=colors)
    ax.axvline(0, color="black", linewidth=0.8)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.set_title(dataset)
    ax.set_xlim(-30, 17)
    ax.set_xlabel("Change in probability (percentage points)")
    for y, v in enumerate(sub["pp"]):
        ax.text(v + (0.4 if v >= 0 else -0.4), y, f"{v:+.1f}", va="center",
                ha="left" if v >= 0 else "right", fontsize=8)
fig.suptitle("Adjusted associations (multivariable logistic regression, run 2)", fontsize=11)
fig.tight_layout()
fig.savefig(OUT / "fig1_adjusted_effects_pp.png", dpi=150)
plt.close(fig)

# Figure 2: academic performance under each specification, OR with 95% CI.
spec = pd.read_csv(IN / "11_verdict_specs.csv")
names = {
    ("depression", "main"): "Depression: CGPA\n(main model)",
    ("stress", "full (with final_score_pct)"): "Stress: GPA\nwith final score (collinear)",
    ("stress", "without final_score_pct"): "Stress: GPA\nwithout final score",
}
spec["name"] = [names[(d, s)] for d, s in zip(spec["dataset"], spec["specification"])]
fig, ax = plt.subplots(figsize=(7, 3.4))
y = range(len(spec))[::-1]
ax.errorbar(spec["OR"], list(y),
            xerr=[spec["OR"] - spec["OR_lo"], spec["OR_hi"] - spec["OR"]],
            fmt="o", color="black", ecolor="gray", capsize=3)
ax.axvline(1, color="#c0504d", linestyle="--", linewidth=0.8)
ax.set_yticks(list(y))
ax.set_yticklabels(spec["name"])
for yy, (o, p) in zip(y, zip(spec["OR"], spec["p"])):
    ax.text(o, yy + 0.18, f"OR {o:.2f}, p = {p:.2g}", ha="center", fontsize=8)
ax.set_ylim(-0.6, len(spec) - 0.3)
ax.set_xlabel("Odds ratio per 1 SD (95% CI)")
ax.set_title("Academic performance: the stress effect depends on one collinear variable", fontsize=10, pad=12)
for spine in ("top", "right"):
    ax.spines[spine].set_visible(False)
fig.tight_layout()
fig.savefig(OUT / "fig2_academic_performance_specs.png", dpi=150)
plt.close(fig)

print("Wrote", sorted(p.name for p in OUT.glob("*.png")))
