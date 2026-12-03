# Final Project Report: Student Mental Health Analyst-on-Demand

## 1. Scope and Grading Alignment

This final report answers the research question in `plan.md` using the completed analysis files in `results/`, the data dictionary in `data/README.md`, the reconstructed model audit log in `results/tables/model_call_log.md`, the independent recomputation report in `results/tables/independent_rechecks.md`, and the process record in `mistakes.md`. The project brief was reviewed first; its assessment axes are reproduced here so the final submission explicitly maps to them.

### 1.1 Grading criteria from `project_brief.pdf`

| Axis | Weight | Where this report satisfies it |
| --- | ---: | --- |
| Analysis: the analysis fits the data and the question, and results are interpreted correctly | 50% | Sections 4, 5, and 10 answer the research question with dataset-specific and cross-dataset evidence, keep interpretations associational, and separate validated evidence from leakage and unsupported categories. |
| Reflection: what went wrong, why, and what it implies for relying on the agent next time | 30% | Section 6 documents tool failures, analytical mistakes, scope failures, verification failures, and concrete lessons for future use of the agent. |
| Verification: what was checked, how, and against what; evidence that outputs were tested rather than accepted | 20% | Section 7 lists checks, methods, comparison baselines, hashes, independent recomputation evidence, and failed checks that were corrected. |

Decision: the brief states that only the final project is graded. This report therefore consolidates earlier session outputs rather than treating them as separately graded deliverables.

### 1.2 Source and script provenance

Every analytical number in this final report is traced to a file in `results/`. `data/README.md` supplies raw-column documentation, `results/tables/model_call_log.md` supplies a reconstructed audit trail, `plan.md` supplies the question and falsification rule, and `mistakes.md` supplies process and failure evidence. The brief weights and assessment wording come from `project_brief.pdf`.

| Evidence source | Generator / evidence route | Role in this final report |
| --- | --- | --- |
| `results/reports/depression_full_screen.md` | `src/depression_full_screen.py` | Depression data quality, target, leakage, ranked associations, and validation evidence. |
| `results/reports/stress_blind_test.md` | `src/stress_blind_test.py` | Stress data quality, target, leakage, ranked associations, and validation evidence. |
| `results/reports/cross_dataset_comparison.md` | `src/cross_dataset_comparison.py` | Harmonized comparison, reliability assessment, and cross-dataset answer. |
| `results/tables/depression_full_screen_summary.json` | `src/depression_full_screen.py` | Machine-readable depression summary used by the generator and by the independent recheck. |
| `results/tables/stress_blind_test_summary.json` | `src/stress_blind_test.py` | Machine-readable stress summary used by the generator and by the independent recheck. |
| `results/tables/independent_rechecks.md` | `src/independent_rechecks.py` | Independent recomputation of counts, prevalence, target-rule agreement, and all validated effect sizes from raw CSVs. |
| `results/tables/model_call_log.md` | Reconstructed from current runtime metadata, generated artifacts, timestamps, `mistakes.md`, and prior reports | Partial model audit trail; explicitly not native telemetry. |
| `data/README.md` | Compiled from observed raw values and completed analysis reports | Column meanings, types, units/coding, roles, and uncertainty notes. |
| `plan.md` | Project plan; falsification criterion added after the brief audit | Research question, objective, hypothesis, methodology, and falsification rule. |
| `mistakes.md` | Maintained failure and verification register | Reflection, correction history, and known process gaps. |

Traceability decision: major findings in Sections 4.2–4.9 are tied to their generating script and report; the new process evidence in Sections 3, 6, 7, and 9 is tied to the named files above. Where the audit trail is reconstructed rather than native, that limitation is stated instead of being treated as full verification.

Integrity references copied from `results/reports/cross_dataset_comparison.md`:

| Item | SHA-256 | Role |
| --- | --- | --- |
| Depression raw dataset | `563cf3a1890312822244bd4a6f12c2d78318cb7036e063b3d0c97a358c690556` | Raw-file integrity reference in the depression full-screen report. |
| Stress raw dataset | `a424ec0cd0d436ee4e9ad8ba7f4739208dee2cebd8899d0f4496ea2ddb73bef9` | Raw-file integrity reference in the stress blind-test report. |
| Depression report input to comparison | `d5c25b13e55a6569027f6f87b35bf3abfdc26e2771f5b88a0cc54c1f16d52690` | Report hash recorded by the comparison generator. |
| Stress report input to comparison | `232c40e4fd8b2e358b662f11060e21d82974b3befe53c948e75241070645ac70` | Report hash recorded by the comparison generator. |

## 2. Pre-Writing Audit: Section Mapping

Before drafting this final report, the supplied reports and logs were mapped to the three grading axes.

