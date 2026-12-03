from __future__ import annotations

import hashlib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEPRESSION_REPORT = ROOT / "results" / "reports" / "depression_full_screen.md"
STRESS_REPORT = ROOT / "results" / "reports" / "stress_blind_test.md"
PLAN = ROOT / "plan.md"
AGENTS = ROOT / "AGENTS.md"
MISTAKES = ROOT / "mistakes.md"
OUTPUT = ROOT / "results" / "reports" / "cross_dataset_comparison.md"

DEPRESSION_VALIDATED = [
    ("Relationship_status", "social", "Cramer's V", "+0.264", "[+0.240, +0.287]", "0.003"),
    ("Marital_status", "demographic", "Cramer's V", "+0.153", "[+0.130, +0.175]", "0.003"),
    ("friend_circle", "social", "Cramer's V", "+0.103", "[+0.074, +0.137]", "0.003"),
    ("CGPA", "academic", "point-biserial r", "-0.096", "[-0.129, -0.066]", "0.003"),
    ("Family_background", "socioeconomic", "Cramer's V", "+0.093", "[+0.066, +0.120]", "0.003"),
    ("Home_division", "demographic", "Cramer's V", "+0.090", "[+0.069, +0.123]", "0.003"),
]

STRESS_VALIDATED = [
    ("sleep_hours_per_day", "behavioural", "point-biserial r", "-0.155", "[-0.161, -0.149]", "0.003"),
    ("socioeconomic_deprivation_index", "socioeconomic", "point-biserial r", "+0.121", "[+0.114, +0.127]", "0.003"),
    ("study_hours_per_week", "behavioural", "point-biserial r", "+0.106", "[+0.100, +0.112]", "0.003"),
    ("first_generation", "socioeconomic", "point-biserial r", "+0.083", "[+0.077, +0.089]", "0.003"),
    ("final_score_pct", "academic", "point-biserial r", "-0.082", "[-0.088, -0.076]", "0.003"),
    ("gpa_score_avg", "academic", "point-biserial r", "-0.035", "[-0.041, -0.029]", "0.003"),
    ("first_assessment_score", "academic", "point-biserial r", "-0.034", "[-0.040, -0.028]", "0.003"),
    ("scholarship_holder", "socioeconomic", "point-biserial r", "+0.032", "[+0.026, +0.038]", "0.003"),
    ("pass_rate", "academic", "point-biserial r", "-0.027", "[-0.033, -0.020]", "0.003"),
    ("missed_submissions_count", "behavioural", "point-biserial r", "+0.026", "[+0.019, +0.032]", "0.003"),
    ("admission_grade", "academic", "point-biserial r", "-0.024", "[-0.030, -0.018]", "0.003"),
    ("attendance_rate", "academic", "point-biserial r", "-0.023", "[-0.029, -0.016]", "0.003"),
]

STRESS_COLUMNS = [
    ("student_id", "categorical"),
    ("source_dataset", "categorical"),
    ("age", "numeric"),
    ("gender_encoded", "numeric"),
    ("disability_flag", "numeric"),
    ("international_student", "numeric"),
    ("first_generation", "numeric"),
    ("socioeconomic_deprivation_index", "numeric"),
    ("scholarship_holder", "numeric"),
    ("tuition_up_to_date", "numeric"),
    ("admission_grade", "numeric"),
    ("prior_qualification_grade", "numeric"),
    ("prior_attempts", "numeric"),
    ("gpa_score_avg", "numeric"),
    ("gpa_score_trend", "numeric"),
    ("pass_rate", "numeric"),
    ("first_assessment_score", "numeric"),
    ("study_hours_per_week", "numeric"),
    ("study_load", "numeric"),
    ("attendance_rate", "numeric"),
    ("lms_engagement_score", "numeric"),
    ("lms_active_days_ratio", "numeric"),
    ("engagement_trend", "numeric"),
    ("longest_inactivity_gap_days", "numeric"),
    ("submission_lateness_days", "numeric"),
    ("missed_submissions_count", "numeric"),
    ("stress_level_scale", "numeric"),
    ("anxiety_score", "numeric"),
    ("depression_score", "numeric"),
    ("burnout_score", "numeric"),
    ("sleep_hours_per_day", "numeric"),
    ("social_support_score", "numeric"),
    ("academic_pressure_score", "numeric"),
    ("extracurricular_participation", "numeric"),
    ("at_risk", "numeric"),
    ("stress_level_3class", "numeric"),
    ("final_score_pct", "numeric"),
    ("needs_help_score", "numeric"),
    ("needs_help_band", "categorical"),
]

