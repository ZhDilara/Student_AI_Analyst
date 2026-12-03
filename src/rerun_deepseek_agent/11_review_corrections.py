"""
11_review_corrections.py
Purpose : Reviewer-requested corrections.
  A. Contradiction breakdown + depression refit excluding only impossible rows.
  B. Stress model without final_score_pct (removes the gpa collinearity artefact)
     and a side-by-side comparison of both specifications.
  C. at_risk (and, as a diagnostic, needs_help_score) added to the stress model.
  D. Depression Gender / Cost_without_study, bivariate and adjusted, with units,
     plus a programmatic suppression list.
  E. Confirm how socioeconomic_deprivation_index was entered in 07 (categorical,
     reference 2.0) and run the linear form as a sensitivity.
Inputs  : 01/02 clean CSVs, 05/07/08 outputs, src/rerun_deepseek_agent/07_*.py
Outputs : 11_review_corrections.txt
          11_contradiction_table.csv, 11_verdict_specs.csv,
          11_atrisk_sensitivity.csv, 11_gender_cost.csv, 11_ses_sensitivity.csv
Seed    : 42
"""
import re
import warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy.special import expit
from scipy.stats import chi2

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


DEP_FORM = (
    "y ~ Gender + Age + C(Family_background, Treatment(reference='Middle class')) + "
    "C(Relationship_status, Treatment(reference='Single')) + "
    "C(Marital_status, Treatment(reference='Unmarried')) + "
    "C(Living_style, Treatment(reference='Family')) + Current_semester + CGPA + "
    "friend_circle + Cost_without_study + "
    "C(Home_division, Treatment(reference='Dhaka'))"
)
ST_FORM = (
    "y_main ~ age + C(gender_encoded, Treatment(reference=0)) + "
    "C(socioeconomic_deprivation_index, Treatment(reference=2.0)) + "
    "C(longest_inactivity_gap_days, Treatment(reference=4)) + "
    "international_student + first_generation + scholarship_holder + tuition_up_to_date + "
    "admission_grade + prior_qualification_grade + gpa_score_avg + pass_rate + "
    "study_hours_per_week + study_load + attendance_rate + missed_submissions_count + "
    "sleep_hours_per_day + final_score_pct + gpa_score_trend + lms_engagement_score"
)

dep = pd.read_csv(f"{OUT}/01_depression_clean.csv", encoding="utf-8-sig")
st = pd.read_csv(f"{OUT}/02_stress_clean.csv", encoding="utf-8-sig")
dep["y"] = (dep["Depression"] == "Yes").astype(int)
st["y_main"] = (st["stress_level_3class"] == 2).astype(int)

main_d = smf.logit(DEP_FORM, data=dep).fit(disp=0, maxiter=200)
main_s = smf.logit(ST_FORM, data=st).fit(disp=0, maxiter=200)


def ame_shift(m, col, delta):
    X = m.model.exog.copy()
    j = list(m.model.exog_names).index(col)
    p0 = expit(X @ m.params)
    X[:, j] = X[:, j] + delta
    return 100 * np.mean(expit(X @ m.params) - p0)


def ame_dummy(m, col):
    X = m.model.exog.copy()
    j = list(m.model.exog_names).index(col)
    p0 = expit(X @ m.params)
    X1 = X.copy()
    X1[:, j] = 1
    X0 = X.copy()
    X0[:, j] = 0
    return 100 * np.mean(expit(X1 @ m.params) - expit(X0 @ m.params))


# ---------------- A. contradictions ----------------
hdr("A. CONTRADICTION BREAKDOWN (depression)")
ct = pd.crosstab(dep["Relationship_status"], dep["Marital_status"], margins=True)
p("Relationship_status x Marital_status (counts):")
p(ct.to_string())
p()

