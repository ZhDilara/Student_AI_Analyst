# Student wellbeing re-analysis — deepseek agent rerun

**Research question (plan.md, verbatim):** "Which factors are most consistently associated with student mental health outcomes across multiple educational datasets, and how reliably can an AI analyst identify them?"

**Hypothesis (plan.md, verbatim):** "Academic performance, social support, and academic pressure are expected to be the most consistent predictors of student mental health outcomes across different datasets."

**Data:** `data/raw/student_depression_dataset.csv` (4,464 × 13) and `data/raw/student_stress_dataset.csv` (99,181 × 39). Seed 42. Construct measures were pre-registered before fitting (`logs/rerun_deepseek_agent_log.md` §2). This version includes the four reviewer-requested corrections plus the requested clarification of how socioeconomic deprivation was entered; the log records them.

**Unit convention:** every OR below states its unit — per 1 SD, per 1 point, or "level vs reference". Continuous ORs in §6 are per 1 SD because that is how bivariate and adjusted estimates are made comparable; §5 also reports raw-unit ORs where useful.

---

## 1. Data audit

| Check | Depression | Stress |
|---|---|---|
| Rows × columns (raw) | 4,464 × 13 | 99,181 × 39 |
| Missing cells | 0 | 0 |
| Exact duplicate rows | 0 | 0 |
| Constant columns | 0 | 8 |
| Impossible values | 42 rows `Current_semester=0` | 2 rows `admission_grade<10` |
| Rows after cleaning | 4,464 (nothing deleted) | 99,181 (nothing deleted) |

**Contradictory rows, itemised.** The 348 flagged rows are not 348 impossible rows:

| Combination | n | Classification |
|---|---|---|
| `Single` + `Married` | 201 | **logically impossible** |
| `Single` + `Separated` | 40 | plausible (separated people may report "single") |
| `Complicated` + `Married` | 23 | plausible |
| `In a Relationship` + `Married` | 501 | plausible |
| `Complicated` + `Separated` | 30 | plausible |
| `In a Relationship` + `Separated` | 50 | plausible |
| `Married` + `Living_style=Bachelor` | 247 | ambiguous (Living_style semantics undocumented) |
| Marital ≠ Unmarried and Age < 18 | 0 | — |

The 348 union = 201 + 40 + 247 − 140 (140 rows are Single+Married+Bachelor). **Only the 201 Single+Married rows are treated as truly impossible.**

*Source: `11_review_corrections.py` → `11_review_corrections.txt` §A, `11_contradiction_table.csv`; `01_audit_depression.py` → `01_depression_audit.txt` §11.*

Stress constants: `source_dataset`, `disability_flag`, `prior_attempts`, `engagement_trend`, `submission_lateness_days`, `social_support_score`=6, `academic_pressure_score`=6, `extracurricular_participation`. **`social_support_score` and `academic_pressure_score` are constant 6 in every row.**

*Source: `02_audit_stress.py` → `02_stress_audit.txt` §6.*

## 2. Outcomes

Depression: `Depression`, Yes = 1,201/4,464 (26.90%). Stress: `stress_level_3class`, bins verified from `stress_level_scale` (`<4`, `4–6`, `≥7`, 0 violations). Main: class 2 vs 0+1 (49,640/99,181 = 50.05%); sensitivity: 1+2 vs 0 (89,930/99,181 = 90.67%). The threshold is data-derived, not clinical.

*Source: `03_outcome_checks.py` → `03_outcome_checks.txt` §§A–B.*

## 3. Leakage excluded (evidence, not assertion)

| Variable | Evidence | Excluded |
|---|---|---|
| `stress_level_scale` | reproduces `stress_level_3class` exactly (0 violations); AUC 1.000 | yes |
| `anxiety_score` | identical value vector to `stress_level_scale`, r=1.000 | yes |
| `depression_score` | exact transform 0.9 × scale | yes |
| `burnout_score` | exact transform 0.95 × scale | yes |
| `Health_condition` | `Critical` 634/634 depressed (100%), `Good` 0/1162 (0%) | yes |
| `at_risk` | exact rule `final_score_pct < 0.7*gpa_score_avg + 15` (0/99,181 mismatches) | yes |
| `needs_help_score` / `_band` | derived composite; 90.4% explained by the main predictors; band is a binning of the score | yes |
| `lms_active_days_ratio` | r=0.99999 with `lms_engagement_score`, VIF 79,892 | yes (duplicate) |

