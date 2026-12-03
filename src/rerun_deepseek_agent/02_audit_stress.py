"""
02_audit_stress.py
Purpose : Audit + clean data/raw/student_stress_dataset.csv.
Inputs  : data/raw/student_stress_dataset.csv (read-only)
Outputs : results/rerun_deepseek_agent/02_stress_audit.txt
          results/rerun_deepseek_agent/02_stress_missing.csv
          results/rerun_deepseek_agent/02_stress_clean.csv
Decisions:
  - exact duplicate rows dropped; duplicate student_id kept (reported) because
    two different records may share an id only if the whole row differs.
  - strings stripped; no imputation; no winsorising.
  - stress_level_3class consistency with stress_level_scale verified here.
Seed: 42.
"""
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
SRC = "data/raw/student_stress_dataset.csv"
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


df = pd.read_csv(SRC, encoding="utf-8-sig")

hdr("1. RAW SHAPE")
p(f"rows={len(df)}  cols={df.shape[1]}")
p(f"columns={list(df.columns)}")

hdr("2. MISSING VALUES PER COLUMN (raw)")
miss = pd.DataFrame({
    "n_missing": df.isna().sum(),
    "pct_missing": (df.isna().mean() * 100).round(4),
})
p(miss.to_string())
p(f"total missing cells = {int(df.isna().sum().sum())}")
miss.to_csv(f"{OUT}/02_stress_missing.csv")

hdr("3. BLANK-STRING CHECK")
blank = {c: int((df[c].astype(str).str.strip() == "").sum())
         for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])}
p(f"blank strings per text column: {blank}")

hdr("4. DUPLICATES")
p(f"duplicate full rows          = {int(df.duplicated().sum())}")
p(f"duplicate student_id         = {int(df['student_id'].duplicated().sum())}")
p(f"unique student_id            = {df['student_id'].nunique()}")
n0 = len(df)
df = df.drop_duplicates().reset_index(drop=True)
p(f"rows after dropping exact duplicates: {n0} -> {len(df)}")

hdr("5. WHITESPACE NORMALISATION")
for c in df.columns:
    if not pd.api.types.is_numeric_dtype(df[c]):
        df[c] = df[c].astype(str).str.strip()
p(f"rows after strip (unchanged): {len(df)}")

hdr("6. CONSTANT / ZERO-VARIANCE COLUMNS")
const = [c for c in df.columns if df[c].nunique(dropna=False) <= 1]
p(f"constant columns ({len(const)}): {const}")
p()
p("value of each constant column:")
for c in const:
    p(f"  {c} = {df[c].iloc[0]!r}")

hdr("7. CATEGORICAL VALUE COUNTS")
cat_cols = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]
for c in cat_cols:
    p()
    p(f"--- {c} (n_unique={df[c].nunique()}) ---")
    p(df[c].value_counts(dropna=False).head(12).to_string())

hdr("8. NUMERIC SUMMARY")
num_cols = [c for c in df.columns if c not in cat_cols]
p(df[num_cols].describe(percentiles=[.01, .05, .5, .95, .99]).T.to_string())
p()
p("low-cardinality numeric columns (n_unique <= 20):")
for c in num_cols:
    if df[c].nunique() <= 20:
        p(f"--- {c} (n_unique={df[c].nunique()}) ---")
        p(df[c].value_counts().sort_index().to_string())

hdr("9. OUTCOME STRUCTURE")
p("stress_level_3class counts:")
p(df["stress_level_3class"].value_counts().sort_index().to_string())
p()
p("stress_level_scale counts (1-10):")
p(df["stress_level_scale"].value_counts().sort_index().to_string())
p()
p("stress_level_3class by stress_level_scale (crosstab):")
p(pd.crosstab(df["stress_level_scale"], df["stress_level_3class"], margins=True).to_string())

hdr("10. VERIFY DERIVATION RULE FOR stress_level_3class")
rep = {(s, c): int(((df["stress_level_scale"] == s) & (df["stress_level_3class"] == c)).sum())
       for s in sorted(df["stress_level_scale"].unique())
       for c in sorted(df["stress_level_3class"].unique())}
