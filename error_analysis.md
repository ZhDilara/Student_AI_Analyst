# Error Analysis

**Project:** Analyst-on-Demand for Student Mental Health Datasets (20595 Business Analytics, Individual AI Project)
**Question (from `plan.md`):** Which factors are most consistently associated with student mental health outcomes across multiple educational datasets, and how reliably can an AI analyst identify them?

This document lists the errors found in the AI agent's work: where they were, how they were found, and how I analysed them. It covers two runs of the same question:

| Run | Model | Mode | Folders |
|---|---|---|---|
| Run 1 | `opencode/big-pickle` | agent, many sessions | `src/run1_bigpickle/`, `results/run1_bigpickle/reports/`, `results/run1_bigpickle/tables/`, `results/run1_bigpickle/figures/`, `mistakes.md` |
| Run 2 | DeepSeek V4.1 Flash Free | agent, one fresh session, pre-registered rules | `src/rerun_deepseek_agent/`, `results/rerun_deepseek_agent/`, `logs/rerun_deepseek_agent_log.md` |

**Who found each error.** Each error is labelled with how it was found: **agent** (the agent caught its own error), **manual** (I checked by hand in Excel), or **review** (found when I reviewed the outputs with a second AI assistant, Claude, used as a reviewer; see E12).

---

## 1. The headline result: two runs, opposite answers