| Source | Section(s) | Grading axis | Why it maps there |
| --- | --- | --- | --- |
| `plan.md` | Research Question, Project Objective, Hypothesis, Methodology | Analysis | Defines what was analysed and what the analyst was expected to test. |
| `plan.md` | Evaluation Criteria | Analysis / Verification | Lists analytical accuracy, consistency, interpretability, human verification, and reliability. |
| `results/reports/depression_full_screen.md` | Dataset Summary, Data Quality Assessment, Target Variable Identification, Variable Domains, Unified Schema Mapping, Leakage, Statistical Evidence, Top Validated Predictors, Predictor Band Tables, Visualizations, Final Findings | Analysis | Contains the dataset description, target detection, screening, ranking, and substantive interpretation. |
| `results/reports/depression_full_screen.md` | Assumptions, Analytical Decisions, Uncertainties and Limitations, Unsupported Conclusions / Flags | Reflection | Explains choices, limitations, and what must not be concluded. |
| `results/reports/depression_full_screen.md` | Verification Notes | Verification | Records row/column checks, header checks, missing-value checks, target counts, leakage check, output-path check, and raw hash. |
| `results/reports/stress_blind_test.md` | Dataset Summary, Data Quality Assessment, Target Variable Identification, Variable Domains, Unified Schema Mapping, Leakage, Statistical Evidence, Top Validated Predictors, Visualizations, Final Findings | Analysis | Contains the stress dataset description, target detection, screening, ranking, and interpretation. |
| `results/reports/stress_blind_test.md` | Assumptions, Analytical Decisions, Uncertainties and Limitations, Unsupported Conclusions / Flags | Reflection | Records assumptions, choices, uncertainty, and unsupported interpretations. |
| `results/reports/stress_blind_test.md` | Verification Notes | Verification | Records independent count checks, header checks, missingness checks, target counts, target-threshold agreement, and raw hash. |
| `results/reports/cross_dataset_comparison.md` | Executive Summary, Dataset and Data Quality Comparison, Target Variable Comparison, Validated Predictor Comparison, Predictor-Domain Comparison, Leakage Comparison, Mapping Table, Shared Categories, Hypothesis Assessment, Direct Answer | Analysis | Synthesizes factors across the two datasets and answers the research question. |
| `results/reports/cross_dataset_comparison.md` | AI Analyst Reliability Evaluation, Succeeded, Failed or Limited, Limitations and Unsupported Conclusions / Flags, Analytical Decisions | Reflection | Evaluates what the agent did well, what failed, why confidence differs by claim type, and what should change next time. |
| `results/reports/cross_dataset_comparison.md` | Scope, Inputs, and Decision Rules, Verification Notes, Missing-Value Coverage | Verification | Records source hashes, 18 source assertions, raw hashes, missing-value coverage, and the boundary that no raw statistics were recomputed in the comparison. |
| `mistakes.md` | Tool / Environment Issues, Analytical Mistakes, Lessons for Future AI Analysts, dated failure entries | Reflection | Records what went wrong, why, how it was found, and the lesson, including the later regex and quoting failures found during new verification work. |
| `mistakes.md` | Verification paragraphs inside dated entries | Verification | Shows how specific failures were detected and corrected, including exact-match correlation rechecks and source-string corrections. |
| `plan.md` | Falsification Criterion | Analysis / Reflection | Supplies the explicit condition that would weaken the hypothesis and allows a bounded verdict in Section 4.11. |
| `data/README.md` | Scope and Assumptions, Role Definitions, per-dataset column tables, explicit uncertainties | Analysis / Reflection | Documents every raw column, units/coding where inferable, and role assignments with uncertainty. |
| `results/tables/model_call_log.md` | Scope, Model Identity, Reconstructed Model Call / Artifact Log, Explicit Uncertainties | Reflection / Verification | Records available model identity and reconstructed artifacts while marking version, prompts, outputs, and exact call boundaries as unverified. |
| `results/tables/independent_rechecks.md` | Scope, Inputs and Provenance, dataset checks, maximum differences, final result, limitations | Verification | Provides a named script-generated artifact that recomputes reported point estimates directly from raw files. |
| `results/reports/final_report_review.md` | Overall Score Estimate, Missing Elements, Recommended Improvements, Final Assessment | Reflection / Verification | Identified evidence gaps that were subsequently addressed and the gaps that remain. |

## 3. Missing Evidence Required by the Brief

The following evidence was checked against the named files and the project folder. Items marked missing are not claimed as satisfied.

| Brief expectation | Status | Evidence checked | Consequence for this final report |
| --- | --- | --- | --- |
| `plan.md` contains question, theory, and the result that would prove the theory wrong | Satisfied after correction | `plan.md` now contains question, objective, hypothesis, methodology, evaluation criteria, and an explicit Falsification Criterion at lines 34–36. | Section 4.11 applies the rule rather than merely listing it. The rule was added after the brief audit, so it is not presented as pre-registered. |
| `data/README.md` naming every column, meaning, and units, and named in `AGENTS.md` | Partial | `data/README.md` documents all 13 depression and 39 stress columns with meaning, type, units/coding where inferable, role, and uncertainty. `AGENTS.md` does not currently name this file. | Definitions and units are now documented with explicit uncertainty; the brief's `AGENTS.md` naming requirement remains unmet. |
| Model name and version, prompt, and output logged for every model call | Partial / reconstructed | `results/tables/model_call_log.md` records model name `big-pickle`, exact ID `opencode/big-pickle`, purposes, artifact groups, approximate times, and uncertainties. Version, exact prompts, exact outputs, call boundaries, and historical per-call identity are not verified. | The report has an audit trail, but I am not sure which model version produced every earlier output. It does not claim native per-call logging. |
| Headline number recomputed without the agent | Satisfied for point estimates | `src/independent_rechecks.py` generated `results/tables/independent_rechecks.md`, which recomputes counts, prevalence, target-rule agreement, and all 18 validated effect sizes directly from raw CSVs. Maximum absolute difference is `0.000000000000`. | Verification no longer relies only on source prose for the reported point estimates. Bootstrap intervals, q-values, and split-half replication were not recomputed by this script. |
| Main analysis run twice: workflow step-by-step and autonomous agent, with choices listed | Partial | Multiple reports exist and Analytical Decisions sections list choices, but they are not explicitly labelled as the required workflow/agent pair. | The report consolidates visible choices but does not claim the brief's exact two-mode replication was documented. |
| Same question re-run in a fresh session or with another free model, differences explained | Missing | No fresh-session or alternative-model rerun file is present. Reliability assessment uses the two dataset reports, comparison outputs, and independent recheck instead. | Model-to-model and session-to-session reliability remain unmeasured. |
| Codebook with categories and hand-labelled examples if a model labels text | Not applicable | This project is Analyst-on-Demand (`plan.md`), not text labelling. | No codebook is required for this chosen project type. |
| Visual inspection of generated figures | Missing / agent limitation | `mistakes.md` and the analysis reports state figures were checked for existence and size but not visually inspected by the agent. | Figure content is referenced as evidence trail, but visual layout and aesthetics need human review. |
| Numbered scripts in `src/` and a `data/derived/` folder | Partial | Scripts exist in `src/`, including `src/independent_rechecks.py`, but filenames are not numbered and no `data/derived/` folder appears in the folder listing. | Reproducibility is supported by scripts, seeds, hashes, tables, and the independent recheck script, but the exact requested layout is incomplete. |

Decision: the added data dictionary, falsification criterion, reconstructed model log, and independent recomputation materially strengthen process evidence. The remaining gaps reduce confidence in model-to-model reliability, exact audit trails, figure inspection, and exact layout compliance. They do not invalidate the statistical tables that were independently checked inside the source reports and rechecked from raw files for point estimates.