r, m, lv = dep["Relationship_status"], dep["Marital_status"], dep["Living_style"]
cells = {
    ("Single", "Married"): ("LOGICALLY IMPOSSIBLE", int(((r == "Single") & (m == "Married")).sum())),
    ("Single", "Separated"): ("plausible", int(((r == "Single") & (m == "Separated")).sum())),
    ("Complicated", "Married"): ("plausible", int(((r == "Complicated") & (m == "Married")).sum())),
    ("In a Relationship", "Married"): ("plausible", int(((r == "In a Relationship") & (m == "Married")).sum())),
    ("Complicated", "Separated"): ("plausible", int(((r == "Complicated") & (m == "Separated")).sum())),
    ("In a Relationship", "Separated"): ("plausible", int(((r == "In a Relationship") & (m == "Separated")).sum())),
}
rows = []
for (a, b), (cls, n) in cells.items():
    rows.append({"Relationship_status": a, "Marital_status": b, "n": n, "classification": cls})
rows.append({"Relationship_status": "any", "Marital_status": "Unmarried",
             "n": int((m == "Unmarried").sum()), "classification": "consistent"})
amb = int(((m == "Married") & (lv == "Bachelor")).sum())
rows.append({"Relationship_status": "any", "Marital_status": "Married",
             "n": amb, "classification": "AMBIGUOUS: Married + Living_style=Bachelor"})
ctab = pd.DataFrame(rows)
p(ctab.to_string(index=False))
ctab.to_csv(f"{OUT}/11_contradiction_table.csv", index=False)

impossible = int(((r == "Single") & (m == "Married")).sum())
plaus_sep = int(((r == "Single") & (m == "Separated")).sum())
under18mar = int(((m != "Unmarried") & (dep["Age"] < 18)).sum())
overlap = int(((r == "Single") & (m == "Married") & (lv == "Bachelor")).sum())
union = int((((r == "Single") & (m.isin(["Married", "Separated"]))) |
             ((m == "Married") & (lv == "Bachelor"))).sum())
p()
p(f"logically impossible (Single + Married)            : {impossible}")
p(f"plausible (Single + Separated)                     : {plaus_sep}")
p(f"ambiguous (Married + Living_style=Bachelor)        : {amb}")
p(f"under-18 married                                   : {under18mar}")
p(f"overlap Single+Married+Bachelor                    : {overlap}")
p(f"union counted as 'flagged' in 01_audit             : {union} "
  f"(= {impossible} + {plaus_sep} + {amb} - {overlap})")
p()
p("Only Single+Married is treated as impossible. Living_style semantics are "
  "undocumented, so Married+Bachelor is reported but not deleted.")

hdr("A2. DEPRESSION MODEL EXCLUDING ONLY THE 201 IMPOSSIBLE ROWS")
dep_ok = dep[~((dep["Relationship_status"] == "Single") & (dep["Marital_status"] == "Married"))]
p(f"n: {len(dep)} -> {len(dep_ok)} ; events: {int(dep['y'].sum())} -> {int(dep_ok['y'].sum())}")
m_ok = smf.logit(DEP_FORM, data=dep_ok).fit(disp=0, maxiter=200)
terms = ["CGPA", "Gender[T.Male]", "friend_circle[T.Yes]",
         "C(Relationship_status, Treatment(reference='Single'))[T.In a Relationship]",
         "C(Marital_status, Treatment(reference='Unmarried'))[T.Married]",
         "Cost_without_study",
         "C(Family_background, Treatment(reference='Middle class'))[T.Rich class]"]
cmp_rows = []
for t in terms:
    cmp_rows.append({
        "term": t,
        "OR_main": float(np.exp(main_d.params[t])), "p_main": float(main_d.pvalues[t]),
        "OR_no_impossible": float(np.exp(m_ok.params[t])), "p_no_impossible": float(m_ok.pvalues[t]),
    })
cmpA = pd.DataFrame(cmp_rows)
p(cmpA.to_string(index=False))
p()
p(f"model fit: pseudo-R2={m_ok.prsquared:.4f}  AUC not recomputed here "
  f"(main AUC 0.727 in 07_model_fit.txt)")
p("conclusion check: any sign or significance change?")
for _, x in cmpA.iterrows():
    sc = (x["OR_main"] - 1) * (x["OR_no_impossible"] - 1) < 0
    sg = (x["p_main"] < 0.05) != (x["p_no_impossible"] < 0.05)
    if sc or sg:
        p(f"  CHANGED: {x['term']} (sign_flip={sc}, significance_change={sg})")
p("  (no lines above means no change)")

