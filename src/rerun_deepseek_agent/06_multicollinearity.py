"""
06_multicollinearity.py
Purpose : Correlation matrix and VIF for the candidate predictor sets, with an
          explicit, pre-declared drop rule.
          Rule: while max VIF > 10, drop the non-protected variable with the
          highest VIF; repeat. CGPA (depression) and gpa_score_avg (stress) are
          protected by the pre-registration and are never dropped.
Inputs  : results/rerun_deepseek_agent/01_depression_clean.csv
          results/rerun_deepseek_agent/02_stress_clean.csv
Outputs : 06_corr_depression.csv, 06_corr_stress.csv
          06_vif_depression.csv, 06_vif_stress.csv
          06_multicollinearity.txt
Seed    : 42
"""
import warnings
import numpy as np
import pandas as pd
from statsmodels.stats.outliers_influence import variance_inflation_factor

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


def design(df, cats, nums, refs):
    X = pd.DataFrame(index=df.index)
    for c in nums:
        X[c] = df[c].astype(float)
    for c in cats:
        d = pd.get_dummies(df[c].astype(str), prefix=c)
        drop = f"{c}_{refs[c]}"
        if drop not in d.columns:
            raise KeyError(f"reference {drop} not found; columns={list(d.columns)}")
        d = d.drop(columns=[drop])
        X = pd.concat([X, d.astype(float)], axis=1)
    return X


def vif_table(X):
    Xc = X.assign(const=1.0)
    cols = [c for c in Xc.columns if c != "const"]
    return pd.DataFrame({
        "variable": cols,
        "VIF": [variance_inflation_factor(Xc.values, Xc.columns.get_loc(c)) for c in cols],
    }).sort_values("VIF", ascending=False).reset_index(drop=True)


def iterative_drop(X, protected, log):
    X = X.copy()
    dropped = []
    while True:
        v = vif_table(X)
        top = v.iloc[0]
        if top["VIF"] <= 10:
            break
        cand = v[~v["variable"].isin(protected)]
        cand = cand[cand["VIF"] > 10]
        if cand.empty:
            log(f"  all remaining VIF>10 variables are protected; stopping")
            break
        drop = cand.iloc[0]["variable"]
        log(f"  drop {drop} (VIF={cand.iloc[0]['VIF']:.2f}); protected={protected}")
        dropped.append((drop, float(cand.iloc[0]["VIF"])))
        X = X.drop(columns=[drop])
        protected = [x for x in protected if x != drop]
    return X, dropped, vif_table(X)


CAT_DEP = ["Gender", "Family_background", "Relationship_status", "Marital_status",
           "Living_style", "friend_circle", "Home_division"]
REF_DEP = {"Gender": "Female", "Family_background": "Middle class",
           "Relationship_status": "Single", "Marital_status": "Unmarried",
           "Living_style": "Family", "friend_circle": "No", "Home_division": "Dhaka"}
NUM_DEP = ["Age", "Current_semester", "CGPA", "Cost_without_study"]

CAT_ST = ["gender_encoded", "socioeconomic_deprivation_index", "longest_inactivity_gap_days",
          "international_student", "first_generation", "scholarship_holder",
          "tuition_up_to_date"]
REF_ST = {"gender_encoded": "0", "socioeconomic_deprivation_index": "2.0",
          "longest_inactivity_gap_days": "4", "international_student": "0",
          "first_generation": "0", "scholarship_holder": "0", "tuition_up_to_date": "0"}
NUM_ST = ["age", "admission_grade", "prior_qualification_grade", "gpa_score_avg",
          "pass_rate", "first_assessment_score", "study_hours_per_week", "study_load",
          "attendance_rate", "missed_submissions_count", "sleep_hours_per_day",
          "final_score_pct", "gpa_score_trend", "lms_engagement_score",
          "lms_active_days_ratio"]

dep = pd.read_csv(f"{OUT}/01_depression_clean.csv", encoding="utf-8-sig")
st = pd.read_csv(f"{OUT}/02_stress_clean.csv", encoding="utf-8-sig")

hdr("A. DEPRESSION: NUMERIC CORRELATIONS (pearson)")
c = dep[NUM_DEP].corr().round(3)
p(c.to_string())

hdr("B. DEPRESSION: VIF, FULL SET")
Xd = design(dep, CAT_DEP, NUM_DEP, REF_DEP)
vd = vif_table(Xd)
p(vd.to_string(index=False))

hdr("C. DEPRESSION: PAIRS WITH |r| > 0.7 (numeric only)")
corr = dep[NUM_DEP].corr()
for i in range(len(NUM_DEP)):
    for j in range(i + 1, len(NUM_DEP)):
        if abs(corr.iloc[i, j]) > 0.7:
            p(f"  {NUM_DEP[i]} ~ {NUM_DEP[j]}: r={corr.iloc[i, j]:+.3f}")

hdr("D. DEPRESSION: CATEGORICAL ASSOCIATION (Cramer's V)")
from scipy.stats import chi2_contingency
def cv(a, b):
    ct = pd.crosstab(a, b)
    chi2 = chi2_contingency(ct, correction=False)[0]
    return np.sqrt(chi2 / (ct.values.sum() * (min(ct.shape) - 1)))
pairs = [("Relationship_status", "Marital_status"), ("Relationship_status", "Living_style"),
         ("Marital_status", "Living_style"), ("Gender", "Living_style"),
         ("Family_background", "Home_division")]
for a, b in pairs:
    p(f"  {a} ~ {b}: Cramer's V={cv(dep[a], dep[b]):.3f}")

hdr("E. DEPRESSION: ITERATIVE VIF DROP")
logd = []
Xd2, dropd, vd2 = iterative_drop(Xd, ["CGPA"], lambda s: (p(s), logd.append(s)))
p()
p("final VIF:")
p(vd2.to_string(index=False))
p()
p(f"dropped: {dropd if dropd else 'none'}")

hdr("F. STRESS: NUMERIC CORRELATIONS, PAIRS |r| > 0.7")
cs = st[NUM_ST].corr()
for i in range(len(NUM_ST)):
    for j in range(i + 1, len(NUM_ST)):
        if abs(cs.iloc[i, j]) > 0.7:
            p(f"  {NUM_ST[i]} ~ {NUM_ST[j]}: r={cs.iloc[i, j]:+.3f}")

hdr("G. STRESS: VIF, FULL SET")
Xs = design(st, CAT_ST, NUM_ST, REF_ST)
vs = vif_table(Xs)
p(vs.to_string(index=False))

hdr("H. STRESS: ITERATIVE VIF DROP (gpa_score_avg protected)")
logs = []
Xs2, drops, vs2 = iterative_drop(Xs, ["gpa_score_avg"], lambda s: (p(s), logs.append(s)))
p()
p("final VIF:")
p(vs2.to_string(index=False))
p()
p(f"dropped: {drops if drops else 'none'}")

hdr("I. SAVE")
c.to_csv(f"{OUT}/06_corr_depression.csv")
cs.to_csv(f"{OUT}/06_corr_stress.csv")
vd.to_csv(f"{OUT}/06_vif_depression.csv", index=False)
vs.to_csv(f"{OUT}/06_vif_stress.csv", index=False)
p("wrote 06_corr_*.csv and 06_vif_*.csv")

with open(f"{OUT}/06_multicollinearity.txt", "w") as f:
    f.write("\n".join(lines) + "\n")
print("wrote 06_multicollinearity.txt")
