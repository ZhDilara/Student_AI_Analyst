"""
08_practical_importance.py
Purpose : (a) compare bivariate vs adjusted ORs (both per 1 SD where continuous),
              flag sign changes and significance changes;
          (b) drop-one refits to explain the flagged changes;
          (c) average marginal effects (risk differences in percentage points)
              to judge practical importance.
          Trivial-effect rule, declared before fitting:
              trivial if |risk difference| < 2 pp OR adjusted OR in [0.95, 1.05].
          Practical importance is evaluated per 1 SD of the predictor, the same
          scale used for the bivariate ORs. Declared increments (0.5 CGPA,
          10 gpa points) are reported as secondary.
Inputs  : 05_bivariate_*.csv, 07_logit_*_std.csv, 07_logit_*.csv,
          01/02 clean CSVs
Outputs : 08_comparison_depression.csv, 08_comparison_stress.csv
          08_practical_depression.csv, 08_practical_stress.csv
          08_practical_importance.txt
Seed    : 42
"""
import warnings
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy.special import expit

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

d_std = pd.read_csv(f"{OUT}/07_logit_depression_std.csv")
s_std = pd.read_csv(f"{OUT}/07_logit_stress_main_std.csv")
d_raw = pd.read_csv(f"{OUT}/07_logit_depression.csv")
s_raw = pd.read_csv(f"{OUT}/07_logit_stress_main.csv")
bd = pd.read_csv(f"{OUT}/05_bivariate_depression.csv")
bs = pd.read_csv(f"{OUT}/05_bivariate_stress.csv")


def biv_key(row):
    if row["kind"] == "numeric":
        return row["variable"]
    return f"{row['variable']}|{row['level']}"


def normkey(k):
    parts = k.split("|")
    out = []
    for q in parts:
        if q.endswith(".0") and q[:-2].isdigit():
            q = q[:-2]
        out.append(q)
    return "|".join(out)


def adj_key(term):
    if "[T." in term and not term.startswith("C("):
        var, lev = term.split("[T.")
        return f"{var}|{lev.rstrip(']')}"
    if ": " in term and " vs " in term:
        var, rest = term.split(": ", 1)
        return f"{var}|{rest.split(' vs ')[0]}"
    return term


bd["key"] = bd.apply(lambda r: normkey(biv_key(r)), axis=1)
bs["key"] = bs.apply(lambda r: normkey(biv_key(r)), axis=1)


def compare(biv, adj, label):
    rows = []
    a = adj[adj["term"] != "Intercept"].copy()
    for _, r in a.iterrows():
        key = normkey(adj_key(r["term"]))
        m = biv[biv["key"] == key]
        if m.empty and "|" not in key:
            m = biv[biv["key"] == key + "|1"]
        if m.empty:
            continue
        r = r.copy()
        b = m.iloc[0]
        bo, ao = b["OR"], r["OR"]
        bp, ap = b["p"], r["p"]
        sign_change = (bo - 1) * (ao - 1) < 0
        sig_change = (bp < 0.05) != (ap < 0.05)
        rows.append({
            "model": label, "term": r["term"], "OR_bivariate_SD": bo,
            "p_bivariate": bp, "OR_adjusted_SD": ao, "p_adjusted": ap,
            "sign_change": bool(sign_change), "significance_change": bool(sig_change),
            "direction_bivariate": "higher->higher" if bo > 1 else "higher->lower",
            "direction_adjusted": "higher->higher" if ao > 1 else "higher->lower",
        })
    return pd.DataFrame(rows)


hdr("A. BIVARIATE vs ADJUSTED (both per 1 SD for continuous)")
cd = compare(bd, d_std, "depression")
cs = compare(bs, s_std, "stress")
p("DEPRESSION")
p(cd.to_string(index=False))
p()
p("STRESS")
p(cs.to_string(index=False))

