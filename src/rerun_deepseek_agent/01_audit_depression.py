"""
01_audit_depression.py
Purpose : Audit + clean data/raw/student_depression_dataset.csv.
Inputs  : data/raw/student_depression_dataset.csv (read-only)
Outputs : results/rerun_deepseek_agent/01_depression_audit.txt
          results/rerun_deepseek_agent/01_depression_missing.csv
          results/rerun_deepseek_agent/01_depression_clean.csv
Decisions (logged in logs/rerun_deepseek_agent_log.md):
  - exact duplicate rows dropped (reported before/after); no other row dropped.
  - string columns stripped of whitespace.
  - contradictory / impossible rows are FLAGGED, not deleted; a sensitivity
    analysis excluding flagged rows is run later.
  - no imputation; no winsorising.
Seed: 42 (not needed for the audit, set for reproducibility).
"""
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
SRC = "data/raw/student_depression_dataset.csv"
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

hdr("2. DTYPES AS PARSED")
p(df.dtypes.to_string())

hdr("3. MISSING VALUES PER COLUMN (raw)")
miss = pd.DataFrame({
    "n_missing": df.isna().sum(),
    "pct_missing": (df.isna().mean() * 100).round(3),
})
p(miss.to_string())
p(f"total missing cells = {int(df.isna().sum().sum())}")
miss.to_csv(f"{OUT}/01_depression_missing.csv")

hdr("4. BLANK-STRING CHECK (raw)")
blank = {}
for c in df.columns:
    if not pd.api.types.is_numeric_dtype(df[c]):
        blank[c] = int((df[c].astype(str).str.strip() == "").sum())
p(f"blank strings per text column: {blank}")

hdr("5. EXACT DUPLICATE ROWS")
n_dup = int(df.duplicated().sum())
p(f"duplicate full rows = {n_dup}")
if n_dup:
    p("example duplicate groups:")
    p(df[df.duplicated(keep=False)].sort_values(list(df.columns)).head(10).to_string())

n0 = len(df)
df = df.drop_duplicates().reset_index(drop=True)
p(f"rows after dropping exact duplicates: {n0} -> {len(df)}")

hdr("6. WHITESPACE NORMALISATION")
for c in df.columns:
    if not pd.api.types.is_numeric_dtype(df[c]):
        df[c] = df[c].astype(str).str.strip()
p(f"rows after strip (unchanged): {len(df)}")

hdr("7. CONSTANT / ZERO-VARIANCE COLUMNS")
const = [c for c in df.columns if df[c].nunique(dropna=False) <= 1]
p(f"constant columns: {const if const else 'none'}")

hdr("8. CATEGORICAL VALUE COUNTS")
cat_cols = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]
for c in cat_cols:
    vc = df[c].value_counts(dropna=False)
    p()
    p(f"--- {c} (n_unique={df[c].nunique()}) ---")
    p(vc.to_string())

hdr("9. NUMERIC SUMMARY")
num_cols = [c for c in df.columns if c not in cat_cols]
p(df[num_cols].describe(percentiles=[.01, .05, .25, .5, .75, .95, .99]).T.to_string())
p()
p("value counts of low-cardinality numeric columns:")
for c in num_cols:
    if df[c].nunique() <= 25:
        p(f"--- {c} ---")
        p(df[c].value_counts().sort_index().to_string())

hdr("10. IMPOSSIBLE / OUT-OF-RANGE VALUES")
checks = {
    "Age < 15": int((df["Age"] < 15).sum()),
    "Age > 60": int((df["Age"] > 60).sum()),
    "Current_semester < 1": int((df["Current_semester"] < 1).sum()),
    "Current_semester > 16": int((df["Current_semester"] > 16).sum()),
    "CGPA < 0": int((df["CGPA"] < 0).sum()),
    "CGPA > 4": int((df["CGPA"] > 4).sum()),
    "Cost_without_study < 0": int((df["Cost_without_study"] < 0).sum()),
}
for k, v in checks.items():
    p(f"{k}: {v}")
p()
q = df["Cost_without_study"].quantile([.5, .99, .999, 1.0])
p("Cost_without_study quantiles (0.5,0.99,0.999,1.0):")
p(q.to_string())

hdr("11. CROSS-COLUMN CONTRADICTIONS (crosstabs)")
p("Relationship_status x Marital_status")
ct = pd.crosstab(df["Relationship_status"], df["Marital_status"], margins=True)
p(ct.to_string())
p()
p("Living_style x Marital_status")
p(pd.crosstab(df["Living_style"], df["Marital_status"], margins=True).to_string())
p()
p("Living_style x Relationship_status")
p(pd.crosstab(df["Living_style"], df["Relationship_status"], margins=True).to_string())

flag_a = (df["Relationship_status"] == "Single") & (df["Marital_status"].isin(["Married", "Separated"]))
flag_b = (df["Marital_status"] != "Unmarried") & (df["Age"] < 18)
flag_c = (df["Marital_status"] == "Married") & (df["Living_style"] == "Bachelor")
flag_d = df["Current_semester"] < 1
df["flag_contradiction"] = (flag_a | flag_b | flag_c).astype(int)
df["flag_impossible"] = flag_d.astype(int)

p()
p(f"A: Relationship=Single AND Marital in (Married,Separated): {int(flag_a.sum())}")
p(f"B: Marital != Unmarried AND Age < 18: {int(flag_b.sum())}")
p(f"C: Married AND Living_style=Bachelor: {int(flag_c.sum())}")
p(f"D: Current_semester = 0 (impossible semester): {int(flag_d.sum())}")
p(f"any contradiction flag (A|B|C): {int(df['flag_contradiction'].sum())} "
  f"({df['flag_contradiction'].mean()*100:.2f}%)")
p(f"any impossible flag (D): {int(df['flag_impossible'].sum())} "
  f"({df['flag_impossible'].mean()*100:.2f}%)")

hdr("12. OUTCOME PREVALENCE")
p(df["Depression"].value_counts().to_string())
p((df["Depression"].value_counts(normalize=True) * 100).round(2).to_string())

hdr("13. ROW COUNTS AFTER EVERY STEP")
p("raw rows                          : 4464")
p(f"after exact-duplicate removal      : {len(df)}")
p("after whitespace strip             : unchanged")
p("after adding contradiction flags   : unchanged (no rows deleted)")
p(f"usable rows (all)                  : {len(df)}")
p(f"rows with any contradiction flag   : {int((df['flag_contradiction']==1).sum())}")
p(f"rows with impossible semester flag : {int((df['flag_impossible']==1).sum())}")

hdr("14. SAVE CLEAN FILE")
df.to_csv(f"{OUT}/01_depression_clean.csv", index=False)
p(f"wrote {OUT}/01_depression_clean.csv  rows={len(df)} cols={df.shape[1]}")

with open(f"{OUT}/01_depression_audit.txt", "w") as f:
    f.write("\n".join(lines) + "\n")
print("\nwrote 01_depression_audit.txt")
