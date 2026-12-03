"""
07_multivariable_logistic.py
Purpose : Multivariable logistic regression (statsmodels Logit, MLE) for both
          datasets, plus pre-declared sensitivity fits.
          - depression : main model + sensitivity excluding flagged rows
          - stress     : main (class 2 vs 0+1) + sensitivity (1+2 vs 0)
          - a standardised (z-scored continuous) refit is produced for the
            bivariate-vs-adjusted comparison, so both sides are per 1 SD.
Inputs  : results/rerun_deepseek_agent/01_depression_clean.csv
          results/rerun_deepseek_agent/02_stress_clean.csv
Outputs : 07_logit_depression.csv, 07_logit_depression_std.csv
          07_logit_stress_main.csv, 07_logit_stress_main_std.csv
          07_logit_stress_sens.csv, 07_model_fit.txt
Seed    : 42
"""
import re
import warnings
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy.special import expit
from scipy.stats import rankdata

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


def auc_score(y, prob):
    y = np.asarray(y).astype(int)
    r = rankdata(prob)
    n1 = int(y.sum())
    n0 = len(y) - n1
    return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def pretty(term):
    if term == "Intercept":
        return term
    m = re.match(r"C\((\w+), Treatment\(reference=(.*?)\)\)\[T\.(.*)\]", term)
    if m:
        ref = m.group(2).strip("'\"")
        return f"{m.group(1)}: {m.group(3)} vs {ref}"
    return term


def fit(df, formula, label):
    m = smf.logit(formula, data=df).fit(disp=0, maxiter=200)
    ci = m.conf_int()
    rows = []
    for t in m.params.index:
        rows.append({
            "model": label, "term": pretty(t), "raw_term": t,
            "beta": float(m.params[t]), "se": float(m.bse[t]),
            "OR": float(np.exp(m.params[t])),
            "OR_lo": float(np.exp(ci.loc[t, 0])), "OR_hi": float(np.exp(ci.loc[t, 1])),
            "p": float(m.pvalues[t]), "n": int(m.nobs),
        })
    out = pd.DataFrame(rows)
    y = np.asarray(m.model.endog)
    prob = m.predict()
    fitstats = {
        "model": label, "n": int(m.nobs), "events": int(y.sum()),
        "pseudo_R2": float(m.prsquared), "llr_p": float(m.llr_pvalue),
        "AIC": float(m.aic), "AUC": auc_score(y, prob),
        "converged": bool(m.mle_retvals["converged"]),
    }
    return out, fitstats, m


def zscore(df, cols):
    d = df.copy()
    for c in cols:
        d[c] = (d[c] - d[c].mean()) / d[c].std(ddof=0)
    return d


dep = pd.read_csv(f"{OUT}/01_depression_clean.csv", encoding="utf-8-sig")
st = pd.read_csv(f"{OUT}/02_stress_clean.csv", encoding="utf-8-sig")
dep["y"] = (dep["Depression"] == "Yes").astype(int)
st["y_main"] = (st["stress_level_3class"] == 2).astype(int)
st["y_sens"] = (st["stress_level_3class"] >= 1).astype(int)

# ---------------- depression ----------------
DEP_NUM = ["Age", "Current_semester", "CGPA", "Cost_without_study"]
DEP_FORM = (
    "y ~ Gender + Age + C(Family_background, Treatment(reference='Middle class')) + "
    "C(Relationship_status, Treatment(reference='Single')) + "
    "C(Marital_status, Treatment(reference='Unmarried')) + "
    "C(Living_style, Treatment(reference='Family')) + Current_semester + CGPA + "
    "friend_circle + Cost_without_study + "
    "C(Home_division, Treatment(reference='Dhaka'))"
)

hdr("A. DEPRESSION: MAIN MODEL")
d_main, d_fit, d_model = fit(dep, DEP_FORM, "depression_main")
p(d_main[["term", "OR", "OR_lo", "OR_hi", "p"]].to_string(index=False))
p()
p(d_fit)
p(f"note: Health_condition excluded before fitting (perfect separation, 03/04).")

hdr("B. DEPRESSION: STANDARDISED REFIT (continuous predictors z-scored)")
dep_z = zscore(dep, DEP_NUM)
d_std, d_fit_std, _ = fit(dep_z, DEP_FORM, "depression_std")
p(d_std[d_std["term"].isin(DEP_NUM)][["term", "OR", "OR_lo", "OR_hi", "p"]].to_string(index=False))