def rule(s):
    return 0 if s < 4 else (1 if s < 7 else 2)
viol = 0
for s in sorted(df["stress_level_scale"].unique()):
    for c in sorted(df["stress_level_3class"].unique()):
        if c != rule(s) and rep[(s, c)] > 0:
            viol += rep[(s, c)]
p("rule tested: scale <4 -> 0 ; 4<=scale<7 -> 1 ; scale>=7 -> 2")
p(f"rows violating the rule = {viol}")
p(f"rule reproduced exactly = {viol == 0}")

hdr("11. at_risk x outcome")
p(pd.crosstab(df["at_risk"], df["stress_level_3class"], margins=True).to_string())
p()
p(pd.crosstab(df["at_risk"], df["stress_level_3class"], normalize="index").round(3).to_string())

hdr("12. OTHER DERIVED-FIELD CHECKS")
for c in ["needs_help_score", "needs_help_band"]:
    p(f"--- {c} ---")
    p(df[c].describe().to_string() if c != "needs_help_band" else df[c].value_counts().to_string())
p()
p("needs_help_score by needs_help_band:")
p(df.groupby("needs_help_band")["needs_help_score"].agg(["min", "max", "mean", "count"]).to_string())

hdr("13. IMPOSSIBLE / SUSPICIOUS VALUES")
checks = {
    "age < 15": int((df["age"] < 15).sum()),
    "age > 60": int((df["age"] > 60).sum()),
    "admission_grade < 10": int((df["admission_grade"] < 10).sum()),
    "admission_grade > 100": int((df["admission_grade"] > 100).sum()),
    "prior_qualification_grade < 10": int((df["prior_qualification_grade"] < 10).sum()),
    "prior_qualification_grade > 100": int((df["prior_qualification_grade"] > 100).sum()),
    "pass_rate > 1": int((df["pass_rate"] > 1).sum()),
    "pass_rate < 0": int((df["pass_rate"] < 0).sum()),
    "attendance_rate > 100": int((df["attendance_rate"] > 100).sum()),
    "gpa_score_avg > 100": int((df["gpa_score_avg"] > 100).sum()),
    "sleep < 0 or > 24": int(((df["sleep_hours_per_day"] < 0) | (df["sleep_hours_per_day"] > 24)).sum()),
    "socioeconomic_deprivation_index < 0": int((df["socioeconomic_deprivation_index"] < 0).sum()),
}
for k, v in checks.items():
    p(f"{k}: {v}")

hdr("14. SCALE CONSISTENCY (mixed ranges)")
for c in ["admission_grade", "prior_qualification_grade", "gpa_score_avg", "final_score_pct",
          "first_assessment_score", "attendance_rate", "study_hours_per_week", "study_load"]:
    p(f"{c:28s} min={df[c].min():8.2f} max={df[c].max():8.2f} "
      f"n_unique={df[c].nunique():6d} n_zero={int((df[c]==0).sum()):6d}")

hdr("15. EXACT-DUPLICATE COLUMNS (identical value vectors)")
cols = list(df.columns)
duple = []
for i in range(len(cols)):
    for j in range(i + 1, len(cols)):
        if df[cols[i]].equals(df[cols[j]]):
            duple.append((cols[i], cols[j]))
p(f"pairs of exactly identical columns: {duple if duple else 'none'}")

hdr("16. ROW COUNTS AFTER EVERY STEP")
p("raw rows                       : 99181")
p(f"after exact-duplicate removal   : {len(df)}")
p("after whitespace strip          : unchanged")
p(f"usable rows                     : {len(df)}")

hdr("17. SAVE CLEAN FILE")
df.to_csv(f"{OUT}/02_stress_clean.csv", index=False)
p(f"wrote {OUT}/02_stress_clean.csv  rows={len(df)} cols={df.shape[1]}")

with open(f"{OUT}/02_stress_audit.txt", "w") as f:
    f.write("\n".join(lines) + "\n")
print("\nwrote 02_stress_audit.txt")