| | Run 1 (big-pickle) | Run 2 (DeepSeek) |
|---|---|---|
| Academic performance | "the clearest consistent factor" across both datasets | **Not supported**: lower odds of depression, null in stress |
| Social support | "not established across datasets" | **Not testable** (constant in stress; no direct measure in depression) |
| Academic pressure | "not testable" | **Not testable** |
| Extra factor | "socioeconomic disadvantage" added as a supported component | not in the hypothesis, so not given a verdict |
| Method | bivariate screening only (correlation, Cramér's V) | bivariate + multivariable logistic regression |
| Overall answer | hypothesis "partially supported" | no factor is consistently associated across both datasets |

Same data, same question, opposite conclusions on the one construct that both runs could test. Most of the errors below explain why.

Sources: `results/run1_bigpickle/reports/final_report.md` §4.9, §8 (run 1); `results/rerun_deepseek_agent/report.md` §8–9 (run 2).

---

## 2. Errors in detail

### E1. Leakage: `Health_condition` looked like the strongest predictor of depression
- **Where:** Run 1, `results/run1_bigpickle/reports/dataset_inventory.md`; also re-detected in run 2 (`04_leakage_screen.csv`).
- **What:** `Health_condition` had Cramér's V = 0.813 with `Depression`, by far the strongest association.
- **How found:** agent (run 1 flagged perfect separation and excluded it). **Manual check in Excel** (`docs/manual_check/`): all 634 students with `Critical` are depressed (100%), all 1,162 with `Good` are not (0%).
- **Analysis:** a variable that predicts the outcome perfectly is almost certainly a re-coding of the outcome, not a cause or a risk factor. Accepting it would have made it the top "finding".
- **Lesson:** an unusually strong association is a reason to investigate, not to report.

### E2. The stress dataset changed between analyses, and the final report did not say so
- **Where:** Run 1. `results/run1_bigpickle/reports/stress_dataset_eda.md` analysed **289,161 rows from 6 sources** and found **0 of 36** predictors validated. `results/run1_bigpickle/reports/stress_blind_test.md`, which the final report relies on, analysed **99,181 rows from 1 source** (`dropout_risk_2026`) and found 12 validated predictors.
- **What:** in the 6-source file, `dropout_risk_2026` had 100,000 rows, so 819 rows also disappeared. The current raw file `data/raw/student_stress_dataset.csv` is dated 25 Nov 2026, 17:47.
- **How found:** review (comparing row counts across run-1 reports).
- **Explanation:** no project file records who replaced the file or why. There is no entry in `mistakes.md`, the run-1 reports describe each file as if it were the only version, and the reconstructed model log does not mention the change. I only noticed it when I compared row counts across the run-1 reports during review.
- **Analysis:** on the full data, nothing replicated across sources. The run-1 stress findings come from one source, which later turned out to be synthetic (E9). The final report presented them without this context.
- **Lesson:** record every change to `data/raw/` with a hash and a reason; the agent will not volunteer that its inputs changed.

### E3. Bivariate screening hid confounding (missed and false findings)
- **Where:** Run 1, `results/run1_bigpickle/reports/depression_full_screen.md` (bivariate only).
- **What:** two variables that look unrelated to depression on their own become strong once other variables are held constant (suppression), and others lose significance:

| Variable | Bivariate | Adjusted (run 2) |
|---|---|---|
| Gender (Male vs Female) | OR 1.035, p = 0.62 | **OR 0.591, p = 6.7e-10** |
| Cost_without_study (per SD) | OR 1.042, p = 0.22 | **OR 1.474, p = 1.2e-12** |
| Age (per SD) | OR 0.926, p = 0.024 | OR 1.011, p = 0.79 |
| Living_style (Bachelor vs Family) | OR 1.176, p = 0.017 | OR 0.970, p = 0.72 |

- **How found:** review (a multivariable model was requested for run 2). Run 2 explains the mechanism: 81% of men are Single vs 48% of women, and Single carries much higher depression risk, so the raw gender comparison is distorted.
- **Analysis:** run 1's ranking was internally correct but answered a weaker question. The agent never proposed adjusting for other variables on its own.
- **Lesson:** the agent does what the plan says, not what the data needs; the method has to be specified by the human.
- **Source:** `results/rerun_deepseek_agent/report.md` §6, `11_gender_cost.csv`.

### E4. Collinearity: one construct counted six times, and a coefficient that flips sign
- **Where:** Run 1 (`stress_blind_test.md`, "six academic fields validated") and run 2 (`07_logit_stress_main.csv`).
- **What:** `gpa_score_avg`, `final_score_pct`, `pass_rate` and `first_assessment_score` correlate at 0.76–0.95. Run 1 counted them as six independent pieces of evidence. In run 2 the GPA odds ratio went from 0.932 (bivariate) to **1.282** (adjusted, with `final_score_pct` in the model) and back to **0.992, p = 0.47** without it.
- **How found:** review, then confirmed by run 2's drop-one refit.
- **Analysis:** run 2 first gave the verdict "Not supported — opposite directions", based on the 1.282 that it had itself called an artefact. Its pre-registered rule R3 (protect GPA, drop the colliding variable) failed because the VIF loop stopped at VIF < 10 and `final_score_pct` (VIF 4.77, r = 0.873) survived. The verdict stays "Not supported", but the correct reason is "null in stress after removing the collinear variable".
- **Lesson:** a rule written in words is not a rule in code; check that the implementation does what the rule says.
- **Source:** `results/rerun_deepseek_agent/report.md` §5a, log §6.

### E5. Moving the goalposts: hypothesis drift and a post-hoc falsification rule
- **Where:** Run 1, `plan.md` and `results/run1_bigpickle/reports/final_report.md` §4.9–4.11.
- **What:** the hypothesis names academic performance, social support and academic pressure. The final report added "socioeconomic disadvantage" as a supported component, and the falsification criterion was written into `plan.md` after the results were known.
- **How found:** review (comparing `plan.md` with the verdict table).
- **Analysis:** this turned a hypothesis that was mostly not supported into "partially supported". In run 2 I required the agent to pre-register the measure for each construct and the verdict rules before it saw any result (log §2). With that in place, the answer changed.
- **Lesson:** the agent does not protect itself against fitting the story to the results; the human has to impose this discipline (cf. Alizadeh et al., 2026).

### E6. Statistical significance treated as importance
- **Where:** Run 1, `stress_blind_test.md`.
- **What:** with 99,181 rows almost everything is significant. `attendance_rate` (r = −0.023) explains about 0.05% of the variance; every q-value is 0.003, which is the floor of 500 permutations, not real precision.
- **How found:** review.
- **Analysis:** run 2 added a fixed rule: an effect under 2 percentage points is "significant but trivial" whatever the p-value. Tuition, attendance, pass rate, missed submissions and LMS engagement all fall in this group.
- **Source:** `results/rerun_deepseek_agent/report.md` §7.

### E7. Context contamination: "do not read" does not mean "not influenced"
- **Where:** Run 2, the plan before execution.
- **What:** I told the agent to ignore the "Role" column of `data/README.md`, which contains run 1's conclusions. Its plan still listed exactly that column's leakage candidates as "expected". Asked to explain, it admitted the list came from the column it had been told to ignore, because the file had already been read into its context.
- **How found:** review of the plan, then confirmed by the agent (log §3).
- **Analysis:** an instruction cannot remove text that is already in the context window. Run 2's leakage screen is therefore a targeted confirmation, not blind discovery. All exclusions were still re-derived from the CSVs.
- **Lesson:** to get an independent run, the files must not be readable, not just forbidden in the prompt.

### E8. Compaction and a unit-label bug
- **Where:** Run 2, after the session reached ~178k tokens and OpenCode compacted it.
- **What:** right after compaction, the agent found that it had reported the reduced-model GPA odds ratio 0.9995 as "per 1 SD" when it was per 1 point (per SD it is 0.992).
- **How found:** agent (while verifying its own report after compaction).
- **Analysis:** the number was right; the label was wrong, and the label is what a reader interprets. The brief warns that compaction loses details; a long session should be split into one task per session.

### E9. Data quality: the data are synthetic, and run 1 did not say so
- **Where:** both datasets.
- **What:**
  - stress: 8 constant columns (including `social_support_score` and `academic_pressure_score`, both always 6); `anxiety_score` identical to `stress_level_scale`; `depression_score` and `burnout_score` exactly 0.9× and 0.95× of it; `at_risk` an exact rule (`final_score_pct < 0.7 × gpa_score_avg + 15`, 0 mismatches in 99,181 rows).
  - depression: 201 rows are both `Single` and `Married`.
- **How found:** run 1 found the exact transforms (agent); the constant hypothesis columns, the `at_risk` rule and the impossible rows were found in run 2 (agent, after review prompts).
- **Analysis:** two of the three hypothesis constructs cannot be tested at all, because their only measures are constant. Excluding the 201 impossible rows changes nothing important, except that the `Married` coefficient depends on how ambiguous rows are handled (p = 0.015 vs 0.115).
- **Lesson:** findings from these files say little about real students.

### E10. Verification that was not independent, and a non-permitted model
- **Where:** Run 1, `src/run1_bigpickle/independent_rechecks.py`, `results/run1_bigpickle/tables/model_call_log.md`.
- **What:**
  - `independent_rechecks.py` was written by the same agent that did the analysis, so it checks consistency, not correctness.
  - The model log was reconstructed after the fact; prompts, outputs and model version were not recorded.
  - The model was `opencode/big-pickle`, which is not on the brief's list of permitted models.
- **How found:** review.
- **Analysis:** run 2 used a permitted model, logged the full prompt and every unrequested choice, and called its own check an "internal consistency check". The actual independent check is my manual recomputation (section 3).

### E11. Judgement presented as rule
- **Where:** Run 2, leakage exclusions.
- **What:** `at_risk` and `needs_help_*` were excluded "as derived labels" although their AUCs (0.549 and 0.790) do not meet the pre-registered leakage rule (AUC ≥ 0.95).
- **How found:** review; the agent then found that `at_risk` is an exact rule on two predictors, which makes any model containing all three unidentifiable.
- **Analysis:** the exclusion was right, but for a reason the agent found only when pushed. Logged as a deviation from pre-registration (log §6).

### E12. Errors in my own process
- **Reviewer error:** during review I suggested that the run-2 deprivation index had been entered as a number. The agent checked the code instead of agreeing: it had been entered as a category, so the original description was correct. A reviewer, human or AI, can also be wrong; the code is the reference.
- **Manual-check error:** my first Excel check gave 0.627 for "Single", because I divided by all students (2,803 / 4,464) instead of by Single students. The correct depression rate is 1,007 / 2,803 = 35.9%. I also first typed the numbers instead of computing them; I redid the table with formulas on the raw data.
- **Data handling:** I uploaded the project files, including the raw data, to a second AI assistant (Claude) for review. The data contain no personal information, but the brief allows only the listed models to touch the dataset, and Claude is not on that list. I disclose this here because the rule exists to protect the data, and I did not check it before uploading. Every number in the analysis comes from the OpenCode runs or my own Excel check; Claude also helped me structure and write the final documents (this error analysis, the analysis report and the reflection) and wrote the script that draws the two summary figures.

### E13. Tool and environment errors (run 1, minor)
SciPy missing; repeated PowerShell quoting errors in one-line Python commands; syntax errors and wrong verification strings in generated scripts. All were caught by the agent and fixed. They cost time but did not change any result. Details in `mistakes.md`.

---

## 3. Verification: what I checked, how, and against what

| Check | How | Against | Result |
|---|---|---|---|
| Depression rate by `Relationship_status` | Excel `COUNTIFS` on raw CSV | run 1 and run 2 reports | Single 35.9%, In a Relationship 11.5%, total 26.9%: matches |
| `Health_condition` leakage | Excel filter and `COUNTIFS` | run 1 inventory | Critical 634/634 Yes, Good 0/1,162 Yes: matches |
| Run 2 key odds ratios (Male 0.591, In a Relationship 0.217, friend circle 0.679, CGPA 0.795/SD, sleep 0.748/SD) | recomputed in a separate logistic regression during the Claude review (E12) | `results/rerun_deepseek_agent/report.md` | all match to 2–3 decimals |
| `at_risk` exact rule | recomputed | run 2 report | 0 mismatches |
| Re-run with another model | run 2 (DeepSeek) vs run 1 (big-pickle) | each other | conclusions differ; see section 1 |

Evidence: `docs/manual_check/manual_check_depression.xlsx`, `docs/manual_check/manual_check_stress.xlsx` and screenshots.

---

## 4. What this implies for relying on the agent

1. **Numbers were reliable; conclusions were not.** Every number I checked was computed correctly. The errors were in what was computed (method), what was compared (collinear variables, changed data) and how it was read (significance as importance, post-hoc hypothesis).
2. **The answer depends on the run.** Two models gave opposite conclusions on the same question (cf. Bertran et al., 2026; Kohler et al., 2026). One run is not a result.
3. **Discipline must come from the human.** Pre-registration, the triviality rule and the multivariable model all appeared only because I asked for them.
4. **Instructions are weaker than file access.** "Ignore this column" did not work; independence needs physically separated inputs and fresh sessions.
5. **Self-checks check consistency, not correctness.** A script written by the same agent confirms that it did what it intended, not that the intention was right.