hdr("C. DEPRESSION: SENSITIVITY, EXCLUDING FLAGGED CONTRADICTION/IMPOSSIBLE ROWS")
mask = (dep["flag_contradiction"] == 1) | (dep["flag_impossible"] == 1)
p(f"rows excluded: {int(mask.sum())} ; remaining n = {int((~mask).sum())}")
d_sens, d_fit_sens, _ = fit(dep[~mask], DEP_FORM, "depression_sensitivity")
p(d_sens[["term", "OR", "OR_lo", "OR_hi", "p"]].to_string(index=False))
p()
p(d_fit_sens)

hdr("D. STRESS: MAIN MODEL (class 2 vs 0+1)")
ST_FORM = (
    "y_main ~ age + C(gender_encoded, Treatment(reference=0)) + "
    "C(socioeconomic_deprivation_index, Treatment(reference=2.0)) + "
    "C(longest_inactivity_gap_days, Treatment(reference=4)) + "
    "international_student + first_generation + scholarship_holder + tuition_up_to_date + "
    "admission_grade + prior_qualification_grade + gpa_score_avg + pass_rate + "
    "study_hours_per_week + study_load + attendance_rate + missed_submissions_count + "
    "sleep_hours_per_day + final_score_pct + gpa_score_trend + lms_engagement_score"
)
s_main, s_fit, s_model = fit(st, ST_FORM, "stress_main")
p(s_main[["term", "OR", "OR_lo", "OR_hi", "p"]].to_string(index=False))
p()
p(s_fit)
p("note: lms_active_days_ratio dropped (r=0.99999 with lms_engagement_score) and "
  "first_assessment_score dropped (VIF 10.1, r=0.949 with protected gpa_score_avg).")

hdr("E. STRESS: STANDARDISED REFIT")
ST_NUM = ["age", "admission_grade", "prior_qualification_grade", "gpa_score_avg",
          "pass_rate", "study_hours_per_week", "study_load", "attendance_rate",
          "missed_submissions_count", "sleep_hours_per_day", "final_score_pct",
          "gpa_score_trend", "lms_engagement_score"]
st_z = zscore(st, ST_NUM)
s_std, s_fit_std, _ = fit(st_z, ST_FORM, "stress_std")
p(s_std[s_std["term"].isin(ST_NUM)][["term", "OR", "OR_lo", "OR_hi", "p"]].to_string(index=False))

hdr("F. STRESS: SENSITIVITY (1+2 vs class 0)")
st_s = st.copy()
ST_FORM_S = ST_FORM.replace("y_main", "y_sens")
s_sens, s_fit_sens, _ = fit(st_s, ST_FORM_S, "stress_sens")
p(s_sens[["term", "OR", "OR_lo", "OR_hi", "p"]].to_string(index=False))
p()
p(s_fit_sens)

hdr("F2. STRESS SENSITIVITY: EXCLUDE 2 ROWS WITH admission_grade < 10")
st_ok = st[st["admission_grade"] >= 10]
p(f"rows excluded: {len(st)-len(st_ok)} ; remaining n = {len(st_ok)}")
s_f2, s_f2_fit, m_f2 = fit(st_ok, ST_FORM, "stress_drop_lowgrade")
for t in ["gpa_score_avg", "final_score_pct", "sleep_hours_per_day", "study_hours_per_week",
          "first_generation", "C(socioeconomic_deprivation_index, Treatment(reference=2.0))[T.8.5]"]:
    p(f"  {t}: OR={np.exp(m_f2.params[t]):.5f} p={m_f2.pvalues[t]:.3g}")
p()
p(s_f2_fit)

hdr("G. MODEL FIT SUMMARY")
fits = pd.DataFrame([d_fit, d_fit_sens, s_fit, s_fit_sens])
p(fits.to_string(index=False))
fits.to_csv(f"{OUT}/07_model_fit.csv", index=False)

d_main.to_csv(f"{OUT}/07_logit_depression.csv", index=False)
d_std.to_csv(f"{OUT}/07_logit_depression_std.csv", index=False)
s_main.to_csv(f"{OUT}/07_logit_stress_main.csv", index=False)
s_std.to_csv(f"{OUT}/07_logit_stress_main_std.csv", index=False)
s_sens.to_csv(f"{OUT}/07_logit_stress_sens.csv", index=False)

with open(f"{OUT}/07_model_fit.txt", "w") as f:
    f.write("\n".join(lines) + "\n")
print("wrote 07 outputs")