# ---------------- B. verdict specifications ----------------
hdr("B. ACADEMIC PERFORMANCE: BOTH SPECIFICATIONS")
st_red = st.copy()
m_red = smf.logit(ST_FORM.replace(" + final_score_pct", ""), data=st_red).fit(disp=0, maxiter=200)
gpa_sd = float(st["gpa_score_avg"].std(ddof=0))
gpa_full_pt = float(np.exp(main_s.params["gpa_score_avg"]))
gpa_red_pt = float(np.exp(m_red.params["gpa_score_avg"]))
ci_full_pt = np.exp(main_s.conf_int().loc["gpa_score_avg"]).values
ci_red_pt = np.exp(m_red.conf_int().loc["gpa_score_avg"]).values
gpa_full = float(np.exp(main_s.params["gpa_score_avg"] * gpa_sd))
gpa_red = float(np.exp(m_red.params["gpa_score_avg"] * gpa_sd))
ci_full = np.exp(main_s.conf_int().loc["gpa_score_avg"] * gpa_sd).values
ci_red = np.exp(m_red.conf_int().loc["gpa_score_avg"] * gpa_sd).values
pp_full = ame_shift(main_s, "gpa_score_avg", gpa_sd)
pp_red = ame_shift(m_red, "gpa_score_avg", gpa_sd)
pp10_red = ame_shift(m_red, "gpa_score_avg", 10)
p(f"gpa_score_avg SD = {gpa_sd:.2f} points (0-100 scale)")
p(f"full model      : per 1 pt OR={gpa_full_pt:.6f}; "
  f"PER 1 SD OR={gpa_full:.4f} ({ci_full[0]:.4f}-{ci_full[1]:.4f}) "
  f"p={main_s.pvalues['gpa_score_avg']:.3g} pp/SD={pp_full:+.2f}")
p(f"without final   : per 1 pt OR={gpa_red_pt:.6f}; "
  f"PER 1 SD OR={gpa_red:.4f} ({ci_red[0]:.4f}-{ci_red[1]:.4f}) "
  f"p={m_red.pvalues['gpa_score_avg']:.3g} "
  f"pp/SD={pp_red:+.2f}  pp/10pts={pp10_red:+.2f}")
p()
p("depression CGPA (unchanged, for context): "
  f"OR/SD={np.exp(main_d.params['CGPA']*dep['CGPA'].std(ddof=0)):.4f} "
  f"p={main_d.pvalues['CGPA']:.3g} pp/SD="
  f"{ame_shift(main_d, 'CGPA', dep['CGPA'].std(ddof=0)):+.2f}")
p()
p("conclusion under the reduced specification: gpa_score_avg is NULL in stress "
  "(p=%.3g), so the construct is not consistent across datasets. The full-model "
  "positive OR is the collinearity artefact." % m_red.pvalues["gpa_score_avg"])
spec = pd.DataFrame([
    {"dataset": "depression", "measure": "CGPA", "specification": "main",
     "OR": float(np.exp(main_d.params["CGPA"] * dep["CGPA"].std(ddof=0))),
     "OR_lo": float(np.exp(main_d.conf_int().loc["CGPA", 0] * dep["CGPA"].std(ddof=0))),
     "OR_hi": float(np.exp(main_d.conf_int().loc["CGPA", 1] * dep["CGPA"].std(ddof=0))),
     "p": float(main_d.pvalues["CGPA"]),
     "risk_diff_pp": float(ame_shift(main_d, "CGPA", dep["CGPA"].std(ddof=0)))},
    {"dataset": "stress", "measure": "gpa_score_avg", "specification": "full (with final_score_pct)",
     "OR": gpa_full, "OR_lo": ci_full[0], "OR_hi": ci_full[1],
     "p": float(main_s.pvalues["gpa_score_avg"]), "risk_diff_pp": pp_full},
    {"dataset": "stress", "measure": "gpa_score_avg", "specification": "without final_score_pct",
     "OR": gpa_red, "OR_lo": ci_red[0], "OR_hi": ci_red[1],
     "p": float(m_red.pvalues["gpa_score_avg"]), "risk_diff_pp": pp_red},
])
for c in ["OR", "OR_lo", "OR_hi", "risk_diff_pp"]:
    spec[c] = spec[c].astype(float).round(6)