## 4. Analysis: Fitting the Data and the Question

### 4.1 Research question

The research question in `plan.md` is:

> Which factors are most consistently associated with student mental health outcomes across multiple educational datasets, and how reliably can an AI analyst identify them?

The analysis fits this question because it uses two educational datasets with different mental-health outcomes, identifies targets automatically, ranks non-leakage associations, compares harmonized construct categories, and evaluates the reliability of the analyst at each stage.

### 4.2 Dataset and cleaning summary

| Item | Depression dataset | Stress dataset |
| --- | ---: | ---: |
| Rows before cleaning | 4,464 | 99,181 |
| Rows after cleaning | 4,464 | 99,181 |
| Rows removed | 0 | 0 |
| Columns | 13 | 39 |
| Missing cells after standardization | 0 | 0 |
| Exact duplicate rows | 0 | 0 |
| Source-label column | None available | 1: `dropout_risk_2026` |

Source: `results/reports/depression_full_screen.md` and `results/reports/stress_blind_test.md`; scripts `src/depression_full_screen.py` and `src/stress_blind_test.py`.

Decision: no rows were removed in either dataset because all cells were complete and no exact duplicate rows were found. This is a cleaning decision, not a claim that the datasets are representative.

### 4.3 Target identification and interpretation

| Dataset | Target | Positive class | Positive prevalence | Target evidence |
| --- | --- | --- | ---: | --- |
| Depression | `Depression` | `Yes` | 1,201/4,464 (26.9%) | Binary label; no source scale found, so no threshold reconstruction was possible. |
| Stress | `stress_level_3class` | `2` | 49,640/99,181 (50.0%) | Positive class exactly reproduced from `stress_level_scale >= 7` with 100.00% agreement. |

Source: `results/reports/depression_full_screen.md`, `results/reports/stress_blind_test.md`, and `results/reports/cross_dataset_comparison.md`.

Interpretation: both were treated as mental-health outcomes, but not as the same outcome. Agreement across datasets therefore means similar direction across related constructs, not replication of an identical endpoint. The stress threshold is data-derived, not clinical.

### 4.4 Method used for ranking and validation

Both source analyses used bivariate, unadjusted associations:

- Point-biserial correlation for numeric predictors.
- Cramer's V for categorical predictors.
- Bootstrap intervals: 500 resamples.
- Permutation p-values: 500 resamples.
- Seed: `20261125`.
- Benjamini-Hochberg correction across screened variables.
- Validation rule: complete data, n>=30, bootstrap interval excluding zero, q<0.05, no leakage flag, and split-half replication.
- Depression split halves: deterministic hash of row position because no stable student identifier existed.
- Stress split halves: deterministic hash of `student_id`.
- Depression categorical replication: Cramer's V in both halves plus non-negative rank agreement of category depression rates.

Source: `results/reports/depression_full_screen.md` and `results/reports/stress_blind_test.md`.

Interpretation: this validates statistical presence and stability under the stated rule. It does not establish causation, clinical validity, or predictive accuracy.

### 4.5 Leakage and derived-variable handling

| Dataset | Variable | Evidence | Decision |
| --- | --- | --- | --- |
| Depression | `Health_condition` | `Critical` = 100.0% positive; `Good` = 0.0% positive; Cramer's V = 0.813 | Excluded as leakage or a derived outcome. |
| Stress | `stress_level_scale` | Exact source of `stress_level_3class`; 100.00% agreement | Not used as predictor. |
| Stress | `anxiety_score` | Exact transform of stress scale; r = +1.000 | Excluded as co-outcome. |
| Stress | `depression_score` | Exactly 0.9 x stress scale; r = +1.000 | Excluded as co-outcome. |
| Stress | `burnout_score` | Exactly 0.95 x stress scale; r = +1.000 | Excluded as co-outcome. |
| Stress | `needs_help_score` / `needs_help_band` | Derived help-need representation; threshold agreement 100.0% | Excluded. |
| Stress | `at_risk` | Correlated with `final_score_pct` at -0.899 | Excluded as derived risk label. |
| Stress | `final_score_pct` | Overlaps academic outcome and at-risk derivation | Retained with caution. |

Source: `results/reports/depression_full_screen.md`, `results/reports/stress_blind_test.md`, and `results/reports/cross_dataset_comparison.md`.

Interpretation: the largest apparent associations were not accepted at face value. This materially changed the final ranked predictors by removing circular or co-outcome variables.

### 4.6 Validated depression findings

| Rank | Predictor | Domain | Measure | Effect | 95% CI | q |
| ---: | --- | --- | --- | ---: | --- | ---: |
| 1 | `Relationship_status` | social | Cramer's V | +0.264 | [+0.240, +0.287] | 0.003 |
| 2 | `Marital_status` | demographic | Cramer's V | +0.153 | [+0.130, +0.175] | 0.003 |
| 3 | `friend_circle` | social | Cramer's V | +0.103 | [+0.074, +0.137] | 0.003 |
| 4 | `CGPA` | academic | point-biserial r | -0.096 | [-0.129, -0.066] | 0.003 |
| 5 | `Family_background` | socioeconomic | Cramer's V | +0.093 | [+0.066, +0.120] | 0.003 |
| 6 | `Home_division` | demographic | Cramer's V | +0.090 | [+0.069, +0.123] | 0.003 |

Source: `results/reports/depression_full_screen.md`; script `src/depression_full_screen.py`.

Interpretation:

- Higher depression prevalence was observed for `Single` (35.9%) than `In a Relationship` (11.5%).
- Higher depression prevalence was observed for `Unmarried` (30.1%) than `Married` (12.0%).
- Higher depression prevalence was observed for `No` friend circle (34.3%) than `Yes` (24.0%).
- Mean CGPA was lower in the positive class (3.35) than in the negative class (3.44).
- `Lower Middle class` had higher prevalence (30.6%) than `Rich class` (17.6%).
- `Home_division` showed regional variation, with `Rangpur` at 32.0% and `Dhaka` at 22.4%.