The `at_risk` and `needs_help_*` exclusions do **not** follow the AUC≥0.95 rule (their AUCs are 0.549 and 0.790). They are construct exclusions, logged as deviations from pre-registration. The `at_risk` rule was discovered in this review; `needs_help_score` is a bimodal composite that re-encodes score information.

*Source: `03_outcome_checks.py` → `03_outcome_checks.txt` §§C–F; `04_leakage_screen.py` → `04_leakage_screen.csv`; `11_review_corrections.py` → `11_review_corrections.txt` §C.*

## 4. Bivariate associations (selected)

Depression: In a Relationship vs Single OR 0.231; friend circle Yes vs No OR 0.607; CGPA OR 0.808 per 1 SD (p=1.6e-10); Rich vs Middle class OR 0.558. Gender (Male vs Female OR 1.035, p=0.617) and cost (OR 1.042 per SD, p=0.224) were not significant. 15/27 tests BH-significant.

Stress: deprivation 8.5 vs 2.0 OR 1.882 (57.29% vs 41.62%); first-generation 1 vs 0 OR 1.403; sleep OR 0.729 per 1 SD; final score OR 0.849 per 1 SD; gpa_score_avg OR 0.932 per 1 SD; study hours OR 1.239 per 1 SD. Gender, age, international status, study load and LMS engagement were not significant. 15/31 tests BH-significant.

*Source: `05_bivariate.py` → `05_bivariate_depression.csv`, `05_bivariate_stress.csv`, `05_bivariate.txt` §§A–C.*

## 5. Multivariable logistic regression

Depression: n=4,464 (1,201 events), pseudo-R²=0.114, AUC=0.727. Stress: n=99,181 (49,640 events), pseudo-R²=0.040, AUC=0.632.

| Model | Adjusted OR (95% CI) | Unit | p | Risk difference |
|---|---|---|---|---|
| Depression | 0.795 (0.740–0.853) | CGPA, per 1 SD (0.386) | 2.2e-10 | −3.79 pp |
| Depression | 0.679 (0.580–0.795) | friend circle, Yes vs No | 1.4e-06 | −6.89 pp |
| Depression | 0.217 (0.178–0.265) | In a Relationship vs Single | 2.6e-51 | −24.0 pp |
| Depression | 0.591 (0.500–0.698) | Male vs Female | 6.7e-10 | −9.03 pp |
| Stress | 0.748 (0.739–0.758) | sleep, per 1 SD (1.20 h) | <1e-300 | −6.81 pp |
| Stress | 1.684 (1.623–1.747) | deprivation 8.5 vs 2.0 | 1.0e-169 | +12.42 pp |
| Stress | 1.386 (1.351–1.423) | first-generation 1 vs 0 | 1.1e-131 | +7.67 pp |
| Stress | 0.712 (0.692–0.732) | final score, per 1 SD (23.6 pts) | 3.5e-125 | −7.98 pp |
| Stress | 1.148 (1.132–1.163) | study hours, per 1 SD (5.12 h) | 3.2e-88 | +3.26 pp |

**Socioeconomic deprivation was entered as a categorical variable** (`C(..., Treatment(reference=2.0))` in `07_multivariable_logistic.py` line 132), not as a numeric slope. It has only 3 distinct values {2.0, 5.0, 8.5}. Therefore OR 1.684 is **8.5 vs 2.0** and OR 1.276 is **5.0 vs 2.0** — category contrasts, not a per-unit dose-response. A linear sensitivity gives OR 1.083 per 1 index unit (1.077–1.089) and 1.222 per 1 SD; a linear term on 3 values is an assumption, and the LR test cannot reject it (χ²=0.05, df=1, p=0.815; AIC 132,031.8 categorical vs 132,029.8 linear). The categorical form is the main model.