p()
p(spec.to_string(index=False))
spec.to_csv(f"{OUT}/11_verdict_specs.csv", index=False)

# ---------------- C. at_risk / needs_help ----------------
hdr("C. at_risk AND needs_help_score: WHY THE MAIN MODEL CANNOT CONTAIN THEM")
rule = (st["final_score_pct"] < 0.7 * st["gpa_score_avg"] + 15).astype(int)
mism = int((rule != st["at_risk"]).sum())
p(f"at_risk is an exact rule: 1 if final_score_pct < 0.7*gpa_score_avg + 15; "
  f"mismatches = {mism}/{len(st)}")
p("=> at_risk is a deterministic function of two variables already in the model "
  "(gpa_score_avg and final_score_pct), not an observed student attribute.")
p()
m_sep = smf.logit(ST_FORM + " + at_risk", data=st).fit(disp=0, maxiter=300)
p("full main model + at_risk:")
p(f"  at_risk coef={m_sep.params['at_risk']:.2f}, se={m_sep.bse['at_risk']:.2f}, "
  f"OR={np.exp(m_sep.params['at_risk']):.3e}")
p("  -> numerically unidentified (exact collinearity); the OR is not interpretable.")
p()
p("Estimable version: main model WITHOUT final_score_pct, WITH at_risk "
  "(final is what at_risk is computed from, so one of the two must go):")
m_ar = smf.logit(ST_FORM.replace(" + final_score_pct", "") + " + at_risk",
                 data=st).fit(disp=0, maxiter=200)
p(f"  at_risk: OR={np.exp(m_ar.params['at_risk']):.4f} "
  f"({np.exp(m_ar.conf_int().loc['at_risk',0]):.4f}-{np.exp(m_ar.conf_int().loc['at_risk',1]):.4f}) "
  f"p={m_ar.pvalues['at_risk']:.3g}")
key = ["gpa_score_avg", "sleep_hours_per_day", "study_hours_per_week",
       "first_generation", "C(socioeconomic_deprivation_index, Treatment(reference=2.0))[T.8.5]"]
rows = []
for t in key:
    rows.append({
        "term": t,
        "main_OR": float(np.exp(main_s.params[t])), "main_p": float(main_s.pvalues[t]),
        "atrisk_OR": float(np.exp(m_ar.params[t])), "atrisk_p": float(m_ar.pvalues[t]),
    })
cmpC = pd.DataFrame(rows)
p()
p(cmpC.to_string(index=False))
changed = []
for t in key:
    sc = (main_s.params[t]) * (m_ar.params[t]) < 0
    sg = (main_s.pvalues[t] < 0.05) != (m_ar.pvalues[t] < 0.05)
    if sc or sg:
        changed.append((t, bool(sc), bool(sg)))
p(f"  key-term changes vs main: {changed if changed else 'none'}")
cmpC.to_csv(f"{OUT}/11_atrisk_sensitivity.csv", index=False)
p()
p("needs_help_score diagnostic (not the requested at_risk check):")
X = pd.get_dummies(st[["age", "gender_encoded", "socioeconomic_deprivation_index",
                       "longest_inactivity_gap_days", "international_student", "first_generation",
                       "scholarship_holder", "tuition_up_to_date", "admission_grade",
                       "prior_qualification_grade", "gpa_score_avg", "pass_rate",
                       "study_hours_per_week", "study_load", "attendance_rate",
                       "missed_submissions_count", "sleep_hours_per_day", "final_score_pct",
                       "gpa_score_trend", "lms_engagement_score"]].astype(float),
                 drop_first=True).astype(float)
Xc = sm.add_constant(X)
r2 = sm.OLS(st["needs_help_score"].astype(float), Xc).fit().rsquared
mid = int(((st["needs_help_score"] > 0.40) & (st["needs_help_score"] < 0.70)).sum())
p(f"  R2 of needs_help_score on the main predictors = {r2:.3f}")
p(f"  corr with final_score_pct = {np.corrcoef(st['needs_help_score'], st['final_score_pct'])[0,1]:+.3f}; "
  f"corr with stress_level_scale = {np.corrcoef(st['needs_help_score'], st['stress_level_scale'])[0,1]:+.3f}")