Decision: Cramer's V is unsigned, so direction was read from category prevalence tables, not from the effect-size statistic itself.

### 4.7 Validated stress findings

| Rank | Predictor | Domain | Effect | 95% CI | q |
| ---: | --- | --- | ---: | --- | ---: |
| 1 | `sleep_hours_per_day` | behavioural | -0.155 | [-0.161, -0.149] | 0.003 |
| 2 | `socioeconomic_deprivation_index` | socioeconomic | +0.121 | [+0.114, +0.127] | 0.003 |
| 3 | `study_hours_per_week` | behavioural | +0.106 | [+0.100, +0.112] | 0.003 |
| 4 | `first_generation` | socioeconomic | +0.083 | [+0.077, +0.089] | 0.003 |
| 5 | `final_score_pct` | academic | -0.082 | [-0.088, -0.076] | 0.003 |
| 6 | `gpa_score_avg` | academic | -0.035 | [-0.041, -0.029] | 0.003 |
| 7 | `first_assessment_score` | academic | -0.034 | [-0.040, -0.028] | 0.003 |
| 8 | `scholarship_holder` | socioeconomic | +0.032 | [+0.026, +0.038] | 0.003 |
| 9 | `pass_rate` | academic | -0.027 | [-0.033, -0.020] | 0.003 |
| 10 | `missed_submissions_count` | behavioural | +0.026 | [+0.019, +0.032] | 0.003 |
| 11 | `admission_grade` | academic | -0.024 | [-0.030, -0.018] | 0.003 |
| 12 | `attendance_rate` | academic | -0.023 | [-0.029, -0.016] | 0.003 |

Source: `results/reports/stress_blind_test.md`; script `src/stress_blind_test.py`.

Interpretation: high stress was associated with less sleep, higher deprivation, more study hours, first-generation status, lower academic scores, scholarship status, lower pass rate, more missed submissions, lower admission grade, and lower attendance. These are bivariate associations and must not be read as causal effects.

### 4.8 Cross-dataset factor consistency

| Domain | Depression validated n | Stress validated n | Interpretation |
| --- | ---: | ---: | --- |
| Academic | 1 | 6 | Both datasets |
| Behavioural | 0 | 3 | Stress only |
| Demographic | 2 | 0 | Depression only |
| Social | 2 | 0 | Depression only |
| Socioeconomic | 1 | 3 | Both datasets |

Source: `results/reports/cross_dataset_comparison.md`; script `src/cross_dataset_comparison.py`.

Conclusion from the comparison:

- **Academic performance** is the clearest consistent factor: lower CGPA was associated with depression, and several lower academic-performance measures were associated with high stress.
- **Socioeconomic disadvantage** is moderately consistent: `Family_background` was associated with depression, while deprivation and first-generation status were associated with high stress. Scholarship status was a weaker and mixed proxy.
- **Social and marital connection** were important in depression but could not be corroborated in stress because the stress social-support field was constant.
- **Behavioural sleep/study variables** were important in stress but absent from the depression schema.
- **Geographic and demographic variables** such as `Home_division` were depression-specific.
- **Mental-health score fields** were co-outcomes or derived fields and were excluded rather than treated as predictors.

Decision: effect magnitudes were not directly compared numerically because Cramer's V and point-biserial r are different scales and the outcomes differ.

### 4.9 Hypothesis assessment from `plan.md`

| Hypothesis component | Evidence | Verdict |
| --- | --- | --- |
| Academic performance | Validated in both: `CGPA` in depression; six academic fields in stress. | Partially supported. |
| Socioeconomic disadvantage | Validated in both: `Family_background` in depression; deprivation and first-generation in stress. | Partially supported. |
| Social support | Validated social proxies in depression full screen; stress social field constant. | Not established across datasets. |
| Academic pressure | No depression variable; stress `academic_pressure_score` constant at 6. | Not testable. |

Source: `results/reports/cross_dataset_comparison.md`; script `src/cross_dataset_comparison.py`.

### 4.10 Data documentation process

`data/README.md` documents all 52 raw columns: 13 in the depression file and 39 in the stress file. For each column it records the field name, inferred meaning, variable type, observed units or coding where available, analytic role (`predictor`, `target`, `metadata`, or `leakage candidate`), and evidence/uncertainty notes.

Decision: the dictionary was compiled from observed raw values and completed analysis reports because no authoritative codebook was supplied. It does not silently convert inferred meanings into verified facts. Ambiguous fields such as `gender_encoded`, `first_generation`, `scholarship_holder`, `at_risk`, `Living_style`, `Health_condition`, and `Cost_without_study` are explicitly marked uncertain. The dictionary confirms the analysis roles used in Sections 4.3 and 4.5; it does not change the validated predictor set.

Source: `data/README.md`; supporting reports `results/reports/depression_full_screen.md`, `results/reports/stress_blind_test.md`, and `results/reports/cross_dataset_comparison.md`.

### 4.11 Falsification criterion and verdict

The criterion added to `plan.md` states that the hypothesis would be weakened if academic-performance, social-support, or academic-pressure constructs failed to validate across datasets, or if the direction of observed associations was inconsistent between datasets.

| Criterion component | Evidence | Verdict |
| --- | --- | --- |
| Academic performance validates across datasets | `CGPA` validated for depression; six academic fields validated for stress, all with lower performance associated with the positive class. | Supported at construct level, not identical-variable level. |
| Social support validates across datasets | Relationship, marital, and friend-circle proxies validated for depression; stress `social_support_score` was constant and could not validate. | Not established across datasets. |
| Academic pressure validates across datasets | No depression field; stress `academic_pressure_score` was constant. | Not testable. |
| Direction consistency where comparable | Depression `CGPA` and stress academic-score fields point in the same lower-performance direction. Socioeconomic disadvantage also points consistently toward the positive class where comparable. | Consistent for available comparisons, but not a harmonized replication. |

Verdict: the hypothesis is **partially supported and partially weakened**. Academic performance and socioeconomic disadvantage survived the falsification check at construct level; social support and academic pressure did not establish cross-dataset evidence. Because the rule was added after the brief audit, it is a transparent corrective design step, not a pre-registered test.

