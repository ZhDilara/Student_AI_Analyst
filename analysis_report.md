# Which factors are consistently linked to student mental health? An analysis with an AI agent

Dilara Zhanatbek · 20595 Business Analytics · Individual AI Project · December 2026

---

## Summary

- **Question.** Which factors are most consistently associated with student mental health across two educational datasets, and how reliably can an AI analyst identify them?
- **Hypothesis** (from `plan.md`). Academic performance, social support and academic pressure are the most consistent predictors.
- **Answer.** No factor is consistently associated with the outcome in both datasets. Academic performance is linked to lower odds of depression, but has no effect on stress once a collinear variable is removed. Social support and academic pressure cannot be tested: in the stress data they take the value 6 for every one of the 99,181 students, and the depression data have no direct measure of either.
- **Strongest associations within each dataset.** Depression: relationship status (−24 pp), family background (−14 pp), marital status (−11 pp), gender (−9 pp), friend circle (−7 pp). High stress: socioeconomic deprivation (+12 pp), final score (−8 pp), first-generation status (+8 pp), sleep (−7 pp).
- **Reliability of the AI analyst.** Two runs of the same question reached opposite conclusions on academic performance. Every number I checked was computed correctly; the errors were in method and interpretation, and were corrected only after human review.

---

## 1. Data

| | Depression dataset | Stress dataset |
|---|---|---|
| File | `data/raw/student_depression_dataset.csv` | `data/raw/student_stress_dataset.csv` |
| Rows × columns | 4,464 × 13 | 99,181 × 39 |
| Outcome | `Depression` = Yes | `stress_level_3class` = 2 (high stress) |
| Positive rate | 1,201 / 4,464 = **26.9%** | 49,640 / 99,181 = **50.0%** |
| Missing values, duplicates | none | none |
| Quality problems found | 201 rows both `Single` and `Married` (impossible); 42 rows with semester 0 | 8 constant columns, incl. `social_support_score` and `academic_pressure_score` (= 6 for all rows) |

The stress outcome is an exact recoding of `stress_level_scale` (< 4, 4–6, ≥ 7; 0 violations). The threshold is data-derived, not clinical. No rows were deleted; problem rows were tested in sensitivity analyses instead.

*Source: `src/rerun_deepseek_agent/01–03_*.py` → `results/rerun_deepseek_agent/01_depression_audit.txt`, `02_stress_audit.txt`, `03_outcome_checks.txt`.*

**The data appear synthetic.** Eight stress columns never vary; `anxiety_score` is identical to the stress scale and `depression_score` and `burnout_score` are exactly 0.9× and 0.95× of it; `at_risk` follows the exact rule `final_score_pct < 0.7 × gpa_score_avg + 15` (0 mismatches in 99,181 rows, confirmed by hand in Excel); the outcome is split almost exactly 50/50. The results therefore describe these files, not real students.

---

## 2. Method

The analysis was run twice with an AI agent (OpenCode). This report presents **run 2**, which corrects the problems found in run 1 (section 5 and `error_analysis.md`).

| Step | What was done | Why |
|---|---|---|
| Pre-registration | Measures for each hypothesis construct and the rules for "supported / not supported / not testable" were fixed **before** any model was fitted (log §2) | Prevents fitting the story to the results, a problem in run 1 |
| Leakage screen | Variables that reproduce or perfectly separate the outcome were excluded | `Health_condition`: Critical = 634/634 depressed, Good = 0/1,162; anxiety, depression and burnout scores are exact copies of the stress scale; `at_risk` and `needs_help_*` are derived from other predictors |
| Model | Multivariable logistic regression (statsmodels), one per dataset | Run 1 used one-variable-at-a-time screening, which hides confounding |
| Collinearity | Correlations and VIF; variables dropped at VIF > 10 | Four academic scores correlate at 0.76–0.95 |
| Practical size | Each odds ratio converted to a change in probability (percentage points, pp); effects under 2 pp labelled "significant but trivial" | With 99,181 rows almost every effect is statistically significant |
| Sensitivity | Stress outcome redefined (classes 1+2 vs 0); impossible rows removed; `at_risk` added; deprivation entered as linear | Checks whether conclusions depend on analyst choices |

Random seed 42. Scripts `src/rerun_deepseek_agent/01–11`, full prompt and every choice the agent made without asking in `logs/rerun_deepseek_agent_log.md`.

---

## 3. Results

### 3.1 Depression (n = 4,464, AUC 0.727, pseudo-R² 0.114)