*Source: `07_multivariable_logistic.py` → `07_logit_depression.csv`, `07_logit_stress_main.csv`, `07_model_fit.txt` §§A, D, G; `08_practical_importance.py` → `08_practical_*.csv`; `11_review_corrections.py` → `11_review_corrections.txt` §E, `11_ses_sensitivity.csv`.*

Collinearity: depression max VIF 1.85. Stress dropped `lms_active_days_ratio` (r=0.99999) and `first_assessment_score` (VIF 10.08, r=0.949 with protected `gpa_score_avg`); final max VIF 5.83. **`final_score_pct` survived (VIF 4.77) despite r=0.873 with `gpa_score_avg`**, because the loop stopped once max VIF fell below 10. R3 said a colliding redundant variable should be dropped; the VIF stopping rule overrode that intent. This is logged as a deviation and is the source of the artefact in §5a.

*Source: `06_multicollinearity.py` → `06_multicollinearity.txt` §§B, E, G, H.*

### 5a. Academic performance: both specifications

| Dataset | Measure | Specification | OR (95% CI) | Unit | p | Risk difference |
|---|---|---|---|---|---|---|
| Depression | CGPA | main | 0.795 (0.740–0.853) | per 1 SD (0.386) | 2.2e-10 | −3.79 pp |
| Stress | gpa_score_avg | with `final_score_pct` | 1.282 (1.243–1.322) | per 1 SD (18.0 pts) | 9.3e-56 | +5.85 pp |
| Stress | gpa_score_avg | without `final_score_pct` | 0.992 (0.970–1.014) | per 1 SD (18.0 pts) | 0.471 | −0.20 pp |

Removing the collinear variable makes the stress GPA effect null. The positive full-model OR is an artefact of holding final score constant; it is not evidence of a real risk factor, and it is not the basis of the verdict.

*Source: `11_review_corrections.py` → `11_review_corrections.txt` §B, `11_verdict_specs.csv`.*

Sensitivity, impossible rows only: excluding the 201 Single+Married rows (n=4,263, 1,153 events) leaves CGPA at 0.547 per 1 point (p=3.6e-10), Gender at 0.573 (p=3.0e-10), friend circle at 0.649 (p=1.6e-7), relationship at 0.203 (p=3.2e-46), and Married at 0.617 (p=0.015). No sign or significance change. The broader 387-row sensitivity (which also removes ambiguous Married+Bachelor rows) had made Married non-significant (0.697, p=0.115), so that coefficient depends on how ambiguous rows are handled.

*Source: `11_review_corrections.py` → `11_review_corrections.txt` §A2; `07_multivariable_logistic.py` → `07_model_fit.txt` §C.*

**Adding `at_risk`.** The main stress model cannot contain `at_risk`: it is an exact function of `gpa_score_avg` and `final_score_pct`, so the fit is unidentified (coefficient 40.3, SE 64.6; the OR is meaningless). In the estimable version — main model without `final_score_pct`, with `at_risk` — `at_risk` has OR 1.542 (1.488–1.598, 1 vs 0, p=3.5e-125), and no key coefficient changes sign or significance. `needs_help_score` likewise produces a degenerate fit (OR ≈8e13 per unit) and is not interpretable.

*Source: `11_review_corrections.py` → `11_review_corrections.txt` §C, `11_atrisk_sensitivity.csv`.*

## 6. Bivariate vs adjusted: every sign or significance change

All ORs in this section are **per 1 SD** for continuous variables and **level vs reference** for categoricals.

**Depression**

| Variable | Bivariate | Adjusted | Unit | Reading |
|---|---|---|---|---|
| Gender | 1.035 (p=0.617) | 0.591 (p=6.7e-10) | Male vs Female | sign change; suppression |
| Cost_without_study | 1.042 (p=0.224) | 1.474 (p=1.2e-12) | per 1 SD (6,639) | sign/meaning change; suppression |
| Age | 0.926 (p=0.024) | 1.011 (p=0.785) | per 1 SD (2.02 y) | sign change, loses significance |
| Living_style | 1.176 (p=0.017) | 0.970 (p=0.720) | Bachelor vs Family | sign change, loses significance |
| Family background | 1.152 (p=0.068) | 1.368 (p=0.0018) | Lower Middle vs Middle | gains significance |
| Marital status | 0.580 (p=0.018) | 0.689 (p=0.141) | Separated vs Unmarried | loses significance (n=120) |
| Current_semester | 0.961 (p=0.234) | 1.023 (p=0.553) | per 1 SD (2.58) | sign flip, both null (0.4 pp) |