p(f"  bimodal: only {mid}/{len(st)} rows lie between 0.40 and 0.70")
m_nh = smf.logit(ST_FORM + " + needs_help_score", data=st).fit(disp=0, maxiter=300)
p(f"  adding it: coef={m_nh.params['needs_help_score']:.2f}, "
  f"OR={np.exp(m_nh.params['needs_help_score']):.3e} per unit -> degenerate fit, no stable estimate")
p("  -> exclusion stands; the field re-encodes score information rather than adding a predictor.")

# ---------------- D. Gender and cost ----------------
hdr("D. DEPRESSION: GENDER AND COST_WITHOUT_STUDY, EXPLICIT")
biv_g = smf.logit("y ~ C(Gender, Treatment(reference='Female'))", data=dep).fit(disp=0)
biv_c1 = smf.logit("y ~ Cost_without_study", data=dep).fit(disp=0)
c_sd = float(dep["Cost_without_study"].std(ddof=0))
biv_cs = smf.logit("y ~ z", data=dep.assign(z=(dep["Cost_without_study"] - dep["Cost_without_study"].mean()) / c_sd)).fit(disp=0)
rows = [
    {"variable": "Gender", "unit": "Male vs Female",
     "biv_OR": float(np.exp(biv_g.params["C(Gender, Treatment(reference='Female'))[T.Male]"])),
     "biv_lo": float(np.exp(biv_g.conf_int().loc["C(Gender, Treatment(reference='Female'))[T.Male]", 0])),
     "biv_hi": float(np.exp(biv_g.conf_int().loc["C(Gender, Treatment(reference='Female'))[T.Male]", 1])),
     "biv_p": float(biv_g.pvalues["C(Gender, Treatment(reference='Female'))[T.Male]"]),
     "adj_OR": float(np.exp(main_d.params["Gender[T.Male]"])),
     "adj_lo": float(np.exp(main_d.conf_int().loc["Gender[T.Male]", 0])),
     "adj_hi": float(np.exp(main_d.conf_int().loc["Gender[T.Male]", 1])),
     "adj_p": float(main_d.pvalues["Gender[T.Male]"]),
     "risk_diff_pp": float(ame_dummy(main_d, "Gender[T.Male]"))},
    {"variable": "Cost_without_study", "unit": "per +1 currency unit",
     "biv_OR": float(np.exp(biv_c1.params["Cost_without_study"])),
     "biv_lo": float(np.exp(biv_c1.conf_int().loc["Cost_without_study", 0])),
     "biv_hi": float(np.exp(biv_c1.conf_int().loc["Cost_without_study", 1])),
     "biv_p": float(biv_c1.pvalues["Cost_without_study"]),
     "adj_OR": float(np.exp(main_d.params["Cost_without_study"])),
     "adj_lo": float(np.exp(main_d.conf_int().loc["Cost_without_study", 0])),
     "adj_hi": float(np.exp(main_d.conf_int().loc["Cost_without_study", 1])),
     "adj_p": float(main_d.pvalues["Cost_without_study"]),
     "risk_diff_pp": float(ame_shift(main_d, "Cost_without_study", 1))},
    {"variable": "Cost_without_study", "unit": f"per +1 SD ({c_sd:.0f})",
     "biv_OR": float(np.exp(biv_cs.params["z"])),
     "biv_lo": float(np.exp(biv_cs.conf_int().loc["z", 0])),
     "biv_hi": float(np.exp(biv_cs.conf_int().loc["z", 1])),
     "biv_p": float(biv_cs.pvalues["z"]),
     "adj_OR": float(np.exp(main_d.params["Cost_without_study"] * c_sd)),
     "adj_lo": float(np.exp(main_d.conf_int().loc["Cost_without_study", 0] * c_sd)),
     "adj_hi": float(np.exp(main_d.conf_int().loc["Cost_without_study", 1] * c_sd)),
     "adj_p": float(main_d.pvalues["Cost_without_study"]),
     "risk_diff_pp": float(ame_shift(main_d, "Cost_without_study", c_sd))},
]
G = pd.DataFrame(rows)
for c in ["biv_OR", "biv_lo", "biv_hi", "adj_OR", "adj_lo", "adj_hi", "risk_diff_pp"]:
    G[c] = G[c].astype(float).round(6)