Source: `plan.md` lines 34–36; `results/reports/cross_dataset_comparison.md`; script `src/cross_dataset_comparison.py`; point estimates rechecked in `results/tables/independent_rechecks.md`.

## 5. Reliability Assessment: How Reliably Can the Agent Identify the Factors?

| Dimension | Rating | Evidence | Caveat |
| --- | --- | --- | --- |
| Target identification | High | Stress target auto-detected among candidates and verified at 100.00%; depression target auto-detected by keyword rule. | The two targets are different outcomes. |
| Data documentation | Moderate-high | `data/README.md` documents all 52 raw columns with type, units/coding where inferable, role, and uncertainty. | No authoritative codebook; `AGENTS.md` does not currently name the README. |
| Data-quality auditing | High | Both reports give row counts, per-column missingness, duplicates, and verification notes; independent recheck reproduced counts and prevalence. | Unequal schema breadth remains. |
| Statistical screening | High | Both use 500 bootstrap and 500 permutation resamples, BH correction, leakage exclusion, and split-half replication. | Depression split-half basis and categorical replication rule differ from stress. |
| Leakage detection | High | `Health_condition` excluded by full-screen rule; stress exact transforms and derived fields excluded. | Derived-variable judgment still requires human review. |
| Independent point-estimate verification | High | `src/independent_rechecks.py` recomputed 18 validated effects plus counts and prevalence from raw files; maximum difference was `0.000000000000`. | CIs, q-values, and split-half replication were not recomputed by that script. |
| Cross-dataset harmonization | Moderate | Both analyses screened full schemas and reported validated non-leakage predictors; falsification criterion applied in Section 4.11. | Mapping is post hoc; outcomes and variable coverage still differ. |
| Causal discipline | High | Both reports reject causal and predictive claims. | The word predictor remains descriptive. |
| Reproducibility | Moderate-high | Scripts, seeds, hashes, verification tables, figures, data dictionary, and independent recheck script are present. | Full-screen depression analysis was added after the original limited EDA; layout is not numbered. |
| Model audit trail | Partial | `results/tables/model_call_log.md` records model name/ID, reconstructed artifacts, approximate times, and explicit uncertainty. | Version, prompts, outputs, call boundaries, and historical per-call identity are not verified. |
| Predictive validity | Not assessed | No predictive model was fitted. | No accuracy, calibration, or out-of-sample evidence. |
| Overall reliability | Moderate-high, with stronger process evidence | Reliable category-level factor identification after full-screen correction; independent point estimates now rechecked from raw data. | Low confidence for variable-level generality, identical-outcome replication, prediction, causation, exact model audit trail, and model-to-model reliability. |

Source: `results/reports/cross_dataset_comparison.md`; script `src/cross_dataset_comparison.py`; `data/README.md`; `results/tables/model_call_log.md`; `results/tables/independent_rechecks.md`; script `src/independent_rechecks.py`.

Final reliability judgement: the agent was reliable at finding stable, non-leakage associations within each dataset and moderately reliable at identifying consistent categories across datasets. The added data dictionary, falsification check, reconstructed model log, and independent raw-data recheck raise confidence that the reported point estimates and process record were tested rather than accepted. Reliability remains limited for causal, predictive, identical-outcome, exact-model-audit, and model-to-model generalization because those checks are absent or partial.

## 6. Reflection: What Went Wrong, Why, and What It Implies

### 6.1 Mistake and limitation register

| What went wrong | Why it went wrong | How it was found | Implication for relying on the agent next time |
| --- | --- | --- | --- |
| SciPy dependency was unavailable. | The agent assumed a library existed before execution. | Analysis could not run with the original implementation. | Verify library availability before designing the analysis around it. |
| PowerShell stripped embedded double quotes. | Shell-specific quoting was not handled correctly. | A Python verification one-liner failed before reading data. | Use stable quoting patterns and compile-check commands. |
| `Health_condition` looked like the strongest depression predictor. | Perfect separation can reflect leakage or a derived outcome. | `Critical` was 100.0% positive and `Good` was 0.0% positive. | Treat unusually strong associations as a leakage investigation trigger. |
| Generated figures could not be visually inspected by the agent. | The environment did not support image input to the model. | Attempted image inspection failed; only existence and size could be checked. | A human must visually inspect figures before publication. |
| `src/stress_blind_test.py` contained a placeholder bug. | Dead code attempted to subscript a boolean. | Compile/runtime review caught the invalid expression. | Remove placeholder code and compile before execution. |
| LMS engagement fields were initially classified as demographic. | Keyword rules matched the wrong concept. | Review of variable meaning showed engagement is behavioural. | Use explicit domain overrides where terminology is ambiguous. |
| The original depression EDA screened only five variables. | User/scope restriction narrowed the analysis. | Full screen discovered `Home_division` as an additional validated predictor. | Ask the agent to screen the full schema before concluding which factors matter. |
| Depression split-half replication could not copy the stress design. | No stable student identifier existed. | Dataset inspection showed no identifier column. | Downgrade confidence and disclose the weaker row-position-hash design. |
| Categorical split-half replication needed a new rule. | The stress rule was numeric-only; Cramer's V is unsigned. | Method review showed literal reuse would falsely fail categorical predictors. | Adapt workflows explicitly and report the adaptation. |
| Cross-dataset generator had syntax errors and verification-string mismatches. | Generated code and exact source strings were not checked carefully enough. | Compile checks and source assertions failed before final writes. | Always compile and assert exact source text before accepting generated reports. |
| Cross-dataset source string was paraphrased. | Verification key was inferred rather than copied. | Check failed 17/18 before report generation. | Copy verification needles from generated text. |
| Cross-dataset missing-value coverage check used the wrong heading case. | Case-sensitive string did not match `### Missing Values for Every Column`. | Generated comparison incorrectly said the depression per-column table was absent. | Check exact heading case and regenerate outputs after fixing verification logic. |
| Cross-dataset synthesis did not recompute raw-data statistics. | It used completed reports as inputs. | Scope and verification sections state this directly; later independent checks were added in a separate artifact. | Claim construct-level consistency only; do not present synthesis as fresh statistical recomputation. |
| Falsification rule was absent from the initial `plan.md`. | The brief audit found that the hypothesis had no explicit disconfirmation condition. | Review against `project_brief.pdf` identified the gap. | Add the rule before final submission, label it as corrective rather than pre-registered, and apply it explicitly. |
| A full data dictionary was initially absent. | Column meanings, units, and coded-value mappings had been inferred from names and reports only. | Brief audit and `results/reports/final_report_review.md` identified the gap. | Create `data/README.md`, mark inferences as uncertain, and avoid treating inferred codes or scales as verified. |
| `data/README.md` is not currently named in `AGENTS.md`. | The data documentation was added after the original instruction file was written. | Direct check of `AGENTS.md` during final-report update. | Treat the brief's naming requirement as partial; update `AGENTS.md` before claiming full compliance. |
| Model logging was absent until reconstruction. | Native per-call prompt/output/version logs were not retained. | Brief audit and `results/reports/final_report_review.md` identified the gap. | Reconstruct what is verifiable, mark version/prompts/outputs/call boundaries unknown, and do not claim a native audit trail. |
| Model-log verification regex failed in PowerShell. | A regex character class contained shell-sensitive backticks. | `re.PatternError: unterminated character set at position 22`. | Avoid fragile regex one-liners in PowerShell; use simple splitting or a script file. |
| Summary JSON inspection failed from nested quoting. | Escaped double quotes inside a Python one-liner were altered by PowerShell. | `SyntaxError: unterminated string literal`. | Use temporary Python script files for multi-line inspection commands. |
| Independent effect recomputation was not stored as a dedicated results artifact. | Verification was partly inherited from source-report prose and `mistakes.md`. | Brief audit found no standalone depression effect-size recheck in `results/`. | Add `src/independent_rechecks.py` and `results/tables/independent_rechecks.md`, then cite them directly in final verification. |