Suppression list (non-significant bivariate → significant adjusted): **Gender, Cost_without_study, Family background (Lower Middle)**. Gender: 81.1% of males are Single vs 47.9% of females, and Single carries 35.9% vs 11.5% risk, so the raw male OR is inflated by relationship composition; adjustment reveals lower odds. Cost: mean spending rises with family background (6,264 → 11,372 → 19,276) while depression falls (30.6% → 27.7% → 17.6%), so between-family confounding masks a positive within-background association.

Explicit Gender/Cost table (reviewer-requested):

| Variable | Unit | Bivariate OR (95% CI) | p | Adjusted OR (95% CI) | p | Risk difference |
|---|---|---|---|---|---|---|
| Gender | Male vs Female | 1.035 (0.906–1.182) | 0.617 | 0.591 (0.500–0.698) | 6.7e-10 | −9.03 pp |
| Cost | per +1 currency unit | 1.000006 (0.999996–1.000016) | 0.224 | 1.000058 (1.000042–1.000075) | 1.2e-12 | +0.001 pp |
| Cost | per +1 SD (6,639) | 1.042 (0.975–1.112) | 0.224 | 1.474 (1.324–1.640) | 1.2e-12 | +7.09 pp |

**Stress** (per 1 SD unless stated)

- `gpa_score_avg`: 0.932 → 1.282, sign flip; artefact, null (0.992) without `final_score_pct`.
- `pass_rate`: 0.948 → 1.027, sign flip; +0.64 pp, trivial.
- `attendance_rate`: 0.956 → 1.026, sign flip; +0.60 pp, trivial.
- `missed_submissions_count`: 1.053 → 0.976, sign flip; −0.57 pp, trivial.
- `lms_engagement_score`: 0.984 → 1.015, sign flip; +0.34 pp, trivial.
- `tuition_up_to_date` (1 vs 0): 0.924 → 1.079, sign flip; +1.79 pp, trivial.
- `longest_inactivity_gap_days` (14 vs 4): 1.070 → 0.984, sign flip and loses significance; small effect removed.
- `admission_grade`: 0.953 → 1.010, sign flip and loses significance.
- `prior_qualification_grade`: 0.958 → 0.994, loses significance.
- `gpa_score_trend`: 1.013 → 1.007, loses significance.
- `scholarship_holder` (1 vs 0): 1.137 → 1.027, loses significance (p=0.055).
- `age` (1.008 → 0.999) and `study_load` (1.003 → 0.998): sign flips, both null.

*Source: `08_practical_importance.py` → `08_comparison_depression.csv`, `08_comparison_stress.csv`, `08_practical_importance.txt` §§A–C; `11_review_corrections.py` → `11_review_corrections.txt` §D, `11_gender_cost.csv`.*

## 7. Practical importance

Non-trivial (≥2 pp), quoted per 1 SD or category contrast: relationship status −24.0 pp, family Rich −14.4 pp, married −11.0 pp, male −9.0 pp, home divisions +4.8 to +9.6 pp, cost +7.1 pp per SD, friend circle −6.9 pp, CGPA −3.8 pp per SD; stress: deprivation +12.4 pp (8.5 vs 2.0) and +5.8 pp (5.0 vs 2.0), first-generation +7.7 pp, final score −8.0 pp per SD, sleep −6.8 pp per SD, study hours +3.3 pp per SD. The full-model GPA +5.9 pp is excluded as the artefact in §5a.

Significant but trivial (significant only because n is large): tuition +1.79 pp (1 vs 0), missed submissions −0.57 pp, pass rate +0.64 pp, attendance +0.60 pp, LMS +0.34 pp.

*Source: `08_practical_importance.py` → `08_practical_*.csv`, `08_practical_importance.txt` §D.*

