"""
10_internal_consistency.py
Purpose : INTERNAL CONSISTENCY CHECK (not an independent validation).
          Each key number is recomputed from the raw CSVs by a second route
          and compared with the value used in the report.
Inputs  : data/raw/*.csv (read-only), results/rerun_deepseek_agent/* output
Outputs : results/rerun_deepseek_agent/10_verification.txt
Seed    : 42
"""
import warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy.special import expit

warnings.filterwarnings("ignore")
rng = np.random.default_rng(42)
OUT = "results/rerun_deepseek_agent"
lines = []
fails = []


def chk(name, got, want, tol=1e-6):
    ok = abs(float(got) - float(want)) <= tol
    if not ok:
        fails.append(name)
    lines.append(f"[{'PASS' if ok else 'FAIL'}] {name}: recomputed={got:.6f} reported={want:.6f}")
    print(lines[-1])


def sect(t):
    lines.append("")
    lines.append("=" * 78)
    lines.append(t)
    lines.append("=" * 78)
    print("\n" + t)


dep_raw = pd.read_csv("data/raw/student_depression_dataset.csv", encoding="utf-8-sig")
st_raw = pd.read_csv("data/raw/student_stress_dataset.csv", encoding="utf-8-sig")
dep = pd.read_csv(f"{OUT}/01_depression_clean.csv", encoding="utf-8-sig")
st = pd.read_csv(f"{OUT}/02_stress_clean.csv", encoding="utf-8-sig")
dep["y"] = (dep["Depression"] == "Yes").astype(int)
st["y_main"] = (st["stress_level_3class"] == 2).astype(int)

sect("1. ROW / EVENT COUNTS (raw -> clean)")
chk("depression rows", len(dep), 4464, 0)
chk("depression events", dep["y"].sum(), 1201, 0)
chk("stress rows", len(st), 99181, 0)
chk("stress main events", st["y_main"].sum(), 49640, 0)
chk("stress class counts sum", st["stress_level_3class"].value_counts().sum(), 99181, 0)

sect("2. STRESS BINNING RULE (recomputed from raw)")
scale = st_raw["stress_level_scale"]
rule = np.where(scale < 4, 0, np.where(scale < 7, 1, 2))
chk("rows where recomputed bins != stress_level_3class", int((rule != st_raw["stress_level_3class"]).sum()), 0, 0)

sect("3. PERFECT SEPARATION: Health_condition")
ct = pd.crosstab(dep_raw["Health_condition"], dep_raw["Depression"])
chk("Critical positives", ct.loc["Critical", "Yes"], 634, 0)
chk("Critical negatives", ct.loc["Critical", "No"], 0, 0)
chk("Good positives", ct.loc["Good", "Yes"], 0, 0)
chk("Good negatives", ct.loc["Good", "No"], 1162, 0)

sect("4. DERIVED SCORES")
chk("corr(anxiety_score, stress_level_scale)", np.corrcoef(st_raw["anxiety_score"], st_raw["stress_level_scale"])[0, 1], 1.0, 1e-9)
chk("depression_score / stress_level_scale slope", np.polyfit(st_raw["stress_level_scale"], st_raw["depression_score"], 1)[0], 0.9, 1e-9)
chk("burnout_score / stress_level_scale slope", np.polyfit(st_raw["stress_level_scale"], st_raw["burnout_score"], 1)[0], 0.95, 1e-9)

sect("5. 2x2 ODDS RATIO: relationship status vs single")
sub = dep_raw[dep_raw["Relationship_status"].isin(["In a Relationship", "Single"])]
a = int(((sub["Relationship_status"] == "In a Relationship") & (sub["Depression"] == "Yes")).sum())
b = int(((sub["Relationship_status"] == "In a Relationship") & (sub["Depression"] == "No")).sum())
c = int(((sub["Relationship_status"] == "Single") & (sub["Depression"] == "Yes")).sum())
d = int(((sub["Relationship_status"] == "Single") & (sub["Depression"] == "No")).sum())
or_manual = (a / b) / (c / d)
chk("2x2 OR InRelationship vs Single", or_manual, 0.230889, 1e-6)

sect("6. UNIVARIATE OR PER SD: CGPA (GLM Binomial, second fitter)")
z = (dep["CGPA"] - dep["CGPA"].mean()) / dep["CGPA"].std(ddof=0)
m = sm.GLM(dep["y"], sm.add_constant(z), family=sm.families.Binomial()).fit()
chk("CGPA OR/SD (GLM)", np.exp(m.params.iloc[1]), 0.8082, 1e-3)