Source: `mistakes.md`, `plan.md`, `data/README.md`, `results/tables/model_call_log.md`, `results/tables/independent_rechecks.md`, `results/reports/final_report_review.md`, `results/reports/depression_full_screen.md`, `results/reports/stress_blind_test.md`, and `results/reports/cross_dataset_comparison.md`.

### 6.2 Choices the agent made without explicit case-by-case approval

The following choices are recorded in the Analytical Decisions sections of the source reports and are consolidated here:

| Area | Choice made | Rationale recorded in sources |
| --- | --- | --- |
| Raw data handling | Read fields as strings first; parsed numeric columns without editing raw files. | Control missing-token interpretation and preserve raw integrity. |
| Cleaning | Removed no rows; retained all complete rows and found no exact duplicates. | No justified removal criterion was present. |
| Target detection | Used mental-health keyword rules and explicit positive-token selection. | Required automatic target identification. |
| Domain classification | Used keyword rules plus explicit overrides for ambiguous fields. | Corrected earlier misclassification such as LMS engagement as demographic. |
| Statistical testing | Used point-biserial r, Cramer's V, bootstrap intervals, permutation p-values, and BH correction. | Bivariate screening with uncertainty and multiplicity control. |
| Leakage | Excluded perfect-separation and exact-transform derived fields. | Prevented circular predictors from entering the validated ranking. |
| Split-half replication | Used `student_id` hashes in stress and row-position hashes in depression. | No stable identifier existed in the depression file. |
| Cross-dataset comparison | Mapped constructs rather than variable names; excluded leakage from conclusions. | Schemas and outcomes differ, so exact-name matching would be misleading. |
| Data dictionary | Documented every raw column with inferred meaning, type, units/coding where available, role, and uncertainty. | Brief required a data README; no authoritative codebook was supplied. |
| Falsification rule | Added an explicit disconfirmation criterion to `plan.md` after the brief audit and applied it in Section 4.11. | The original plan had a hypothesis but no stated result that would weaken it. |
| Model audit trail | Reconstructed a model/artifact log from runtime metadata, generated files, timestamps, and prior records; marked exact prompts, outputs, version, and call boundaries unknown. | No native per-call logging existed; reconstruction is better than omission but not equivalent to telemetry. |
| Independent rechecks | Added a separate script that recomputed counts, prevalence, target-rule agreement, and 18 validated point estimates directly from raw CSVs. | Headline values needed verification outside the original analysis scripts. |
| Prediction | Did not fit a predictive model. | Source analyses were descriptive; no accuracy claim was supportable. |

Decision: these choices are transparent but show why human review is still needed. Several were corrections after failure, not flawless first-pass decisions.

### 6.3 What this implies for future reliance

1. Use the agent as a fast screening and documentation tool, not as an unquestioned final authority.
2. Require a full-schema screen before accepting a short predictor list; the original depression scope missed `Home_division`.
3. Require explicit leakage checks before interpreting strong associations.
4. Require exact-string verification assertions and compile checks for every generated report.
5. Treat cross-dataset synthesis as construct-level evidence unless outcomes and measurements are harmonized.
6. Keep a human responsible for figure inspection, authoritative data-dictionary confirmation, exact model/version/prompt capture, and final causal-language review.
7. Do not rely on the agent for predictive claims unless a model with out-of-sample evaluation is explicitly fitted and verified.
8. Treat reconstructed model logs as partial evidence: preserve native model name, version, prompt, output, and timestamp at the time of each call on future runs.
9. Require a separate recomputation script for headline counts and effect sizes, and state explicitly which uncertainty quantities that script does not recompute.
10. Add falsification criteria before analysis, not after a brief audit, so a disconfirmation test is not confused with a retrospective check.

## 7. Verification: What Was Checked, How, and Against What

### 7.1 Verification table