| Factor | Adjusted OR (95% CI) | Change in probability | p |
|---|---|---|---|
| In a relationship vs single | 0.217 (0.178–0.265) | **−24.0 pp** | < 0.001 |
| Rich vs middle-class family | 0.360 | −14.4 pp | < 0.001 |
| Married vs unmarried | 0.495 | −11.0 pp | < 0.001 |
| Male vs female | 0.591 (0.500–0.698) | −9.0 pp | < 0.001 |
| Non-study spending, +1 SD (6,639) | 1.474 (1.324–1.640) | +7.1 pp | < 0.001 |
| Has a friend circle vs not | 0.679 (0.580–0.795) | −6.9 pp | < 0.001 |
| Lower-middle vs middle-class family | 1.368 | +5.7 pp | 0.002 |
| CGPA, +1 SD (0.39 points) | 0.795 (0.740–0.853) | −3.8 pp | < 0.001 |
| Home division (6 of 7 regions vs Dhaka) | 1.34 to 1.75 | +4.8 to +9.6 pp | < 0.05 |
| Age, semester, living style | ≈ 1 | < 1 pp | > 0.5 |

Relationship and family factors dominate. Gender and spending matter **only after adjustment**: on their own they show no association (gender OR 1.04, p = 0.62), because 81% of men are single compared with 48% of women, and being single carries much higher risk. One-variable screening, as in run 1, misses both.

*Source: `07_multivariable_logistic.py` → `07_logit_depression*.csv`; `08_practical_importance.py` → `08_practical_depression.csv`, `08_comparison_depression.csv`.*

### 3.2 High stress (n = 99,181, AUC 0.632, pseudo-R² 0.040)

| Factor | Adjusted OR (95% CI) | Change in probability | p |
|---|---|---|---|
| Deprivation index 8.5 vs 2.0 | 1.684 (1.623–1.747) | **+12.4 pp** | < 0.001 |
| Deprivation index 5.0 vs 2.0 | 1.276 | +5.8 pp | < 0.001 |
| Final score, +1 SD (23.6 points) | 0.712 (0.692–0.732) | −8.0 pp | < 0.001 |
| First-generation student | 1.386 (1.351–1.423) | +7.7 pp | < 0.001 |
| Sleep, +1 SD (1.2 hours) | 0.748 (0.739–0.758) | −6.8 pp | < 0.001 |
| Study hours, +1 SD (5.1 hours) | 1.148 (1.132–1.163) | +3.3 pp | < 0.001 |
| Tuition, attendance, pass rate, missed submissions, LMS | 0.98 to 1.08 | under 2 pp | < 0.001 to 0.034 |
| Gender, age, international, admission grade | ≈ 1 | < 1 pp | > 0.1 |

Five effects are both significant and practically meaningful. Five more are significant only because the sample is large: each changes the probability of high stress by less than 2 percentage points. The model explains little (pseudo-R² 0.04), so even the "important" factors leave most of the variation unexplained.

*Source: `07_multivariable_logistic.py` → `07_logit_stress_main*.csv`; `08_practical_importance.py` → `08_practical_stress.csv`.*

![Adjusted associations in percentage points](results/final_report/fig1_adjusted_effects_pp.png)

*Figure 1. Significant, non-trivial adjusted effects. Source: `src/final_report_figures.py` from `08_practical_*.csv`.*

### 3.3 Academic performance: the one construct testable in both datasets

![Academic performance under each specification](results/final_report/fig2_academic_performance_specs.png)

*Figure 2. Source: `src/final_report_figures.py` from `11_verdict_specs.csv`.*

In the depression data, higher CGPA goes with lower odds of depression (OR 0.795 per SD). In the stress data, the GPA result depends entirely on one modelling choice. With `final_score_pct` in the model (r = 0.87 with GPA), the GPA odds ratio is 1.28: higher grades appear to *raise* stress. Without it, the odds ratio is 0.99 (p = 0.47): no effect. The 1.28 is an artefact of holding a near-duplicate variable constant, not a real association. Correct conclusion: academic performance is related to depression but not to stress.

*Source: `11_review_corrections.py` → `11_verdict_specs.csv`, `11_review_corrections.txt` §B.*

### 3.4 Hypothesis verdicts (rules fixed before the results)

| Construct | Depression data | Stress data | Verdict |
|---|---|---|---|
| Academic performance | CGPA: OR 0.795, −3.8 pp | GPA: OR 0.99, p = 0.47 | **Not supported**: null in stress |
| Social support | no direct measure (`friend_circle` is only a proxy) | constant (6 for all rows) | **Not testable** |
| Academic pressure | no measure | constant (6 for all rows) | **Not testable** |

The hypothesis is not supported. Two of its three parts cannot be tested with these files, which is itself an important finding: the variables that look most relevant to the question carry no information.

---

## 4. Robustness

