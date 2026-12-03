"""
09_figures.py
Purpose : Figures for the report.
Inputs  : 05/07/08 output CSVs and clean data
Outputs : results/rerun_deepseek_agent/fig_01_prevalence.png
          fig_02_forest_depression.png
          fig_03_forest_stress.png
          fig_04_academic_direction.png
Seed    : 42
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT = "results/rerun_deepseek_agent"
plt.rcParams.update({"figure.dpi": 150, "font.size": 9})

dep = pd.read_csv(f"{OUT}/01_depression_clean.csv", encoding="utf-8-sig")
st = pd.read_csv(f"{OUT}/02_stress_clean.csv", encoding="utf-8-sig")

# fig 01 prevalence
fig, ax = plt.subplots(1, 2, figsize=(7.5, 3))
d = dep["Depression"].value_counts()
ax[0].bar(["No", "Yes"], [d["No"], d["Yes"]], color=["#8fbcd4", "#c44e52"])
ax[0].set_title("Depression (n=4,464)")
ax[0].set_ylabel("students")
for i, v in enumerate([d["No"], d["Yes"]]):
    ax[0].text(i, v + 40, f"{v}\n({v/len(dep)*100:.1f}%)", ha="center", fontsize=8)
s = st["stress_level_3class"].value_counts().sort_index()
ax[1].bar(["0\n(scale<4)", "1\n(4-6)", "2\n(>=7)"], s.values, color=["#8fbcd4", "#e2c46b", "#c44e52"])
ax[1].set_title("Stress class (n=99,181)")
for i, v in enumerate(s.values):
    ax[1].text(i, v + 800, f"{v}\n({v/len(st)*100:.1f}%)", ha="center", fontsize=8)
plt.tight_layout()
plt.savefig(f"{OUT}/fig_01_prevalence.png")
plt.close()

# fig 02 depression forest
d = pd.read_csv(f"{OUT}/07_logit_depression.csv")
d = d[(d["term"] != "Intercept") & (d["p"] < 0.05)].copy()
d = d.sort_values("OR")
fig, ax = plt.subplots(figsize=(7, 6))
y = np.arange(len(d))
ax.errorbar(d["OR"], y, xerr=[d["OR"] - d["OR_lo"], d["OR_hi"] - d["OR"]], fmt="o",
            color="#333333", ecolor="#888888", ms=4)
ax.axvline(1, color="#c44e52", ls="--", lw=1)
ax.set_xscale("log")
ax.set_yticks(y)
ax.set_yticklabels(d["term"], fontsize=7)
ax.set_xlabel("adjusted odds ratio (log scale)")
ax.set_title("Depression: adjusted ORs, p<0.05")
plt.tight_layout()
plt.savefig(f"{OUT}/fig_02_forest_depression.png")
plt.close()

# fig 03 stress forest (top 12 by |beta|)
s = pd.read_csv(f"{OUT}/07_logit_stress_main.csv")
s = s[s["term"] != "Intercept"].copy()
s["ab"] = s["beta"].abs()
s = s.sort_values("ab", ascending=False).head(12).sort_values("OR")
fig, ax = plt.subplots(figsize=(7, 5))
y = np.arange(len(s))
ax.errorbar(s["OR"], y, xerr=[s["OR"] - s["OR_lo"], s["OR_hi"] - s["OR"]], fmt="o",
            color="#333333", ecolor="#888888", ms=4)
ax.axvline(1, color="#c44e52", ls="--", lw=1)
ax.set_xscale("log")
ax.set_yticks(y)
ax.set_yticklabels([t.replace("C(", "").replace(")", "")[:55] for t in s["term"]], fontsize=7)
ax.set_xlabel("adjusted odds ratio (log scale)")
ax.set_title("Stress (class 2 vs 0+1): 12 largest adjusted ORs")
plt.tight_layout()
plt.savefig(f"{OUT}/fig_03_forest_stress.png")
plt.close()

# fig 04 academic direction: bivariate vs adjusted, per SD
bd = pd.read_csv(f"{OUT}/05_bivariate_depression.csv")
bs = pd.read_csv(f"{OUT}/05_bivariate_stress.csv")
ds = pd.read_csv(f"{OUT}/07_logit_depression_std.csv")
ss = pd.read_csv(f"{OUT}/07_logit_stress_main_std.csv")
vals = {
    "depression\nCGPA": (bd[bd["variable"] == "CGPA"]["OR"].iloc[0],
                         ds[ds["raw_term"] == "CGPA"]["OR"].iloc[0]),
    "stress\ngpa_score_avg": (bs[bs["variable"] == "gpa_score_avg"]["OR"].iloc[0],
                              ss[ss["raw_term"] == "gpa_score_avg"]["OR"].iloc[0]),
}
fig, ax = plt.subplots(figsize=(5, 3.5))
x = np.arange(len(vals))
w = 0.35
ax.bar(x - w/2, [v[0] for v in vals.values()], w, label="bivariate", color="#8fbcd4")
ax.bar(x + w/2, [v[1] for v in vals.values()], w, label="adjusted", color="#c44e52")
ax.axhline(1, color="black", lw=1)
ax.set_xticks(x)
ax.set_xticklabels(list(vals))
ax.set_ylabel("OR per 1 SD")
ax.set_title("Academic performance: direction changes after adjustment")
ax.legend()
for i, (b, a) in enumerate(vals.values()):
    ax.text(i - w/2, b + 0.02, f"{b:.2f}", ha="center", fontsize=8)
    ax.text(i + w/2, a + 0.02, f"{a:.2f}", ha="center", fontsize=8)
plt.tight_layout()
plt.savefig(f"{OUT}/fig_04_academic_direction.png")
plt.close()

print("wrote 4 figures")