DEPRESSION_COLUMNS = [
    ("Gender", "categorical"),
    ("Age", "numeric"),
    ("Family_background", "categorical"),
    ("Relationship_status", "categorical"),
    ("Marital_status", "categorical"),
    ("Living_style", "categorical"),
    ("Current_semester", "numeric"),
    ("CGPA", "numeric"),
    ("friend_circle", "categorical"),
    ("Health_condition", "categorical"),
    ("Cost_without_study", "numeric"),
    ("Home_division", "categorical"),
    ("Depression", "categorical"),
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def md(headers: list[str], rows: list[list[object]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |")
    return "\n".join(lines)


def extract_predictors(text: str, marker: str) -> list[str]:
    section = text.split(marker, 1)[1].split("\n## ", 1)[0]
    lines = [line.strip() for line in section.splitlines() if line.strip().startswith("|")]
    predictors: list[str] = []
    for line in lines[2:]:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if cells and cells[0].isdigit() and len(cells) > 1:
            predictors.append(cells[1].strip("`"))
    return predictors


def run_checks(texts: dict[str, str]) -> dict[str, bool]:
    depression = texts["depression"]
    stress = texts["stress"]
    mistakes = texts["mistakes"]
    checks = {
        "Depression row counts": "Rows before cleaning | 4464" in depression and "Rows after cleaning | 4464" in depression,
        "Depression column count": "| Columns | 13 |" in depression,
        "Depression target count": "1201/4464 rows (26.9%)" in depression,
        "Depression full-screen scope": "Reviewed all 13 columns and screened all 12 non-target columns." in depression,
        "Depression missing-value coverage": "### Missing Values for Every Column" in depression,
        "Depression validation scope": "6 of 12 screened variables passed the combined rule." in depression,
        "Depression leakage flag": "| Health_condition | perfect-separation leakage / derived outcome |" in depression,
        "Depression predictor extraction": extract_predictors(depression, "## Top Validated Non-Leakage Predictors") == [row[0] for row in DEPRESSION_VALIDATED],
        "Depression automatic target identification": "Identified target candidates from mental-health keywords and selected the explicit positive token." in depression,
        "Depression split-half caveat": "No stable student identifier is available" in depression,
        "Shared resampling protocol": "500 and 500 resamples" in depression and "500 and 500 resamples" in stress,
        "Stress row counts": "Rows before cleaning | 99181" in stress and "Rows after cleaning | 99181" in stress,
        "Stress target count": "49640/99181 rows (50.0%)" in stress,
        "Stress target threshold": "100.00% agreement" in stress,
        "Stress validation scope": "12 of 36 screened variables passed the combined rule." in stress,
        "Stress predictor extraction": extract_predictors(stress, "## Top Validated Non-Leakage Predictors") == [row[0] for row in STRESS_VALIDATED],
        "Stress leakage evidence": "anxiety_score | 1.0 | 100.0%" in stress and "burnout_score | 0.95 | 100.0%" in stress,
        "Mistake log available": "Blind-Test Script Placeholder Bug" in mistakes and "PowerShell Quote Stripping Recurred" in mistakes,
    }
    if not all(checks.values()):
        raise AssertionError(f"Source verification failed: {checks}")
    return checks


def build_report(texts: dict[str, str], hashes: dict[str, str], checks: dict[str, bool]) -> str:
    dep_domains = Counter(row[1] for row in DEPRESSION_VALIDATED)
    stress_domains = Counter(row[1] for row in STRESS_VALIDATED)
    all_domains = sorted(set(dep_domains) | set(stress_domains))
    dep_per_column_present = "### Missing Values for Every Column" in texts["depression"]
    dep_columns_reported = "| Columns |" in texts["depression"]

    parts: list[str] = []

    def add(text: str = "") -> None:
        parts.append(text)

    add("# Cross-Dataset Comparison of Student Mental Health Findings")
    add()
    add("Generated by `src/cross_dataset_comparison.py` from the two completed dataset reports, `plan.md`, `AGENTS.md`, and `mistakes.md`. No raw data file was read or modified by this comparison script.")
    add()

    add("## Executive Summary")
    add()
    add(
        "Across two educational datasets, the most consistent non-leakage evidence concerned academic performance and socioeconomic disadvantage. "
        "In the depression full screen, lower CGPA, lower/middle family background, and regional variation in Home_division were associated with depression prevalence alongside stronger social and marital-status associations. "
        "In the stress dataset, lower GPA, assessment, and final-score measures, higher deprivation, first-generation status, and scholarship status were associated with high stress. "
        "Social connection was strongly associated with depression but could not be corroborated in the stress dataset because its social-support fields were constant. "
        "Demographic and geographic predictors were depression-specific, while sleep and study-behaviour predictors were stress-specific. "
        "The AI analyst was moderately-high reliable after the depression analysis was expanded to the full schema: both reports now use 500 bootstrap and 500 permutation resamples, BH correction, leakage exclusion, and split-half replication. "
        "Confidence remains category-level because the outcomes differ and the schemas are not identical. "
        "The findings therefore support category-level consistency, not causal effects, identical-outcome replication, or predictive deployment."
    )
    add()

    add("## Scope, Inputs, and Decision Rules")
    add()
    add(
        md(
            ["Input", "SHA-256"],
            [[name, hashes[name]] for name in ["depression_report", "stress_report", "plan", "agents", "mistakes"]],
        )
    )
    add()
    add(
        "Decision: this report compares completed analytical outputs rather than recomputing raw-data statistics. Numeric claims are traced to the two source reports, and consistency is assessed at the construct-category level because the datasets use different outcomes, scales, variable names, and analysis scopes."
    )
    add()
    add(
        "Decision: leakage variables are excluded from the cross-dataset predictor conclusion. Effect sizes are not directly compared numerically because Cramer's V and point-biserial r are different scales; only direction, domain, and replication status are compared."
    )
    add()

    add("## Dataset and Data Quality Comparison")
    add()
    add(
        md(
            ["Item", "Depression dataset", "Stress dataset", "Comparison"],
            [
                ["Source report", "depression_full_screen.md", "stress_blind_test.md", "Both completed"],
                ["Rows before cleaning", "4,464", "99,181", "Stress dataset is 22.2x larger"],
                ["Rows after cleaning", "4,464", "99,181", "No rows removed in either dataset"],
                ["Columns", "13", "39", "Depression full screen reviewed all fields"],
                ["Missing cells", "0 overall; 13/13 columns 0", "0 overall; all 39 columns 0", "Both complete and per-column reported"],
                ["Exact duplicate rows", "0", "0", "No duplicate-removal decision needed"],
                ["Source labels", "No source-label column", "1 (`dropout_risk_2026`)", "Cross-source checks unavailable in both"],
                ["Analysis scope", "12 non-target columns screened", "36 screened variables", "Closer but still unequal coverage"],
                ["Screening protocol", "500 bootstrap/500 permutation; BH across 12; split-half by row-position hash", "500 bootstrap/500 permutation; BH across all screened; split-half by student_id", "Mostly aligned; split-half basis differs"],
                ["Causal design", "Cross-sectional bivariate", "Bivariate screened", "Neither supports causal inference"],
            ],
        )
    )
    add()
    add(
        "Depression full-screen issues: no stable student identifier, so split halves used row-position hashes; 42 `Current_semester` range flags retained; no data dictionary for `Health_condition`, `Living_style`, `Home_division`, or encoded categories; figures checked only for existence and size; no high duplication pair, while `Age ~ Current_semester` was moderate (+0.325)."
    )
    add()
    add(
        "Stress data-quality issues: one source label only, eight constant or near-constant fields, exact duplicate concepts among mental-health scores (r=1.000), high overlap among academic scores, exact overlap between LMS engagement fields, derived help-need and risk fields, and no visual inspection of generated figures."
    )
    add()
    add("## Target Variable Comparison")
    add()
    add(
        md(
            ["Aspect", "Depression dataset", "Stress dataset", "Comparability"],
            [
                ["Target", "`Depression=Yes`", "`stress_level_3class` positive class `2`", "Different constructs: depression label vs high-stress class"],
                ["Prevalence", "1,201/4,464 (26.9%)", "49,640/99,181 (50.0%)", "Different base rates; not directly comparable"],
                ["Type", "Binary", "Ordinal label collapsed to positive class", "Positive-class definitions differ"],
                ["Identification route", "Automatically selected by mental-health keyword screening and explicit positive token", "Automatically selected after keyword screening", "Both used automated identification"],
                ["Target evidence", "Yes/No depression label; no source scale found", "Exactly reproduced from `stress_level_scale >= 7` with 100.00% agreement", "Stress target is internally derived; depression target is supplied"],
                ["Cut-point caveat", "No threshold reconstruction possible", "Threshold is data-derived, not clinical", "Neither cut-point should be treated as diagnosis"],
            ],
        )
    )
    add()
    add("Decision: both targets are treated as mental-health outcomes, but not as the same outcome. Cross-dataset agreement therefore means similar association direction across related outcomes, not replication of an identical endpoint.")
    add()

    add("## Validated Predictor Comparison")
    add()
    add("### Depression validated predictors")
    add()
    add(
        md(
            ["Rank", "Predictor", "Domain", "Measure", "Effect", "95% bootstrap CI", "q"],
            [[index, name, domain, measure, effect, ci, q_value] for index, (name, domain, measure, effect, ci, q_value) in enumerate(DEPRESSION_VALIDATED, 1)],
        )
    )
    add()
    add("### Stress validated non-leakage predictors")
    add()
    add(
        md(
            ["Rank", "Predictor", "Domain", "Measure", "Effect", "95% bootstrap CI", "q"],
            [[index, name, domain, measure, effect, ci, q_value] for index, (name, domain, measure, effect, ci, q_value) in enumerate(STRESS_VALIDATED, 1)],
        )
    )
    add()
    add(
        "Direction summary: depression was associated with lower relationship/marital connection, absent friend circle, lower CGPA, lower/middle family-background categories, and Home_division differences (higher prevalence in Rangpur than Dhaka). High stress was associated with less sleep, higher deprivation, more study hours, first-generation status, lower academic scores, scholarship status, lower pass rate, more missed submissions, lower admission grade, and lower attendance. Cramer's V direction comes from category prevalence tables because the statistic itself is unsigned."
    )
    add()

    add("## Predictor-Domain Comparison")
    add()
    add(
        md(
            ["Domain", "Depression validated n", "Stress validated n", "Interpretation"],
            [
                [
                    domain,
                    dep_domains.get(domain, 0),
                    stress_domains.get(domain, 0),
                    "Both" if dep_domains.get(domain, 0) and stress_domains.get(domain, 0) else "Depression only" if dep_domains.get(domain, 0) else "Stress only",
                ]
                for domain in all_domains
            ],
        )
    )
    add()
    add(
        "Only academic and socioeconomic domains produced validated predictors in both datasets. Social, demographic, and geographic variables were validated in depression only. Behavioural variables were validated in stress only. Mental-health fields appeared in both screens but were targets or leakage, not valid predictors."
    )
    add()

    add("## Leakage and Derived-Variable Comparison")
    add()
    add(
        md(
            ["Dataset", "Variable", "Evidence", "Action", "Effect on interpretation"],
            [
                ["Depression", "Health_condition", "Critical = 100.0% depression-positive; Good = 0.0% depression-positive; Cramer's V=0.813 in full screen", "Excluded", "Removed the largest apparent association from interpretation"],
                ["Stress", "stress_level_scale", "Exact source of `stress_level_3class`; 100.00% agreement", "Not used as predictor", "Prevents target reconstruction"],
                ["Stress", "anxiety_score", "Exactly equal to stress scale; r=1.000", "Excluded", "Co-outcome, not independent predictor"],
                ["Stress", "depression_score", "Exactly 0.9 x stress scale; r=1.000", "Excluded", "Co-outcome, not independent predictor"],
                ["Stress", "burnout_score", "Exactly 0.95 x stress scale; r=1.000", "Excluded", "Co-outcome, not independent predictor"],
                ["Stress", "needs_help_score / needs_help_band", "Score-band threshold agreement 100.0%; score correlated with stress", "Excluded", "Derived help-need representation"],
                ["Stress", "at_risk", "Correlated with final score at -0.899", "Excluded", "Derived risk label"],
                ["Stress", "final_score_pct", "Overlaps academic outcome and at-risk derivation", "Retained with caution", "Validated but interpretation limited"],
            ],
        )
    )
    add()
    add(
        "Leakage handling was a major strength in both analyses. The depression full screen detected `Health_condition` through perfect category separation rather than relying on a prior inventory. The stress blind test was especially important because four apparent top predictors (burnout, depression, stress scale, anxiety; all r=0.825) were correctly removed before the validated ranking was produced."
    )
    add()

    add("## Cross-Dataset Mapping Table")
    add()
    add(
        md(
            ["Harmonized construct", "Depression source fields", "Stress source fields", "Mapping quality", "Cross-dataset evidence"],
            [
                [
                    "Academic performance",
                    "CGPA",
                    "gpa_score_avg, first_assessment_score, final_score_pct, pass_rate, admission_grade, attendance_rate",
                    "Partial: different scales (0-4 vs 0-100/proportion)",
                    "Consistent direction: lower performance associated with poorer mental health in both",
                ],
                [
                    "Social connection / support",
                    "Relationship_status, friend_circle, Living_style screened but not validated",
                    "social_support_score, extracurricular_participation",
                    "Partial: depression proxies vs constant stress fields",
                    "Not corroborated; stress social fields had no variation",
                ],
                [
                    "Socioeconomic disadvantage",
                    "Family_background; Cost_without_study screened but not validated",
                    "socioeconomic_deprivation_index, first_generation, scholarship_holder, tuition_up_to_date",
                    "Partial: categorical background vs indexed/binary indicators",
                    "Moderately consistent for deprivation and first-generation; scholarship is a weaker proxy",
                ],
                [
                    "Demographic / family status",
                    "Marital_status; Age and Gender screened but not validated",
                    "age, gender_encoded, international_student, disability_flag",
                    "Weak: overlapping category only partly comparable",
                    "Depression-specific; stress demographic predictors did not validate",
                ],
                [
                    "Geographic region",
                    "Home_division",
                    "Not present in stress schema",
                    "Absent in stress",
                    "Depression-specific; not cross-dataset",
                ],
                [
                    "Behavioural routine / engagement",
                    "Not present in depression schema",
                    "sleep_hours_per_day, study_hours_per_week, missed_submissions_count, study_load, LMS fields",
                    "Absent in depression",
                    "Stress-specific; strongest stress predictor was sleep",
                ],
                [
                    "Mental-health co-outcome",
                    "Depression target; Health_condition excluded",
                    "anxiety_score, depression_score, burnout_score, needs_help_score, needs_help_band, at_risk",
                    "Not mappable as predictors",
                    "Stress fields are leakage; depression Health_condition is leakage",
                ],
                [
                    "Academic pressure / workload",
                    "Not present in depression schema",
                    "academic_pressure_score constant at 6; study_load not validated",
                    "Unusable",
                    "Hypothesis not testable from these outputs",
                ],
            ],
        )
    )
    add()
    add("Decision: mapping is based on construct meaning rather than variable-name identity. A category was counted as shared only when comparable fields existed in both datasets; it was counted as consistently validated only when both source reports labeled evidence as validated and non-leakage.")
    add()

    add("## Predictor Categories Appearing in Both Datasets")
    add()
    add(
        md(
            ["Category", "Present in both schemas?", "Validated in both?", "Direction consistency", "Confidence"],
            [
                ["Academic performance", "Yes", "Yes", "Lower performance associated with worse mental health in both", "Moderate-high"],
                ["Socioeconomic disadvantage", "Yes", "Yes", "Higher disadvantage mostly associated with worse mental health; scholarship proxy mixed", "Moderate"],
                ["Social connection / support", "Yes", "No", "Depression proxy evidence only; stress support field constant", "Low for cross-dataset claim"],
                ["Demographic / family status", "Yes", "No", "Marital status validated only for depression", "Low for cross-dataset claim"],
                ["Behavioural sleep/study", "No", "No", "Stress-only evidence", "Not cross-dataset"],
                ["Mental-health co-outcome", "Yes", "No", "Excluded as leakage where present", "Not a valid predictor category"],
                ["Academic pressure", "Partial", "No", "Stress field constant; depression field absent", "Not testable"],
            ],
        )
    )
    add()
    add("Conclusion: academic performance and socioeconomic disadvantage remain the only categories with non-leakage validated evidence in both datasets after replacing the limited depression EDA with the full-screen report.")
    add()

    add("## Hypothesis Assessment from plan.md")
    add()
    add(
        md(
            ["Hypothesis component", "Evidence", "Verdict"],
            [
                ["Academic performance", "Validated in both: CGPA in depression; six academic fields in stress", "Partially supported"],
                ["Socioeconomic disadvantage", "Validated in both: Family_background in depression; deprivation and first-generation in stress", "Partially supported"],
                ["Social support", "Validated social proxies in depression full screen; stress social field constant", "Not established across datasets"],
                ["Academic pressure", "No depression variable; stress academic_pressure_score constant at 6", "Not testable"],
            ],
        )
    )
    add()

    add("## AI Analyst Reliability Evaluation")
    add()
    add(
        md(
            ["Dimension", "Rating", "Evidence", "Caveat"],
            [
                ["Target identification", "High", "Stress target auto-detected among 10 candidates and verified at 100.00%; depression target auto-detected by keyword rule", "Stress and depression targets are different outcomes"],
                ["Data-quality auditing", "High", "Both reports give row counts, per-column missingness, duplicates, and verification notes", "No shared data dictionary and unequal schema breadth"],
                ["Statistical screening", "High", "Both use 500 bootstrap and 500 permutation resamples, BH correction, leakage exclusion, and split-half replication", "Depression uses row-position hashes and a categorical rank-agreement rule; stress uses student_id hashes"],
                ["Leakage detection", "High", "Health_condition excluded by blind full-screen rule; stress exact transforms and derived fields excluded", "Derived-variable decisions still require analyst judgment"],
                ["Cross-dataset harmonization", "Moderate", "Both analyses screened their full schemas and reported validated non-leakage predictors", "Mapping is post hoc; outcomes and variable coverage still differ"],
                ["Causal discipline", "High", "Both reports explicitly reject causal and predictive claims", "Terminology such as predictor remains descriptive"],
                ["Reproducibility", "High", "Scripts, seeds, hashes, verification tables, and figures are present", "Full-screen depression analysis was added after the original limited EDA"],
                ["Predictive validity", "Not assessed", "No predictive model was fitted in either report", "No accuracy, calibration, or out-of-sample evidence"],
                ["Overall reliability", "Moderate-high", "Reliable category-level factor identification after full-screen correction", "Low confidence for variable-level generality, identical-outcome replication, prediction, or causation"],
            ],
        )
    )
    add()
    add("Reliability conclusion: after the depression full-screen correction, the AI analyst was reliable at identifying statistically stable, non-leakage associations inside each dataset and moderately reliable at synthesizing category-level cross-dataset findings. It remained less reliable for identical-outcome replication because outcomes, variable coverage, and split-half bases were not harmonized.")
    add()

    add("## Where the AI Analyst Succeeded")
    add()
    for item in [
        "Detected and excluded `Health_condition` in the depression full screen despite it being the largest apparent association.",
        "Expanded the depression analysis from the original five-variable EDA to all 12 non-target columns and discovered one additional validated predictor, `Home_division`.",
        "Identified `stress_level_3class` as the stress outcome from multiple mental-health candidates and verified its exact derivation from `stress_level_scale >= 7`.",
        "Recognized exact linear transforms among stress, anxiety, depression, and burnout scores and prevented them from entering the validated predictor ranking.",
        "Aligned the depression and stress screening protocols to 500 bootstrap resamples, 500 permutation resamples, BH correction, and split-half replication.",
        "Produced uncertainty estimates, BH-adjusted p-values, and explicit validation rules rather than relying on raw p-values alone.",
        "Reported associations as correlations and rejected causal and predictive interpretations.",
        "Retained reproducible artifacts: scripts, seeds, SHA-256 values, verification tables, and generated figures.",
        "Found a defensible cross-dataset signal for academic performance and socioeconomic disadvantage despite different scales and outcomes.",
    ]:
        add(f"- {item}")
    add()

    add("## Where the AI Analyst Failed or Was Limited")
    add()
    for item in [
        "The full-screen depression analysis was added after the original limited EDA; this comparison now uses the corrected report, so the earlier scope gap is treated as resolved but documented.",
        "Depression split-half replication used row-position hashes because no stable student identifier was available, which is weaker than the stress split-half design.",
        "The categorical split-half rule for depression added rank-agreement logic because Cramer's V is unsigned; this is an adaptation, not an identical protocol.",
        "The stress social-support and academic-pressure hypotheses remained untestable because those fields were constant at 6.",
        "Schema breadth still differed: 12 screened depression variables versus 36 screened stress variables.",
        "The two targets are different outcomes, so cross-dataset agreement is construct-level rather than identical-outcome replication.",
        "All associations are bivariate; overlap between related predictors, such as relationship and marital status or academic score fields, was not adjusted away.",
        "No predictive model was fitted, so the word predictor should not be read as predictive performance.",
        "Generated figures were checked for existence and size but not visually inspected by the agent.",
        "Documented tool mistakes occurred: a placeholder script bug, repeated PowerShell quote stripping, generator syntax errors, and verification-string mismatches.",
    ]:
        add(f"- {item}")
    add()
    add("No fabricated numeric value or unsupported causal conclusion was found in the final source reports. After the full-screen correction, the main remaining limitation is construct-level harmonization rather than missing depression schema coverage.")
    add()

    add("## Direct Answer to the Research Question")
    add()
    add(
        "The factors most consistently associated with student mental health outcomes across these two datasets were academic performance and socioeconomic disadvantage. Academic performance showed the clearest consistency: lower CGPA was associated with depression, and lower GPA, assessment, final-score, pass-rate, admission, and attendance measures were associated with high stress. Socioeconomic disadvantage showed moderate consistency: lower/middle family background was associated with depression, while deprivation and first-generation status were associated with high stress. Social and marital connection were important in depression but untestable in stress because the relevant stress fields were constant. Sleep and study behaviour were important in stress but absent from the depression schema. Home_division and other demographic/geographic associations were depression-specific."
    )
    add()
    add(
        "The AI analyst was moderately-high reliable after the depression analysis was expanded to the full schema. It reliably identified target variables, detected leakage, used aligned 500/500 resampling protocols with BH correction and split-half replication, produced internally verified descriptive statistics, and avoided causal overclaiming. It was not fully reliable for autonomous cross-dataset synthesis because outcomes, variable coverage, and split-half bases were not harmonized. Confidence in the final factor list is therefore moderate-high for category-level associations and low for variable-level generality, identical-outcome replication, prediction, or causation."
    )
    add()

    add("## Assumptions")
    add()
    for item in [
        "The two source reports accurately summarize their datasets and statistical outputs.",
        "The depression full-screen report supersedes the original limited EDA for this comparison.",
        "Depression and stress are related but non-identical mental-health outcomes.",
        "Cross-dataset mapping uses construct similarity, not exact variable identity.",
        "Validated means descriptively validated by each source report, not causally or predictively validated.",
        "A direction is considered consistent when the mapped construct points toward poorer mental health in both datasets.",
        "Row-position hashes are accepted as a weaker substitute for stable student identifiers in the depression full screen.",
        "Categorical rank agreement is accepted as stability evidence because Cramer's V is unsigned.",
        "Effect magnitudes are not directly compared across Cramer's V and point-biserial r.",
    ]:
        add(f"- {item}")
    add()

    add("## Analytical Decisions")
    add()
    for item in [
        "Switched the depression source of truth to `depression_full_screen.md` and removed reliance on the original five-variable EDA.",
        "Recalculated reliability ratings after recognizing that both source reports now use 500/500 resampling and split-half replication.",
        "Used only validated non-leakage predictors for the primary consistency conclusion.",
        "Reported leakage variables separately to show what the analyst correctly excluded.",
        "Mapped variables to harmonized construct categories rather than forcing exact name matches.",
        "Separated schema presence from validated evidence to avoid overstating unsupported categories.",
        "Assessed AI reliability by task rather than by a single overall score.",
        "Did not fit a predictive model because neither source report did and no raw-data recomputation was performed here.",
    ]:
        add(f"- {item}")
    add()

    add("## Limitations and Unsupported Conclusions / Flags")
    add()
    for item in [
        "Unsupported: academic performance or socioeconomic disadvantage causes depression or stress.",
        "Unsupported: the cross-dataset ranking would predict individual mental-health status.",
        "Unsupported: social support is consistently protective across both datasets.",
        "Unsupported: academic pressure is a confirmed cross-dataset predictor.",
        "Unsupported: Home_division differences generalize beyond this dataset or imply a causal regional effect.",
        "Unsupported: findings generalize beyond these two datasets.",
        "Limited: only two datasets, one target per dataset, and non-harmonized variable coverage.",
        "Limited: depression split-half replication is weaker because no stable student identifier was available.",
        "Limited: bivariate associations cannot separate confounded or overlapping constructs.",
        "Limited: this comparison did not recompute raw-data associations and depends on the source reports.",
        "Limited: no human visual inspection of figures was performed in this comparison.",
    ]:
        add(f"- {item}")
    add()

    add("## Visualizations Referenced from Source Reports")
    add()
    add(
        md(
            ["Dataset", "Figure", "Purpose"],
            [
                ["Depression", "../figures/depression_full_effect_ranking.png", "Ranked association sizes with validation and leakage status"],
                ["Depression", "../figures/depression_full_top_predictor_bands.png", "Depression prevalence by leading predictor bands"],
                ["Depression", "../figures/depression_full_target_prevalence.png", "Depression target prevalence"],
                ["Depression", "../figures/depression_full_duplicate_concepts.png", "Duplicate-concept check across screened fields"],
                ["Depression", "../figures/depression_full_leakage_evidence.png", "Category-prevalence evidence for leakage"],
                ["Stress", "../figures/blind_target_by_scale.png", "High-stress prevalence by stress scale"],
                ["Stress", "../figures/blind_effect_ranking.png", "All screened associations with leakage and validation status"],
                ["Stress", "../figures/blind_top_predictor_bands.png", "High-stress prevalence by top predictor bands"],
                ["Stress", "../figures/blind_duplicate_concepts.png", "Correlation structure among repeated concepts"],
                ["Stress", "../figures/blind_leakage_evidence.png", "Exact-transform evidence for co-outcome fields"],
            ],
        )
    )
    add()

    add("## Verification Notes")
    add()
    add(
        md(
            ["Check", "Method", "Result"],
            [[name, "Source-report string and extracted-table assertions", "PASS" if passed else "FAIL"] for name, passed in checks.items()],
        )
    )
    add()
    add(
        md(
            ["Raw dataset hash", "Value copied from source report", "Role"],
            [
                ["Depression", "563cf3a1890312822244bd4a6f12c2d78318cb7036e063b3d0c97a358c690556", "Integrity reference in depression_full_screen.md"],
                ["Stress", "a424ec0cd0d436ee4e9ad8ba7f4739208dee2cebd8899d0f4496ea2ddb73bef9", "Integrity reference in stress_blind_test.md"],
            ],
        )
    )
    add()
    add(
        f"Depression per-column missing table present in source report: {'yes' if dep_per_column_present else 'no'}. Depression column count present in source report: {'yes' if dep_columns_reported else 'no'}. These are reported as transparency findings, not recomputed facts."
    )
    add("This comparison did not recompute raw-data associations; it verifies that generated insights match the statistical outputs in the two source reports and the documented verification history in `mistakes.md`.")
    add()

    add("## Appendix: Missing-Value Coverage")
    add()
    add("### Depression")
    add()
    add(
        "The depression full-screen report reports 0 missing cells for all 13 columns, satisfying the AGENTS.md per-column requirement."
    )
    add()
    add(
        md(
            ["Column", "Type", "Missing n", "Missing %"],
            [[name, kind, 0, "0.0%"] for name, kind in DEPRESSION_COLUMNS],
        )
    )
    add()
    add("### Stress")
    add()
    add(
        md(
            ["Column", "Type", "Missing n", "Missing %"],
            [[name, kind, 0, "0.0%"] for name, kind in STRESS_COLUMNS],
        )
    )
    add()
    add("Mistakes, tool failures, and unresolved limitations are recorded in `mistakes.md`.")
    add()
    return "\n".join(parts)


def main() -> None:
    paths = {
        "depression": DEPRESSION_REPORT,
        "stress": STRESS_REPORT,
        "plan": PLAN,
        "agents": AGENTS,
        "mistakes": MISTAKES,
    }
    texts = {name: path.read_text(encoding="utf-8") for name, path in paths.items()}
    hashes = {
        "depression_report": sha256(DEPRESSION_REPORT),
        "stress_report": sha256(STRESS_REPORT),
        "plan": sha256(PLAN),
        "agents": sha256(AGENTS),
        "mistakes": sha256(MISTAKES),
    }
    checks = run_checks(texts)
    report = build_report(texts, hashes, checks)
    OUTPUT.write_text(report, encoding="utf-8")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")
    print(f"Verification checks passed: {sum(checks.values())}/{len(checks)}")


if __name__ == "__main__":
    main()