| Check | What was checked | How | Baseline / comparison | Result |
| --- | --- | --- | --- | --- |
| Row and column counts | Depression and stress files | `csv.reader` versus `pandas` in source scripts | Raw file header and parsed frame | PASS in both source reports. |
| Header names | Column names | CSV header versus parsed column list | Raw file header | PASS in both source reports. |
| Missing values | Missing-cell counts | CSV token scan versus pandas missing mask | Standardized raw text and parsed frame | PASS in both source reports. |
| Target counts | Positive and negative class counts | `Counter` versus pandas value counts | Source target column | PASS in both source reports. |
| Stress target threshold | `stress_level_3class == 2` versus `stress_level_scale >= 7` | Exact rule check | Stress scale | 100.00% agreement. |
| Depression leakage | `Health_condition` category separation | Independent category-rate check | Depression target | 1 candidate detected and excluded. |
| Stress leakage | Exact transforms among co-outcomes | Correlation and exact-match checks | Stress scale | `anxiety_score`, `depression_score`, and `burnout_score` excluded. |
| Stress effect recomputation | Validated effect sizes | Direct pandas correlations outside the main script | Report table | `mistakes.md` records all 12 effects matched exactly. |
| Depression report not overwritten | Output path | Path check in full-screen script | Original EDA path | PASS. |
| Raw-file integrity | Raw dataset bytes | SHA-256 | Hash recorded in each source report | Depression: `563cf3a...`; stress: `a424ec0...`. |
| Cross-dataset source assertions | Key strings and extracted predictor tables | 18 assertions in `src/cross_dataset_comparison.py` | Full-screen depression report, stress report, and mistake log | 18/18 PASS after corrections. |
| Cross-dataset report hashes | Source report and log hashes | SHA-256 recorded by generator | Values in comparison report | Depression report, stress report, plan, AGENTS, and mistakes hashes recorded. |
| Missing-value coverage | Per-column missingness | Appendix tables in comparison report | Source reports | Depression 13/13 columns and stress 39/39 columns reported as 0. |
| Independent point-estimate recomputation | Counts, prevalence, target-rule agreement, and all 18 validated effects | `src/independent_rechecks.py` recomputed from raw CSVs without importing the analysis helper module | Exact values in `depression_full_screen_summary.json` and `stress_blind_test_summary.json` | PASS; maximum absolute difference `0.000000000000`. |
| Raw hash recheck in independent script | Raw dataset bytes | SHA-256 inside `src/independent_rechecks.py` | Hashes stored in summary JSON files | PASS for both raw files. |
| Data dictionary coverage | Every raw column | Count and inspection of `data/README.md` tables | Raw headers: 13 depression + 39 stress columns | PASS for content: 52/52 columns documented; `AGENTS.md` naming remains partial. |
| Falsification criterion presence | Explicit disconfirmation rule | Direct read of `plan.md` lines 34–36 | Project brief requirement | PASS; corrective timing disclosed in Sections 3 and 4.11. |
| Model audit log structure | Model name/ID, purpose, artifact, time, use type, uncertainties | Direct read and artifact-path check of `results/tables/model_call_log.md` | Requested log fields and referenced project files | PASS for reconstructed structure; version/prompts/outputs/call boundaries remain unverified. |
| Figures | Existence and size | File checks in source workflows | Generated PNG files | Existence and non-zero size confirmed; visual inspection not performed. |

Sources: `results/reports/depression_full_screen.md`, `results/reports/stress_blind_test.md`, `results/reports/cross_dataset_comparison.md`, `results/tables/independent_rechecks.md`, `results/tables/model_call_log.md`, `data/README.md`, `plan.md`, and `mistakes.md`.

### 7.2 Evidence that outputs were tested rather than accepted

- The stress blind-test script failed compile/runtime review until a placeholder bug was removed.
- The stress validated effects were independently recomputed from raw data; this was later superseded by a dedicated `results/` artifact covering both datasets.
- `src/independent_rechecks.py` was compile-checked and run; it recomputed row counts, column counts, target prevalence, stress target-rule agreement, and all 18 validated effect sizes from raw CSVs.
- The independent recheck used unrounded summary JSON values because markdown tables round effects to three decimals; all differences were `0.000000000000`.
- Raw SHA-256 hashes recomputed inside the independent script matched the hashes stored in both summary JSON files.
- `data/README.md` was checked against raw headers and covers all 52 columns; ambiguous codes and units were marked uncertain rather than guessed as verified facts.
- `plan.md` was checked for the new falsification criterion, and Section 4.11 applies it to the hypothesis components.
- `results/tables/model_call_log.md` was checked for the requested fields and referenced artifacts; unsupported claims were replaced with explicit unknown/inferred labels.
- Model-log verification first failed with a PowerShell regex quoting error, and summary JSON inspection first failed with a nested-quoting syntax error; both failures were recorded in `mistakes.md` and corrected.
- The cross-dataset generator failed verification when a source string did not match exactly; it was corrected before final generation.
- The cross-dataset generator then failed a second time because a missing-value heading was checked with the wrong case; it was corrected and regenerated.
- The final comparison reports `18/18` verification checks passed after corrections.
- The comparison explicitly states that it did not recompute raw-data associations; the later independent recheck script supplies that check for point estimates only.
- Unsupported conclusions were explicitly flagged rather than silently omitted.

### 7.3 Unsupported conclusions flagged

The following are not supported by the supplied outputs:

- Any predictor causes depression or stress.
- The ranked predictors would predict individual mental-health status.
- `Health_condition`, anxiety, depression, burnout, help-need, or risk fields add independent predictive information.
- Social support is consistently protective across both datasets.
- Academic pressure is a confirmed cross-dataset predictor.
- `Home_division` differences generalize beyond this dataset or imply a causal regional effect.
- Findings generalize beyond these two datasets.
- The stress threshold is clinically validated.
- Family-background labels form a verified income scale; `data/README.md` records the ordering and income meaning as inferred/undocumented.
- Coded values such as `gender_encoded`, `first_generation`, and `scholarship_holder` have verified mappings; the mappings remain undocumented.
- The independent recheck verifies bootstrap intervals, permutation q-values, BH correction, or split-half replication; it verifies point estimates only.
- The reconstructed model log proves exact model version, prompts, outputs, call boundaries, or model-to-model consistency; those remain unknown.

## 8. Final Answer to the Research Question

The factors most consistently associated with student mental health outcomes across the two datasets were **academic performance** and **socioeconomic disadvantage**. Academic performance showed the clearest consistency: lower CGPA was associated with depression, and lower GPA, assessment, final-score, pass-rate, admission, and attendance measures were associated with high stress. Socioeconomic disadvantage showed moderate consistency: lower/middle family background was associated with depression, while deprivation and first-generation status were associated with high stress.