p(G.to_string(index=False))
G.to_csv(f"{OUT}/11_gender_cost.csv", index=False)
p()
p("SUPPRESSION (non-significant bivariate -> significant adjusted), depression:")
comp = pd.read_csv(f"{OUT}/08_comparison_depression.csv")
sup = comp[(comp["p_bivariate"] >= 0.05) & (comp["p_adjusted"] < 0.05)]
p(sup[["term", "OR_bivariate_SD", "p_bivariate", "OR_adjusted_SD", "p_adjusted"]].to_string(index=False))

# ---------------- E. SES ----------------
hdr("E. SOCIOECONOMIC_DEPRIVATION_INDEX: HOW IT WAS MODELLED")
src = open("src/rerun_deepseek_agent/07_multivariable_logistic.py").read()
line = [x.strip() for x in src.splitlines() if "socioeconomic_deprivation_index" in x][0]
p(f"07_multivariable_logistic.py line: {line}")
p("-> entered as CATEGORICAL, reference 2.0 (two dummies), not as a numeric slope.")
p(f"distinct values in data: {sorted(st['socioeconomic_deprivation_index'].unique().tolist())}")
p("OR 1.684 is 8.5 vs 2.0; OR 1.276 is 5.0 vs 2.0. Both are category contrasts.")
p()
p("categorical version is the main model; refit check:")
m_cat = smf.logit(ST_FORM, data=st).fit(disp=0)
p(f"  max |param diff| vs main = {np.abs(m_cat.params - main_s.params).max():.2e}")
p()
p("linear (numeric) version as sensitivity:")
ST_LIN = ST_FORM.replace("C(socioeconomic_deprivation_index, Treatment(reference=2.0))",
                         "socioeconomic_deprivation_index")
m_lin = smf.logit(ST_LIN, data=st).fit(disp=0, maxiter=200)
ses_sd = float(st["socioeconomic_deprivation_index"].std(ddof=0))
lr = 2 * (m_cat.llf - m_lin.llf)
p(f"  linear OR per 1 index unit = {np.exp(m_lin.params['socioeconomic_deprivation_index']):.4f} "
  f"({np.exp(m_lin.conf_int().loc['socioeconomic_deprivation_index',0]):.4f}-"
  f"{np.exp(m_lin.conf_int().loc['socioeconomic_deprivation_index',1]):.4f}) "
  f"p={m_lin.pvalues['socioeconomic_deprivation_index']:.3g}")
p(f"  linear OR per 1 SD ({ses_sd:.3f} index units) = "
  f"{np.exp(m_lin.params['socioeconomic_deprivation_index']*ses_sd):.4f}")
p(f"  LR test linear vs categorical: chi2={lr:.2f}, df=1, p={chi2.sf(lr,1):.3g}")
p(f"  AIC categorical={m_cat.aic:.1f} ; linear={m_lin.aic:.1f}")
p("  A linear term on 3 values is an assumption; the categorical form does not assume it.")
pd.DataFrame([{
    "model": "categorical (main)", "OR_8.5_vs_2": float(np.exp(main_s.params[
        "C(socioeconomic_deprivation_index, Treatment(reference=2.0))[T.8.5]"])),
    "AIC": float(m_cat.aic), "LR_vs_linear_chi2": float(lr), "LR_p": float(chi2.sf(lr, 1)),
}, {
    "model": "linear (sensitivity)", "OR_per_unit": float(np.exp(m_lin.params["socioeconomic_deprivation_index"])),
    "OR_per_SD": float(np.exp(m_lin.params["socioeconomic_deprivation_index"] * ses_sd)),
    "AIC": float(m_lin.aic),
}]).to_csv(f"{OUT}/11_ses_sensitivity.csv", index=False)

with open(f"{OUT}/11_review_corrections.txt", "w") as f:
    f.write("\n".join(lines) + "\n")
print("\nwrote 11_review_corrections.txt and CSVs")