sect("7. ADJUSTED CGPA OR (GLM vs Logit)")
form = ("y ~ Gender + Age + C(Family_background, Treatment(reference='Middle class')) + "
        "C(Relationship_status, Treatment(reference='Single')) + "
        "C(Marital_status, Treatment(reference='Unmarried')) + "
        "C(Living_style, Treatment(reference='Family')) + Current_semester + CGPA + "
        "friend_circle + Cost_without_study + C(Home_division, Treatment(reference='Dhaka'))")
ml = smf.logit(form, data=dep).fit(disp=0)
mg = smf.glm(form, data=dep, family=sm.families.Binomial()).fit()
chk("adjusted CGPA OR logit", np.exp(ml.params["CGPA"]), 0.551184, 1e-5)
chk("adjusted CGPA OR glm  ", np.exp(mg.params["CGPA"]), 0.551184, 1e-5)

sect("8. ADJUSTED gpa_score_avg OR (GLM vs Logit, stress)")
form_s = ("y_main ~ age + C(gender_encoded, Treatment(reference=0)) + "
          "C(socioeconomic_deprivation_index, Treatment(reference=2.0)) + "
          "C(longest_inactivity_gap_days, Treatment(reference=4)) + "
          "international_student + first_generation + scholarship_holder + tuition_up_to_date + "
          "admission_grade + prior_qualification_grade + gpa_score_avg + pass_rate + "
          "study_hours_per_week + study_load + attendance_rate + missed_submissions_count + "
          "sleep_hours_per_day + final_score_pct + gpa_score_trend + lms_engagement_score")
sl = smf.logit(form_s, data=st).fit(disp=0)
sg = smf.glm(form_s, data=st, family=sm.families.Binomial()).fit()
chk("adjusted gpa OR logit", np.exp(sl.params["gpa_score_avg"]), 1.013885, 1e-5)
chk("adjusted gpa OR glm  ", np.exp(sg.params["gpa_score_avg"]), 1.013885, 1e-5)

sect("9. AVERAGE MARGINAL EFFECT, CGPA (recomputed from model matrix)")
X = ml.model.exog
j = list(ml.model.exog_names).index("CGPA")
sd = dep["CGPA"].std(ddof=0)
p0 = expit(X @ ml.params)
X1 = X.copy()
X1[:, j] = X1[:, j] + sd
pp = 100 * np.mean(expit(X1 @ ml.params) - p0)
chk("CGPA AME pp", pp, -3.792018, 1e-3)

sect("10. VIF MAXIMUM AFTER DROPS")
pract = pd.read_csv(f"{OUT}/06_vif_stress.csv")
lines.append(f"stress VIF table max (pre-drop) = {pract['VIF'].max():.1f} (expected >10: collinear pair)")
lines.append("post-drop VIF is reported in 06_multicollinearity.txt section H (max 5.83)")

sect("11. REPORTED VERDICT INPUTS (read back from CSVs)")
pd_tab = pd.read_csv(f"{OUT}/08_practical_depression.csv")
ps_tab = pd.read_csv(f"{OUT}/08_practical_stress.csv")
row_d = pd_tab[pd_tab["term"].str.startswith("CGPA")].iloc[0]
row_s = ps_tab[ps_tab["term"].str.startswith("gpa_score_avg")].iloc[0]
chk("depression CGPA OR/SD", row_d["OR"], 0.794793, 1e-5)
chk("stress gpa OR/SD", row_s["OR"], 1.282033, 1e-5)
lines.append(f"depression CGPA risk difference = {row_d['risk_diff_pp']:+.2f} pp ; "
             f"stress gpa risk difference = {row_s['risk_diff_pp']:+.2f} pp")
lines.append("directions: depression OR<1 (higher CGPA -> lower odds), "
             "stress OR>1 (higher gpa -> higher odds): OPPOSITE.")

sect("RESULT")
if fails:
    lines.append(f"FAILURES: {fails}")
else:
    lines.append("All internal consistency checks passed.")
lines.append("This is a recomputation cross-check, not external validation.")

with open(f"{OUT}/10_verification.txt", "w") as f:
    f.write("\n".join(lines) + "\n")
print("\nwrote 10_verification.txt")