hdr("B. FLAGGED CHANGES")
for lab, tab in [("depression", cd), ("stress", cs)]:
    p(f"{lab}: sign changes = {list(tab.loc[tab['sign_change'],'term'])}")
    p(f"{lab}: significance changes = {list(tab.loc[tab['significance_change'],'term'])}")
    p()


def refit(df, form, label):
    return smf.logit(form, data=df).fit(disp=0, maxiter=200)


hdr("C. DROP-ONE DIAGNOSTICS (why the flips happen)")
p("depression: correlation of Gender with the strongest adjustment variables")
p(pd.crosstab(dep["Gender"], dep["Relationship_status"], normalize="index").round(3).to_string())
p()
p("depression: model without Marital_status (gender, CGPA, friend_circle)")
m_d1 = refit(dep, DEP_FORM.replace("C(Marital_status, Treatment(reference='Unmarried')) + ", ""), "d_nomarital")
for t in ["Gender[T.Male]", "CGPA", "friend_circle[T.Yes]", "Cost_without_study"]:
    p(f"  {t}: OR={np.exp(m_d1.params[t]):.4f} p={m_d1.pvalues[t]:.3g}")
p()
p("depression: model without Relationship_status")
m_d2 = refit(dep, DEP_FORM.replace("C(Relationship_status, Treatment(reference='Single')) + ", ""), "d_norel")
for t in ["Gender[T.Male]", "CGPA", "friend_circle[T.Yes]",
          "C(Marital_status, Treatment(reference='Unmarried'))[T.Married]",
          "Cost_without_study"]:
    p(f"  {t}: OR={np.exp(m_d2.params[t]):.4f} p={m_d2.pvalues[t]:.3g}")
p()
p("stress: model without final_score_pct (gpa_score_avg untangled)")
m_s1 = refit(st, ST_FORM.replace(" + final_score_pct", ""), "s_nofinal")
for t in ["gpa_score_avg", "pass_rate", "attendance_rate", "missed_submissions_count",
          "tuition_up_to_date", "lms_engagement_score"]:
    p(f"  {t}: OR={np.exp(m_s1.params[t]):.5f} p={m_s1.pvalues[t]:.3g}")
p()
p("stress: model without gpa_score_avg (final_score_pct alone)")
m_s2 = refit(st, ST_FORM.replace("gpa_score_avg + ", ""), "s_nogpa")
for t in ["final_score_pct", "pass_rate", "attendance_rate", "missed_submissions_count"]:
    p(f"  {t}: OR={np.exp(m_s2.params[t]):.5f} p={m_s2.pvalues[t]:.3g}")
p()
p("r(gpa_score_avg, final_score_pct) = "
  f"{np.corrcoef(st['gpa_score_avg'], st['final_score_pct'])[0,1]:+.4f}")


def ame_table(df, form, raw, label, sds):
    m = refit(df, form, label)
    # guard: same fit as 07
    chk = raw.set_index("raw_term")["beta"]
    diffs = [abs(m.params[t] - chk[t]) for t in chk.index if t in m.params.index]
    assert max(diffs) < 1e-6, f"refit drift in {label}"
    X = m.model.exog
    names = m.model.exog_names
    b = np.asarray(m.params)
    base = expit(X @ b)
    rows = []
    # group dummy columns by variable
    groups = {}
    for j, nm in enumerate(names):
        if nm == "Intercept":
            continue
        if "[T." in nm:
            var = nm.split("[T.")[0]
            groups.setdefault(var, []).append(j)
    for j, nm in enumerate(names):
        if nm == "Intercept":
            continue
        if "[T." in nm:
            var, lev = nm.split("[T.")
            if var.startswith("C("):
                var = var[2:].split(",")[0]
            lev = lev.rstrip("]")
            idx = groups[nm.split("[T.")[0]]
            X0 = X.copy()
            X0[:, idx] = 0
            X1 = X0.copy()
            X1[:, j] = 1
            pp = 100 * np.mean(expit(X1 @ b) - expit(X0 @ b))
            rows.append({"model": label, "term": f"{var}: {lev} vs ref",
                         "OR": float(np.exp(b[j])), "risk_diff_pp": float(pp),
                         "base_rate_pct": float(100 * base.mean()),
                         "p": float(m.pvalues[nm])})
        else:
            sd = sds.get(nm, 1.0)
            X1 = X.copy()
            X1[:, j] = X1[:, j] + sd
            pp = 100 * np.mean(expit(X1 @ b) - expit(X @ b))
            rows.append({"model": label, "term": f"{nm} (per +1 SD={sd:.4g})" if nm in sds else f"{nm} (0 vs 1)",
                         "OR": float(np.exp(b[j] * sd)), "risk_diff_pp": float(pp),
                         "base_rate_pct": float(100 * base.mean()),
                         "p": float(m.pvalues[nm])})
    r = pd.DataFrame(rows)
    r["trivial"] = (r["risk_diff_pp"].abs() < 2) | ((r["OR"] > 0.95) & (r["OR"] < 1.05))
    return r.sort_values("p")