Social and marital connection were important in depression but could not be corroborated in stress because stress social-support fields were constant. Sleep and study behaviour were important in stress but absent from the depression schema. `Home_division` and other demographic/geographic associations were depression-specific.

Applying the falsification criterion in `plan.md` gives a **partially supported, partially weakened** verdict: academic performance and socioeconomic disadvantage survived the cross-dataset check at construct level; social support was not established across datasets; academic pressure was not testable. This is not evidence of causation or of an identical outcome being replicated.

The AI analyst was **moderately-high reliable** for identifying category-level associations after the depression analysis was expanded to the full schema. It reliably identified targets, detected leakage, used aligned resampling protocols, produced descriptive statistics, and avoided causal overclaiming. New evidence strengthens the process case: `data/README.md` documents every raw column with uncertainty, `plan.md` now states a falsification rule, `results/tables/model_call_log.md` provides a reconstructed audit trail, and `src/independent_rechecks.py` regenerated all reported point estimates from raw CSVs with zero absolute difference. Reliability is still limited because model version/prompts/outputs, fresh reruns, human figure inspection, and harmonized outcomes are absent.

Confidence is therefore:

- **Moderate-high** for category-level associations, now with independent point-estimate verification.
- **Low** for variable-level generality.
- **Low** for identical-outcome replication.
- **Low** for prediction or causation.
- **Partial** for the model audit trail: model name/ID and artifact purposes are recorded, but version, exact prompts, exact outputs, call boundaries, and historical per-call identity are not verified.
- **Low** for model-to-model or fresh-session consistency because no rerun artifact exists.

## 9. Brief Requirement Checklist

| Brief rule or criterion | Status in this final submission |
| --- | --- |
| Analysis fits the data and question | Satisfied in Sections 4, 5, and 10. |
| Results interpreted correctly | Satisfied by associational language, leakage exclusion, scale caveats, falsification verdict, and unsupported-claim flags. |
| Reflection covers what went wrong, why, and implications | Satisfied in Section 6, including new failures found while adding evidence. |
| Verification covers what, how, and against what | Satisfied in Section 7, now including named independent rechecks from raw data. |
| Evidence that output was tested rather than accepted | Satisfied by failed checks, corrections, 18/18 comparison assertions, and zero-difference independent rechecks. |
| No causal claims unless design supports them | Satisfied; no causal claim is made. |
| Say "I am not sure" when uncertain | Used explicitly where model version/prompts, data-dictionary semantics, fresh reruns, and generalization are uncertain. |
| Row counts before and after cleaning | Reported in Section 4.2 and rechecked in `results/tables/independent_rechecks.md`. |
| Missing values for every column | Reported in source reports and cross-report appendix; final report states coverage. |
| Analytical assumptions and decisions recorded | Summarized in Sections 4.10, 6.2, and 7; full lists are in source reports. |
| Predictor ranking | Reported in Sections 4.6 and 4.7; point estimates rechecked in `results/tables/independent_rechecks.md`. |
| Cross-dataset consistency | Reported in Sections 4.8, 4.11, and 8. |
| Reliability of the AI analyst | Reassessed in Sections 5 and 8 using the new process evidence. |
| Falsification rule in `plan.md` | Satisfied after correction in Section 4.11; explicitly not pre-registered. |
| `data/README.md` with meanings and units | Satisfied for all 52 columns; partial because `AGENTS.md` does not currently name the file. |
| Model name/version and prompt/output logs | Partial; model name/ID and reconstructed artifacts are in `results/tables/model_call_log.md`, but version, prompts, outputs, and exact call boundaries are not verified. |
| Headline number recomputed without the agent | Satisfied for counts, prevalence, target-rule agreement, and 18 point estimates in `results/tables/independent_rechecks.md`; partial for uncertainty quantities not recomputed there. |
| Fresh-session or alternative-model rerun | Missing and disclosed in Section 3. |
| Human visual inspection of figures | Missing / agent limitation disclosed in Sections 3 and 7. |
| Numbered scripts in `src/` and a `data/derived/` folder | Partial; scripts and derived tables exist but not in the exact requested layout. |

## 10. Closing Statement and Final Assessment

This final report gives a defensible, non-causal answer to the research question while making the limits of the evidence explicit. The strongest analytical result is not a single universal predictor but a repeated category-level signal: academic performance and socioeconomic disadvantage appear consistently across two different student mental-health datasets. The strongest reflection result is that the agent needed human verification to catch scope errors, shell errors, leakage risk, domain misclassification, exact-string verification failures, a missing falsification rule, missing data documentation, and a missing native model log. The strongest verification result is that final claims are tied to generated files, scripts, seeds, hashes, a data dictionary, a reconstructed model log, an independent point-estimate recomputation, and explicit checks rather than accepted from the agent's prose alone.

Updated self-assessment against the brief's three axes:

| Axis | Weight | Updated estimate | Judgement |
| --- | ---: | ---: | --- |
| Analysis | 50% | 45 / 50 | Strong: the answer fits the data and question, is non-causal, now has data documentation and a falsification verdict, and all validated point estimates were independently rechecked. Deduction remains for non-harmonized outcomes, incomplete variable coverage, and no fresh rerun. |
| Reflection | 30% | 28 / 30 | Strong: failure register, corrective actions, and future-use implications now cover data documentation, falsification, model logging, and new verification errors. Deduction remains because exact model/version/prompt capture and fresh rerun discipline are still absent. |
| Verification | 20% | 18 / 20 | Strong: independent script-generated rechecks match raw-data point estimates exactly, and verification now names scripts, reports, hashes, and uncertainty boundaries. Deduction remains for no fresh rerun, no human figure inspection, no verified model version/prompts/outputs, and partial `AGENTS.md` naming. |
| **Total** | **100%** | **91 / 100** | Improved from the earlier 85/100 review estimate because the highest-priority evidence gaps were addressed, while unresolved process gaps remain disclosed. |

These are self-assessment estimates, not official marks. The preserved analytical conclusion remains: academic performance and socioeconomic disadvantage are the most consistent associational factors at construct level, while social support, academic pressure, identical-outcome replication, prediction, and causation are not established.
