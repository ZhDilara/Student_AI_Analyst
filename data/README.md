# Raw Data Dictionary

## Scope and Assumptions

This file documents every column in the raw CSV files under `data/raw/`:

- `data/raw/student_depression_dataset.csv` — 4,464 rows, 13 columns.
- `data/raw/student_stress_dataset.csv` — 99,181 rows, 39 columns.

No authoritative source data dictionary was supplied. Definitions below are based on:

- observed raw values read directly from the CSV files;
- `results/reports/dataset_inventory.md`;
- `results/reports/depression_dataset_eda.md`;
- `results/reports/depression_full_screen.md`;
- `results/reports/stress_dataset_eda.md`;
- `results/reports/stress_blind_test.md`;
- `results/reports/cross_dataset_comparison.md`.

Every blank-missing check in the raw files found zero blank cells. All definitions marked **inferred** come from column names and analysis context only; they are not verified by an external codebook.

## Role Definitions

| Role | Meaning used here |
| --- | --- |
| `predictor` | Non-metadata field available for association screening. Some predictors were validated and others were not; validation status is noted. |
| `target` | Operational mental-health outcome selected by the analysis. |
| `metadata` | Identifier or source/design field not used as a substantive predictor. |
| `leakage candidate` | Target source, co-outcome, derived outcome, exact transform, perfect-separation field, or field flagged as a probable target proxy. Such fields are not used for substantive predictor conclusions. |

## `data/raw/student_depression_dataset.csv`

| Column name | Meaning | Variable type | Units or coding | Role | Evidence / uncertainty |
| --- | --- | --- | --- | --- | --- |
| `Gender` | Student gender. | Categorical/text | Observed: `Female`, `Male`. | predictor | Meaning inferred from column name; observed values verified from raw file. |
| `Age` | Student age. | Numeric integer | Observed 17–28; unit inferred as years. | predictor | Unit not supplied; inferred from column name and plausible age range. |
| `Family_background` | Family socioeconomic background or family class category. | Categorical/text | Observed: `Lower Middle class`, `Middle class`, `Rich class`. | predictor | Meaning inferred; class ordering or income meaning not documented. |
| `Relationship_status` | Student relationship state. | Categorical/text | Observed: `Single`, `In a Relationship`, `Complicated`. | predictor | Validated as a non-leakage predictor in `depression_full_screen.md`; exact category semantics not documented. |
| `Marital_status` | Student marital state. | Categorical/text | Observed: `Unmarried`, `Married`, `Separated`. | predictor | Validated as a non-leakage predictor in `depression_full_screen.md`; exact category semantics not documented. |
| `Living_style` | Living arrangement or household situation. | Categorical/text | Observed: `Bachelor`, `Family`. | predictor | Meaning uncertain; label semantics require a data dictionary. |
| `Current_semester` | Current academic semester number. | Numeric integer | Observed 0–13. | predictor | Meaning inferred. `cross_dataset_comparison.md` reports 42 range flags retained; no dictionary was available to classify them as errors. |
| `CGPA` | Cumulative grade point average. | Numeric continuous | Observed 2.25–4.00; scale assumed 0–4 but not documented. | predictor | Validated as a non-leakage predictor in `depression_full_screen.md`; scale interpretation inferred. |
| `friend_circle` | Whether the student has a friend circle or perceived peer support. | Categorical/text | Observed: `Yes`, `No`. | predictor | Validated as a non-leakage predictor in `depression_full_screen.md`; precise survey wording unknown. |
| `Health_condition` | Self-reported or derived health status. | Categorical/text | Observed: `Normal`, `Good`, `Abnormal`, `Critical`. | leakage candidate | `depression_full_screen.md` found perfect separation: `Critical` = 100% positive, `Good` = 0% positive; excluded as leakage or derived outcome. Exact source unknown. |
| `Cost_without_study` | Cost or spending not attributable to study. | Numeric continuous | Observed 0–32,000; currency and period unknown. | predictor | Meaning and units inferred from name only; extreme values retained because no dictionary exists. |
| `Home_division` | Administrative home division/region. | Categorical/text | Observed: `Dhaka`, `Khulna`, `Rajshahi`, `Sylhet`, `Chittagong`, `Rangpur`, `Barisal`, `Mymensingh`. | predictor | Validated as a non-leakage predictor in `depression_full_screen.md`; geographic meaning inferred from labels. |
| `Depression` | Binary depression outcome. | Categorical/text | Observed: `No`, `Yes`; positive class `Yes` (1,201/4,464, 26.9%). | target | Target identification verified in `depression_full_screen.md`; no source scale found, so threshold reconstruction impossible. |

## `data/raw/student_stress_dataset.csv`

