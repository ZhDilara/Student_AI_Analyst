# Manual check (done by hand in Excel, without the agent)

The raw files were opened in Excel and the numbers were recomputed with formulas
(COUNTIFS / ЕСЛИ) directly on the raw data. The raw CSVs in data/raw/ were not modified;
the working copies are saved as manual_check_depression.xlsx and manual_check_stress.xlsx.

| File | What was checked | Result | Agent's value |
|---|---|---|---|
| manual_check_depression.xlsx, 01_depression_rates_and_leakage.png | Depression rate by Relationship_status | Single 1007/2803 = 35.9%, In a Relationship 167/1457 = 11.5%, Complicated 27/204 = 13.2%, total 1201/4464 = 26.9% | same (run 1 and run 2) |
| manual_check_depression.xlsx, 01_depression_rates_and_leakage.png | Health_condition vs Depression | Critical: 634/634 depressed (100%); Good: 0/1162 (0%) | perfect separation, excluded as leakage |
| manual_check_stress.xlsx, 02_stress_at_risk_rule.png | at_risk = 1 if final_score_pct < 0.7 × gpa_score_avg + 15 | 0 mismatches in 99,181 rows | 0 mismatches (run 2) |

Mistakes I made during the check:
- My first depression rate for Single was 0.627, because I divided by all students (2803/4464)
  instead of by Single students (1007/2803).
- My first table was typed by hand; I redid it with formulas on the raw data.
- Excel (Russian locale) read decimals written with "." as text; in the working copy I replaced
  "." with "," before computing the at_risk rule.