| Check | Result | Conclusion changes? |
|---|---|---|
| Stress outcome as classes 1+2 vs 0 (90.7% positive) | Deprivation 8.5 vs 2.0 OR 1.70, first-generation 1.50, sleep 0.75 per hour, AUC 0.657 | No: same factors, same directions |
| Remove the 201 impossible depression rows | CGPA, gender, friend circle, relationship: same sign and significance | No |
| Also remove 186 ambiguous rows (n = 4,077) | Married becomes non-significant (OR 0.697, p = 0.115) | Only for marital status: depends on how ambiguous rows are treated |
| Deprivation as a linear term | OR 1.083 per index point; LR test p = 0.815 | No: categorical and linear fit equally well |
| Add `at_risk` to the stress model | Model unidentified with `final_score_pct` (exact formula); without it, other effects unchanged | No |

*Source: `07_model_fit.txt` §C, F, F2; `11_review_corrections.txt` §A2, C, E.*

---

## 5. How reliable was the AI analyst?

| | Run 1 (big-pickle, little control) | Run 2 (DeepSeek, pre-registered rules) |
|---|---|---|
| Method | one variable at a time | multivariable logistic regression |
| Academic performance | "the clearest consistent factor" | not supported (null in stress) |
| Academic evidence in stress data | "six validated academic fields" | one construct; 4 scores correlate at 0.76–0.95 |
| Hypothesis | "partially supported", after adding a factor and a falsification rule post hoc | not supported; 2 of 3 constructs not testable |
| Effect size | correlations and Cramér's V, no threshold for practical size | percentage points; 5 stress effects flagged as trivial |
| Stress data | changed from 289,161 rows (6 sources, 0 of 36 predictors validated) to 99,181 rows (1 source) without explanation | the same 99,181-row file throughout |

**What was reliable:** arithmetic and data handling. Every number I recomputed by hand matched (section 6). Both agents found the obvious leakage (`Health_condition`, the copied scores).

**What was not:** choice of method, handling of collinearity, distinguishing significant from important, and keeping the hypothesis fixed. Run 2 also made errors of its own: its first verdict for academic performance relied on the 1.28 artefact, and its collinearity rule was written correctly in words but not applied in code. Both were corrected only after I reviewed the output. Full list and analysis: `error_analysis.md`.

---

## 6. Verification

| What | How | Against | Result |
|---|---|---|---|
| Depression rate by relationship status | Excel `COUNTIFS` formulas on the raw CSV | run 1 and run 2 reports | Single 1,007/2,803 = 35.9%, In a relationship 11.5%, overall 26.9%: match |
| `Health_condition` leakage | Excel formulas | agent's exclusion | Critical 634/634, Good 0/1,162: match |
| `at_risk` exact rule | Excel formula on all 99,181 rows, summed mismatches | run 2 finding | 0 mismatches: match |
| Same question, different model | run 1 vs run 2 | each other | conclusions differ (section 5) |
| Internal consistency | `10_internal_consistency.py` (written by the agent) | 22 key numbers via a second route | 22/22 pass; a consistency check, not independent |

*Evidence: `docs/manual_check/` (Excel files with formulas and screenshots).*

---

## 7. Limitations

- **Synthetic data.** Constant columns, exact algebraic relations and a 50/50 outcome split mean the findings say little about real students.
- **Observational design.** All results are associations, not causes.
- **Different outcomes.** Depression (yes/no) and high stress (a data-derived threshold) are different constructs, so "consistent across datasets" compares related, not identical, outcomes.
- **Undocumented coding.** `gender_encoded` (0/1/2), `Living_style` and the deprivation scale have no codebook.
- **Low explained variance** in the stress model (pseudo-R² 0.04).
- **Not fully blind.** Run 2 had read the run-1 data dictionary, which contained earlier conclusions; its leakage screen was a targeted confirmation rather than blind discovery.

---

## 8. Conclusion

Across these two datasets, no factor is consistently associated with student mental health. Academic performance is linked to depression but not to stress, and the two other hypothesised factors cannot be tested because their measures do not vary. Within each dataset the clearest associations are social and economic: relationship status, family background and friends for depression; deprivation, first-generation status and sleep for stress.

On the second half of the question, the AI analyst was a reliable calculator but an unreliable analyst. It computed every number correctly, but on its own it chose a weak method, counted one construct several times, treated significance as importance and adjusted the hypothesis after seeing the results. Pre-registering the rules, asking for a multivariable model with effect sizes, re-running the question in a fresh session and recomputing the headline numbers by hand changed the answer.

---

**Files.** Run 2 scripts: `src/rerun_deepseek_agent/`. Run 2 outputs and technical report: `results/rerun_deepseek_agent/` (`report.md`). Figures for this report: `src/final_report_figures.py` → `results/final_report/`. Run 1 (kept as evidence): `src/run1_bigpickle/`, `results/run1_bigpickle/`. Errors: `error_analysis.md`. Reflection: `reflection.md`.