| Column name | Meaning | Variable type | Units or coding | Role | Evidence / uncertainty |
| --- | --- | --- | --- | --- | --- |
| `student_id` | Unique student/record identifier. | Categorical/text string | Observed values such as `dr2026_1`; 99,181 unique values. | metadata | Meaning inferred from name and uniqueness; excluded from predictor screening by the blind test. |
| `source_dataset` | Source or provenance label for the row. | Categorical/text | Constant observed value: `dropout_risk_2026`. | metadata | Treated as design metadata. `stress_dataset_eda.md` found source membership associated with the target in an earlier blended file; no source codebook supplied. |
| `age` | Student age. | Numeric integer | Observed 15–30; unit inferred as years. | predictor | Unit inferred from column name. |
| `gender_encoded` | Numerically encoded gender. | Numeric integer/coded categorical | Observed: `0`, `1`, `2`; mapping unknown. | predictor | The code-to-label mapping is not documented; do not infer which code is male/female/other. |
| `disability_flag` | Disability indicator. | Numeric binary/coded categorical | Observed only `0`; likely 0/1 flag but mapping unverified. | predictor | Constant in this raw file; meaning inferred from name only. |
| `international_student` | International-student indicator. | Numeric binary/coded categorical | Observed `0`, `1`; mapping likely 0=no, 1=yes but unverified. | predictor | Meaning inferred; exact coding not documented. |
| `first_generation` | First-generation student indicator. | Numeric binary/coded categorical | Observed `0`, `1`; mapping likely 0=no, 1=yes but unverified. | predictor | Validated as a non-leakage predictor in `stress_blind_test.md`; coding inference remains unverified. |
| `socioeconomic_deprivation_index` | Socioeconomic deprivation index. | Numeric discrete/continuous | Observed: `2.0`, `5.0`, `8.5`; index scale and units unknown. | predictor | Validated as a non-leakage predictor in `stress_blind_test.md`; interpretation of index values uncertain. |
| `scholarship_holder` | Scholarship-holder indicator. | Numeric binary/coded categorical | Observed `0`, `1`; mapping likely 0=no, 1=yes but unverified. | predictor | Validated as a non-leakage predictor in `stress_blind_test.md`; coding not documented. |
| `tuition_up_to_date` | Whether tuition is up to date. | Numeric binary/coded categorical | Observed `0`, `1`; mapping likely 0=no, 1=yes but unverified. | predictor | Meaning inferred from name; coding not documented. |
| `admission_grade` | Admission grade or score. | Numeric continuous | Observed 2.75–100; scale appears mixed, units unknown. | predictor | Validated as a non-leakage predictor in `stress_blind_test.md`; scale interpretation uncertain. |
| `prior_qualification_grade` | Prior qualification grade or score. | Numeric continuous | Observed 15.10–100; scale unknown. | predictor | Meaning and scale inferred from column name. |
| `prior_attempts` | Number of prior attempts. | Numeric integer/count | Observed only `0`. | predictor | Constant in this raw file; meaning inferred from name. |
| `gpa_score_avg` | Average GPA score. | Numeric continuous | Observed 0–100; scale likely percentage-like but not documented. | predictor | Validated as a non-leakage predictor in `stress_blind_test.md`; earlier `stress_dataset_eda.md` flagged it as a source-specific proxy in a blended file, so causal interpretation is unsupported. |
| `gpa_score_trend` | GPA trend or change over time. | Numeric continuous | Observed -62.25–37.50; units unknown. | leakage candidate | Earlier `stress_dataset_eda.md` flagged it as strongly coupled to stress in academic sources and excluded it from validated ranking; not in the blind-test validated list. |
| `pass_rate` | Pass proportion/rate. | Numeric continuous proportion | Observed 0.1818–1.0; proportion scale inferred. | predictor | Validated as a non-leakage predictor in `stress_blind_test.md`; earlier EDA flagged it as a target proxy in some sources, so interpretation remains cautious. |
| `first_assessment_score` | First assessment score. | Numeric continuous | Observed 0–100; scale likely percentage-like but not documented. | predictor | Validated as a non-leakage predictor in `stress_blind_test.md`; earlier EDA flagged it as source-specific proxy evidence. |
| `study_hours_per_week` | Weekly study hours. | Numeric continuous | Observed 15–35; unit inferred as hours/week. | predictor | Validated as a non-leakage predictor in `stress_blind_test.md`; unit inferred. |
| `study_load` | Study load measure. | Numeric integer/index | Observed 1–24; units not documented. | predictor | Meaning inferred; not listed among blind-test validated predictors. |
| `attendance_rate` | Attendance rate. | Numeric continuous | Observed 0–100; unit inferred as percent. | predictor | Validated as a non-leakage predictor in `stress_blind_test.md`; earlier EDA flagged it in some sources. |
| `lms_engagement_score` | Learning-management-system engagement score. | Numeric continuous | Observed 0–100; scale assumed score but not documented. | leakage candidate | Earlier `stress_dataset_eda.md` flagged it as source-specific target proxy; not in blind-test validated list. |
| `lms_active_days_ratio` | Ratio of active days in the LMS. | Numeric continuous proportion | Observed 0–1; proportion scale inferred. | leakage candidate | Earlier EDA flagged it as source-specific target proxy; not in blind-test validated list. |
| `engagement_trend` | Engagement trend code or slope. | Numeric integer/coded | Observed only `0`; coding unknown. | predictor | Constant in this raw file; meaning inferred from name only. |
| `longest_inactivity_gap_days` | Longest inactivity gap in days. | Numeric integer | Observed `4`, `14`; unit inferred as days. | predictor | Meaning inferred; low-cardinality field. |
| `submission_lateness_days` | Submission lateness in days. | Numeric integer | Observed only `0`; unit inferred as days. | predictor | Constant in this raw file; meaning inferred from name. |
| `missed_submissions_count` | Number of missed submissions. | Numeric integer/count | Observed 0–20; count inferred. | predictor | Validated as a non-leakage predictor in `stress_blind_test.md`; unit inferred. |
| `stress_level_scale` | Reported stress level scale. | Numeric integer/ordinal | Observed 1–10 in this raw file; source of target. | leakage candidate | `stress_blind_test.md` verified `stress_level_3class` is derived from this field (`>=7` = class `2`); excluded from predictors. |
| `anxiety_score` | Anxiety score. | Numeric continuous/ordinal | Observed 0.9–9.0 in increments. | leakage candidate | `stress_blind_test.md` found exact-derived co-outcome status; excluded. Earlier EDA also treated it as co-outcome. |
| `depression_score` | Depression score. | Numeric continuous/ordinal | Observed 0.9–9.0 in increments. | leakage candidate | `stress_blind_test.md` found exact-derived co-outcome status; excluded. |
| `burnout_score` | Burnout score. | Numeric continuous/ordinal | Observed 0.95–9.5 in increments. | leakage candidate | `stress_blind_test.md` found exact-derived co-outcome status; excluded. |
| `sleep_hours_per_day` | Daily sleep duration. | Numeric continuous | Observed 4–10; unit inferred as hours/day. | predictor | Validated as a non-leakage predictor in `stress_blind_test.md`; unit inferred. |
| `social_support_score` | Social support score. | Numeric integer/ordinal | Constant observed value `6`; earlier report assumed a 0–10 scale. | predictor | Meaning inferred; constant in this raw file, so no within-file validation possible. |
| `academic_pressure_score` | Academic pressure score. | Numeric integer/ordinal | Constant observed value `6`; earlier report assumed a 0–10 scale. | predictor | Meaning inferred; constant in this raw file, so no within-file validation possible. |
| `extracurricular_participation` | Extracurricular participation indicator. | Numeric binary/coded categorical | Observed only `0`; likely 0/1 flag but unverified. | predictor | Constant in this raw file; meaning inferred from name. |
| `at_risk` | Derived risk label. | Numeric binary/coded categorical | Observed `0`, `1`; mapping likely 0=no, 1=yes but unverified. | leakage candidate | `stress_blind_test.md` excluded it as a derived risk label; earlier EDA also classified it as derived risk outcome. |
| `stress_level_3class` | Three-class stress outcome. | Numeric ordinal/coded categorical | Observed: `0`, `1`, `2`; positive class `2` (49,640/99,181, 50.0%). | target | `stress_blind_test.md` verified exact bins from `stress_level_scale`: `<4 -> 0`, `4–6 -> 1`, `>=7 -> 2`; threshold is data-derived, not clinical. |
| `final_score_pct` | Final score percentage. | Numeric continuous | Observed 0–100; unit inferred as percent. | predictor | Validated as a non-leakage predictor in `stress_blind_test.md`; earlier EDA flagged it as a probable target proxy in some sources. |
| `needs_help_score` | Derived help-need score. | Numeric continuous | Observed 0–1; composite index scale inferred. | leakage candidate | `stress_blind_test.md` excluded it as derived; `stress_dataset_eda.md` treated it as a probable derived help-need index. |
| `needs_help_band` | Derived help-need band. | Categorical/text | Observed: `Green`, `Amber`, `Red`; earlier EDA reports bins of `needs_help_score`. | leakage candidate | `stress_blind_test.md` excluded it as derived band; exact threshold interpretation uncertain outside earlier analysis. |

## Explicitly Uncertain or Unsupported Interpretations

- No supplied file verifies the mapping for `gender_encoded`, `disability_flag`, `international_student`, `first_generation`, `scholarship_holder`, `tuition_up_to_date`, `extracurricular_participation`, or `at_risk`.
- Currency, time period, and collection instrument for `Cost_without_study` are unknown.
- Scales for `socioeconomic_deprivation_index`, `admission_grade`, `prior_qualification_grade`, `gpa_score_avg`, `gpa_score_trend`, `study_load`, `social_support_score`, and `academic_pressure_score` are not verified.
- `Living_style`, `Health_condition`, and `Home_division` require a data dictionary for reliable semantic interpretation.
- Some stress fields were flagged as target proxies in `stress_dataset_eda.md` but retained and validated in `stress_blind_test.md`. This file records the final blind-test role while preserving the earlier flag in the uncertainty column.
- No causal meaning is implied by the `predictor` role; it only means the field was eligible for association screening.
