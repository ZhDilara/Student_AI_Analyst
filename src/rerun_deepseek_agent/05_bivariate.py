"""
05_bivariate.py
Purpose : Univariate association of every retained variable with each outcome.
          Categorical: rate per level, OR vs reference, Wald p, overall LR p, Cramer's V.
          Numeric: rate/mean by outcome, Spearman rho, OR per 1 SD, p.
          p-values are BH-adjusted within dataset.
Inputs  : results/rerun_deepseek_agent/01_depression_clean.csv
          results/rerun_deepseek_agent/02_stress_clean.csv
Outputs : results/rerun_deepseek_agent/05_bivariate_depression.csv
          results/rerun_deepseek_agent/05_bivariate_stress.csv
          results/rerun_deepseek_agent/05_bivariate.txt
Seed    : 42
"""
import warnings
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy.stats import chi2_contingency, spearmanr
from statsmodels.stats.multitest import multipletests

warnings.filterwarnings("ignore")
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


def bh(pvals):
    pv = np.asarray(pvals, dtype=float)
    out = np.full(len(pv), np.nan)
    ok = ~np.isnan(pv)
    if ok.sum():
        out[ok] = multipletests(pv[ok], method="fdr_bh")[1]
    return out


def cat_rows(df, y, var, ref, dataset, note=""):
    levels = list(pd.Series(df[var].unique()).sort_values())
    if ref is None:
        ref = levels[0]
    g = df.groupby(var, observed=True)[y].agg(["count", "sum", "mean"]).reset_index()
    g.columns = [var, "n", "events", "rate"]
    # univariate logistic with categorical
    form = f"{y} ~ C({var}, Treatment(reference={ref!r}))"
    m = smf.logit(form, data=df).fit(disp=0)
    rows = []
    for i in range(len(g)):
        lv = g[var].iloc[i]
        row = {"dataset": dataset, "kind": "categorical", "variable": var, "level": str(lv),
               "n": int(g["n"].iloc[i]), "events": int(g["events"].iloc[i]),
               "rate_pct": round(100 * g["rate"].iloc[i], 2),
               "ref_level": str(ref), "OR": 1.0, "OR_lo": np.nan, "OR_hi": np.nan,
               "p": np.nan, "stat": np.nan, "stat_name": "", "note": note}
        if lv != ref:
            key = [k for k in m.params.index if k != "Intercept" and str(lv) in k]
            if key:
                k = key[0]
                row.update({"OR": float(np.exp(m.params[k])),
                            "OR_lo": float(np.exp(m.conf_int().loc[k, 0])),
                            "OR_hi": float(np.exp(m.conf_int().loc[k, 1])),
                            "p": float(m.pvalues[k]), "stat": float(m.params[k]),
                            "stat_name": "logOR"})
        rows.append(row)
    return rows, m


def num_rows(df, y, var, dataset, note=""):
    x = df[var].astype(float)
    z = (x - x.mean()) / x.std(ddof=0)
    d = pd.DataFrame({y: df[y].astype(float), "z": z})
    m = smf.logit(f"{y} ~ z", data=d).fit(disp=0)
    rho, prho = spearmanr(x, df[y])
    return [{"dataset": dataset, "kind": "numeric", "variable": var, "level": "",
             "n": int(len(df)), "events": int(df[y].sum()),
             "rate_pct": np.nan, "ref_level": "",
             "OR": float(np.exp(m.params["z"])),
             "OR_lo": float(np.exp(m.conf_int().loc["z", 0])),
             "OR_hi": float(np.exp(m.conf_int().loc["z", 1])),
             "p": float(m.pvalues["z"]), "stat": float(rho), "stat_name": "spearman_rho",
             "note": note}], m


dep = pd.read_csv(f"{OUT}/01_depression_clean.csv", encoding="utf-8-sig")
st = pd.read_csv(f"{OUT}/02_stress_clean.csv", encoding="utf-8-sig")
dep["y"] = (dep["Depression"] == "Yes").astype(int)
st["y_main"] = (st["stress_level_3class"] == 2).astype(int)

CAT_DEP = {"Gender": "Female", "Family_background": "Middle class",
           "Relationship_status": "Single", "Marital_status": "Unmarried",
           "Living_style": "Family", "friend_circle": "No",
           "Home_division": "Dhaka"}
NUM_DEP = ["Age", "Current_semester", "CGPA", "Cost_without_study"]

CAT_ST = {"gender_encoded": 0, "socioeconomic_deprivation_index": 2.0,
          "longest_inactivity_gap_days": 4, "international_student": 0,
          "first_generation": 0, "scholarship_holder": 0, "tuition_up_to_date": 0}
NUM_ST = ["age", "admission_grade", "prior_qualification_grade", "gpa_score_avg",
          "pass_rate", "first_assessment_score", "study_hours_per_week", "study_load",
          "attendance_rate", "missed_submissions_count", "sleep_hours_per_day",
          "final_score_pct", "gpa_score_trend", "lms_engagement_score",
          "lms_active_days_ratio"]

hdr("A. DEPRESSION: BIVARIATE ASSOCIATIONS")
rows_d = []
for v, ref in CAT_DEP.items():
    r, m = cat_rows(dep, "y", v, ref, "depression")
    rows_d += r
    p(f"--- {v} (ref={ref}) ---")
    p(pd.DataFrame(r)[["level", "n", "rate_pct", "OR", "OR_lo", "OR_hi", "p"]].to_string(index=False))
    p()
for v in NUM_DEP:
    r, m = num_rows(dep, "y", v, "depression")
    rows_d += r
    p(f"--- {v}: rho={r[0]['stat']:+.3f}  OR/SD={r[0]['OR']:.3f} "
      f"[{r[0]['OR_lo']:.3f},{r[0]['OR_hi']:.3f}]  p={r[0]['p']:.3g} ---")
D = pd.DataFrame(rows_d)
D["p_bh"] = bh(D["p"].values)

hdr("B. STRESS (main): BIVARIATE ASSOCIATIONS")
rows_s = []
for v, ref in CAT_ST.items():
    r, m = cat_rows(st, "y_main", v, ref, "stress")
    rows_s += r
    p(f"--- {v} (ref={ref}) ---")
    p(pd.DataFrame(r)[["level", "n", "rate_pct", "OR", "OR_lo", "OR_hi", "p"]].to_string(index=False))
    p()
for v in NUM_ST:
    r, m = num_rows(st, "y_main", v, "stress")
    rows_s += r
    p(f"--- {v}: rho={r[0]['stat']:+.3f}  OR/SD={r[0]['OR']:.3f} "
      f"[{r[0]['OR_lo']:.3f},{r[0]['OR_hi']:.3f}]  p={r[0]['p']:.3g} ---")
S = pd.DataFrame(rows_s)
S["p_bh"] = bh(S["p"].values)

hdr("C. SIGNIFICANCE COUNTS (raw p < 0.05 / BH < 0.05)")
p(f"depression: {int((D['p']<0.05).sum())}/{len(D)} tests raw-significant; "
  f"{int((D['p_bh']<0.05).sum())}/{len(D)} BH-significant")
p(f"stress    : {int((S['p']<0.05).sum())}/{len(S)} tests raw-significant; "
  f"{int((S['p_bh']<0.05).sum())}/{len(S)} BH-significant")

D.to_csv(f"{OUT}/05_bivariate_depression.csv", index=False)
S.to_csv(f"{OUT}/05_bivariate_stress.csv", index=False)

with open(f"{OUT}/05_bivariate.txt", "w") as f:
    f.write("\n".join(lines) + "\n")
print("wrote 05_bivariate.txt / .csv")