## 8. Construct verdicts

| Construct | Verdict | Evidence |
|---|---|---|
| Academic performance | **Not supported (null in stress after removing the collinear variable)** | Depression CGPA OR 0.795 per SD (0.740–0.853), p=2.2e-10, −3.79 pp. Stress GPA OR 0.992 per SD (0.970–1.014; per 1 point 0.9995), p=0.471, −0.20 pp once `final_score_pct` is removed. The full-model 1.282 is the artefact. |
| Social support | **Not testable** | Stress `social_support_score` is constant 6; depression has no direct measure. `friend_circle` (Yes vs No OR 0.679, −6.89 pp) is a proxy and cannot set a verdict. |
| Academic pressure | **Not testable** | Stress `academic_pressure_score` is constant 6; depression has no pressure column. `study_hours_per_week` (OR 1.148 per SD, +3.26 pp) is a workload proxy, not pressure. |

The academic-performance verdict was previously written as "opposite directions"; that relied on the artefactual 1.282. Under the reduced specification the reason is a null in stress. Both specifications are shown in §5a.

*Source: `11_review_corrections.py` → `11_review_corrections.txt` §B, `11_verdict_specs.csv`; pre-registration in `logs/rerun_deepseek_agent_log.md` §2.*

## 9. Answer to the research question

No factor is consistently associated across both datasets. The files share only academic performance, gender and age. Academic performance is associated with lower odds of depression (OR 0.795 per SD) and null in stress (0.992 per SD) after the collinear variable is removed. Gender is associated with lower odds of depression (Male vs Female OR 0.591) and null in stress (`gender_encoded` 1 vs 0 OR 1.008, p=0.53; 2 vs 0 OR 1.038, p=0.42). Age is null in both (1.011 and 0.999 per SD). The cross-dataset consistency claim cannot be upheld.

Within each dataset: depression is dominated by social/relationship factors (relationship status, friend circle, family background, gender, home division) plus CGPA, AUC 0.727; stress by socioeconomic deprivation, sleep, final score, first-generation status and study hours, AUC 0.632. Stress pseudo-R² is 0.040, so "most important" means the largest of many small effects.

Reliability: leakage and constants were identifiable with certainty (exact algebra, exact rules, perfect separation). Substantive conclusions are stable across sensitivity analyses except the stress GPA coefficient (resolved by removing the collinear variable) and the depression marital coefficient (depends on ambiguous rows). Cross-dataset consistency is not supportable from these files.

*Source: `07_multivariable_logistic.py` → `07_model_fit.txt`; `11_review_corrections.py` → `11_review_corrections.txt` §§A2, B, C.*

## 10. Limitations

**The data look synthetic.** Eight constant padding columns; `anxiety_score` identical to the stress scale and the other scores exact multiples of it; a deterministic 3-class binning engineered to a 50/50 split; `at_risk` an exact arithmetic rule on two grade variables; scales on round grids (study hours 15–35, sleep 4–10, deprivation {2, 5, 8.5}); sequential IDs `dr2026_N`; constant `source_dataset`; `Health_condition` perfectly separating depression. These are generation artefacts.

Other limits: observational, so no causal claims; `gender_encoded` 0/1/2 has no documented meaning; `admission_grade` mixes scales (2.75–100); the stress threshold is data-derived; 201 depression rows are logically impossible and a further 147 are ambiguous; stress AUC 0.632 leaves most variation unexplained; the leakage screen was not blind (log §3); the R3 protection rule failed to remove the collinear partner `final_score_pct` (log §6); `needs_help_score` and `at_risk` are degenerate with the model matrix; no external validation.

## 11. Internal consistency check

`10_internal_consistency.py` recomputed 22 key numbers from the raw CSVs by a second route (2×2 ORs, GLM instead of Logit, bin reconstruction, counts, AME). All 22 passed. This is a recomputation cross-check, **not** external validation.

*Source: `10_internal_consistency.py` → `10_verification.txt`.*

## 12. Files

Scripts `src/rerun_deepseek_agent/01…11`; outputs `results/rerun_deepseek_agent/`; figures `fig_01…04.png`.
