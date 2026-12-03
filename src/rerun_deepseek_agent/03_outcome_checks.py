"""
03_outcome_checks.py
Purpose : Verify outcome definitions, class balance, and candidate leakage
          fields before any modelling.
Inputs  : results/rerun_deepseek_agent/01_depression_clean.csv
          results/rerun_deepseek_agent/02_stress_clean.csv
          (derived from data/raw/*.csv, never modified)
Outputs : results/rerun_deepseek_agent/03_outcome_checks.txt
Seed    : 42
"""
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency, rankdata

rng = np.random.default_rng(42)
OUT = "results/rerun_deepseek_agent"
lines = []


def p(s=""):
    s = str(s)
    print(s)
    lines.append(s)


def hdr(t):
    p()
    p("=" * 78)
    p(t)
    p("=" * 78)


def auc_score(y, x):
    y = np.asarray(y).astype(int)
    x = np.asarray(x, dtype=float)
    r = rankdata(x)
    n1 = int(y.sum())
    n0 = len(y) - n1
    return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def cramers_v(a, b):
    ct = pd.crosstab(a, b)
    chi2 = chi2_contingency(ct, correction=False)[0]
    n = ct.values.sum()
    return np.sqrt(chi2 / (n * (min(ct.shape) - 1)))


dep = pd.read_csv(f"{OUT}/01_depression_clean.csv", encoding="utf-8-sig")
st = pd.read_csv(f"{OUT}/02_stress_clean.csv", encoding="utf-8-sig")

hdr("A. DEPRESSION OUTCOME")
dep["y"] = (dep["Depression"] == "Yes").astype(int)
n1, n0 = int(dep["y"].sum()), int((1 - dep["y"]).sum())
p(f"n = {len(dep)}  positive (Yes) = {n1}  negative (No) = {n0}")
p(f"prevalence = {n1/len(dep)*100:.2f}%")
p("justification: 'Depression' is the only mental-health outcome column in the file; "
  "binary Yes/No, no competing target.")
p()
p("Health_condition x Depression (counts):")
p(pd.crosstab(dep["Health_condition"], dep["Depression"], margins=True).to_string())
p()
p("Health_condition row-% with Depression = Yes:")
p(pd.crosstab(dep["Health_condition"], dep["Depression"], normalize="index").round(3).to_string())

hdr("B. STRESS OUTCOME")
st["y_main"] = (st["stress_level_3class"] == 2).astype(int)   # 2 vs 0+1
st["y_sens"] = (st["stress_level_3class"] >= 1).astype(int)   # 1+2 vs 0
p("stress_level_3class counts:")
p(st["stress_level_3class"].value_counts().sort_index().to_string())
p()
p(f"MAIN  : class 2 vs {{0,1}}  -> positive = {int(st['y_main'].sum())} "
  f"({st['y_main'].mean()*100:.2f}%)")
p(f"SENS  : {{1,2}} vs class 0  -> positive = {int(st['y_sens'].sum())} "
  f"({st['y_sens'].mean()*100:.2f}%)")
p()
p("treatment of stress_level_3class: it is NOT used as a 3-level nominal outcome. "
  "The main analysis collapses it to a binary contrast (class 2 vs 0+1) because the "
  "hypothesis is about high distress; the sensitivity analysis collapses the other way "
  "(1+2 vs 0) to test whether results depend on the cut point.")
p()
p("stress_level_3class x stress_level_scale (check of data-derived bins):")
p(pd.crosstab(st["stress_level_scale"], st["stress_level_3class"], margins=True).to_string())

hdr("C. LEAKAGE CANDIDATES: stress-level scores")
for c in ["stress_level_scale", "anxiety_score", "depression_score", "burnout_score"]:
    p(f"{c:22s} corr with stress_level_scale (pearson) = "
      f"{np.corrcoef(st[c], st['stress_level_scale'])[0,1]:.6f}  "
      f"exact_linear={(np.polyfit(st['stress_level_scale'], st[c], 1))[0]:.4f}*scale+"
      f"{(np.polyfit(st['stress_level_scale'], st[c], 1))[1]:.4f}")
p()
p("anxiety_score identical to stress_level_scale: "
  f"{bool(st['anxiety_score'].equals(st['stress_level_scale']))}")
p("AUC of each score for MAIN outcome:")
for c in ["stress_level_scale", "anxiety_score", "depression_score", "burnout_score"]:
    a = auc_score(st["y_main"], st[c])
    p(f"  {c:22s} AUC={max(a,1-a):.6f}  (direction {'+' if a>0.5 else '-'})")

hdr("D. LEAKAGE CANDIDATES: derived labels")
p("at_risk x stress_level_3class row-%:")
p(pd.crosstab(st["at_risk"], st["stress_level_3class"], normalize="index").round(3).to_string())
for c in ["at_risk", "needs_help_score"]:
    a = auc_score(st["y_main"], st[c])
    p(f"AUC {c:18s} for MAIN outcome = {max(a,1-a):.4f}")
p()
p("needs_help_band x stress_level_3class row-%:")
p(pd.crosstab(st["needs_help_band"], st["stress_level_3class"], normalize="index").round(3).to_string())
p()
p("is at_risk a deterministic function of needs_help_score?")
for band in ["Green", "Amber", "Red"]:
    sub = st[st["needs_help_band"] == band]
    p(f"  band={band:6s} n={len(sub):6d} at_risk rate={sub['at_risk'].mean():.3f}")
p("  -> if rates are strictly 0/1 within band, at_risk is a band-based label; "
  "mixed rates mean it is not a simple band transform.")
p()
p("needs_help_score distribution by outcome (main):")
p(st.groupby("y_main")["needs_help_score"].describe()[["mean", "std", "min", "50%", "max"]].to_string())

hdr("E. ACADEMIC / LMS SCREEN (potential target proxies)")
for c in ["gpa_score_avg", "gpa_score_trend", "final_score_pct", "first_assessment_score",
          "pass_rate", "attendance_rate", "lms_engagement_score", "lms_active_days_ratio",
          "study_hours_per_week", "study_load", "missed_submissions_count",
          "sleep_hours_per_day"]:
    a = auc_score(st["y_main"], st[c])
    r = np.corrcoef(st[c], st["stress_level_scale"])[0, 1]
    p(f"{c:26s} AUC={max(a,1-a):.4f}  r(scale)={r:+.4f}")

hdr("F. DEPRESSION leakage candidate: Health_condition")
a = auc_score(dep["y"], pd.factorize(dep["Health_condition"])[0])
p(f"Health_condition ordinal-coded AUC = {max(a,1-a):.4f}")
ct = pd.crosstab(dep["Health_condition"], dep["y"], normalize="index")
p(ct.round(3).to_string())
p(f"min category rate = {ct[1].min():.3f}  max category rate = {ct[1].max():.3f}")
p("perfect separation (0% and 100% categories) = "
  f"{bool(ct[1].min() == 0 and ct[1].max() == 1)}")

hdr("G. CLASS COUNTS RECAP (for downstream scripts)")
p(f"depression rows={len(dep)} events={n1} non_events={n0}")
p(f"stress rows={len(st)} main_events={int(st['y_main'].sum())} "
  f"sens_events={int(st['y_sens'].sum())}")

with open(f"{OUT}/03_outcome_checks.txt", "w") as f:
    f.write("\n".join(lines) + "\n")
print("\nwrote 03_outcome_checks.txt")