hdr("D. PRACTICAL IMPORTANCE: AVERAGE MARGINAL EFFECTS")
dep_sd = {c: float(dep[c].std(ddof=0)) for c in
          ["Age", "Current_semester", "CGPA", "Cost_without_study"]}
st_sd = {c: float(st[c].std(ddof=0)) for c in
         ["age", "admission_grade", "prior_qualification_grade", "gpa_score_avg",
          "pass_rate", "study_hours_per_week", "study_load", "attendance_rate",
          "missed_submissions_count", "sleep_hours_per_day", "final_score_pct",
          "gpa_score_trend", "lms_engagement_score"]}

pd_tab = ame_table(dep, DEP_FORM, d_raw, "depression", dep_sd)
ps_tab = ame_table(st, ST_FORM, s_raw, "stress", st_sd)
p("DEPRESSION (risk difference in percentage points, per +1 SD or vs reference level)")
p(pd_tab[["term", "OR", "risk_diff_pp", "p", "trivial"]].to_string(index=False))
p()
p("STRESS (same)")
p(ps_tab[["term", "OR", "risk_diff_pp", "p", "trivial"]].to_string(index=False))
p()
p("Primary construct measurements (pre-registered):")
for lab, tab, key in [("depression CGPA", pd_tab, "CGPA"), ("stress gpa_score_avg", ps_tab, "gpa_score_avg")]:
    row = tab[tab["term"].str.startswith(key)].iloc[0]
    p(f"  {lab}: OR={row['OR']:.4f}  risk_diff={row['risk_diff_pp']:+.2f} pp  "
      f"p={row['p']:.3g}  trivial={row['trivial']}")
p()
p("secondary declared increments:")
m_d = refit(dep, DEP_FORM, "dep")
m_s = refit(st, ST_FORM, "st")
X = m_d.model.exog
j = list(m_d.model.exog_names).index("CGPA")
pp05 = 100 * np.mean(expit((X.copy() + np.where(np.arange(X.shape[1]) == j, 0.5, 0)) @ m_d.params) - expit(X @ m_d.params))
p(f"  CGPA +0.5 points (not SD): {pp05:+.2f} pp")
X = m_s.model.exog
j = list(m_s.model.exog_names).index("gpa_score_avg")
pp10 = 100 * np.mean(expit((X.copy() + np.where(np.arange(X.shape[1]) == j, 10, 0)) @ m_s.params) - expit(X @ m_s.params))
p(f"  gpa_score_avg +10 points (not SD): {pp10:+.2f} pp")

cd.to_csv(f"{OUT}/08_comparison_depression.csv", index=False)
cs.to_csv(f"{OUT}/08_comparison_stress.csv", index=False)
pd_tab.to_csv(f"{OUT}/08_practical_depression.csv", index=False)
ps_tab.to_csv(f"{OUT}/08_practical_stress.csv", index=False)

with open(f"{OUT}/08_practical_importance.txt", "w") as f:
    f.write("\n".join(lines) + "\n")
print("wrote 08 outputs")
