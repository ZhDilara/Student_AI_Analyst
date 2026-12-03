Mistakes and Tool Failures
Tool / Environment Issues
2026-11-25 – Missing SciPy Dependency
Issue Attempted to use SciPy for association statistics.

Impact Analysis could not run using the original implementation.

Resolution Reimplemented:

Cramér's V
Point-biserial correlation
Bootstrap confidence intervals
Permutation p-values
Benjamini-Hochberg correction
using pandas and numpy only.

Lesson Agent assumptions about available libraries should always be verified before execution.

2026-11-25 – PowerShell Quoting Error
Issue PowerShell stripped embedded double quotes in a Python one-liner.

Impact Produced a NameError during verification.

Resolution Re-ran the validation using single-quoted string literals.

Lesson Shell-specific syntax can affect reproducibility and should be validated before execution.

Analytical Mistakes
2026-11-25 – Potential Target Leakage
Issue Health_condition appeared to be the strongest predictor of Depression (Cramer's V = 0.813).

Why it is problematic The variable perfectly separated positive and negative depression outcomes, suggesting possible target leakage, circular definition, or a derived field.

Verification

Critical → 100% Depression = Yes
Good → 0% Depression = Yes
Resolution Excluded Health_condition from substantive interpretation until a data dictionary confirms its meaning.

Lesson A strong statistical association is not automatically a valid predictor. Potential leakage must be investigated before interpretation.

Lessons for Future AI Analysts
Lesson 1
Availability of external libraries should never be assumed without verification.

Lesson 2
Execution environments may introduce reproducibility issues through shell-specific behavior.

Lesson 3
Variables with extremely strong associations should be investigated for possible target leakage before interpretation.

Lesson 4
Statistical significance does not guarantee analytical validity.

Lesson 5
Human verification remains necessary even when an AI agent produces technically correct outputs.

2026-11-25 – Image Inspection Limitation
Issue The model could not visually inspect generated PNG figures because image input is unsupported in this environment.

Impact Figure layout and aesthetics were not visually reviewed by the agent.

Resolution Verified that all five PNG files exist, are non-empty, and have valid image dimensions; all figures are embedded in the EDA report for user review.

Lesson Generated visualizations should be opened by a human when the agent cannot view images.

2026-11-25 – Blind-Test Script Placeholder Bug
Issue `src/stress_blind_test.py` contained a placeholder comprehension that attempted to subscript a boolean (`row["validated"][:8]`).

Impact The script would have failed at runtime before writing outputs.

Resolution Removed the placeholder line before execution; the correct `band_tables` assignment immediately below it was retained.

Lesson Remove dead placeholder code before running and compile-check scripts before full execution.

2026-11-25 – PowerShell Quote Stripping Recurred
Issue The independent correlation check used double-quoted Python literals inside a single-quoted PowerShell argument; PowerShell stripped the inner quotes and caused a SyntaxError.

Impact The first verification command failed before reading any data.

Resolution Re-ran the same check with double-quoted PowerShell arguments and single-quoted Python string literals; all 12 validated effects matched direct pandas correlations exactly.

Lesson Use single-quoted Python literals inside double-quoted PowerShell `-c` commands.

2026-11-25 – Blind-Test Verification Scope
Issue Generated blind-test figures were verified for existence and non-zero size but not visually inspected.

Impact Figure layout remains unreviewed by the agent; interpretive conclusions rely on statistical outputs and embedded captions.

Resolution Recorded this limitation in `results/reports/stress_blind_test.md`.

Lesson A human should visually inspect the five generated PNG figures before final publication.

2026-11-25 – Cross-Dataset Generator Syntax Error
Issue `src/cross_dataset_comparison.py` contained an extra closing bracket in the mapping table call.

Impact The first compile check failed before any report was generated.

Resolution Removed the stray bracket and re-ran the compile check.

Lesson Compile-check generated scripts before execution.

2026-11-25 – Cross-Dataset Verification Needle Mismatch
Issue The source verification check searched for `Health_condition is excluded`, but the report writes `` `Health_condition` is excluded `` with backticks.

Impact The first generator run aborted with one failed source check.

Resolution Updated the verification needle to include backticks.

Lesson Verification strings must match source formatting exactly.

2026-11-25 – Cross-Dataset Empty-Line Helper Error
Issue The report builder bound `add` directly to `list.append`, but the generator calls `add()` with no argument for blank lines.

Impact The second generator run failed with a TypeError before writing the report.

Resolution Replaced the bound method with a small helper function that accepts an optional string.

Lesson Reuse explicit helper signatures rather than assuming a bound method accepts default arguments.

2026-11-25 – Cross-Dataset Comparison Scope Limitation
Issue The comparison uses completed reports rather than recomputing raw-data statistics, and the original analyses were not harmonized.

Impact Cross-dataset conclusions are construct-level and confidence is limited; variable-level and identical-outcome claims are unsupported.

Resolution Documented the limitation, reported unequal analysis scopes and validation rules, and regenerated the report with explicit reliability ratings.

Lesson Cross-dataset synthesis must distinguish schema presence, validated evidence, and harmonized measurement.



2026-11-25 – Domain Classification Error

Issue: The agent classified LMS engagement fields as demographic variables.

Why problematic: Engagement metrics describe student behaviour rather than demographic characteristics.

Resolution: Reclassify LMS engagement measures as behavioural or engagement variables.

Lesson: Keyword-based classification may incorrectly assign variables when domain knowledge is required.

2026-11-25 – Depression Full-Screen Identifier Limitation
Issue `student_depression_dataset.csv` contains no stable student identifier, so the stress split-half procedure could not be copied exactly.

Impact Split-half replication is weaker than in the stress blind test and depends on row-position hashes.

Resolution Used deterministic row-position hashes, disclosed the assumption in `results/reports/depression_full_screen.md`, and flagged the limitation in uncertainties.

Lesson Split-half replication should be downgraded when no stable entity identifier exists.

2026-11-25 – Depression Categorical Replication Adaptation
Issue The stress workflow defined split-half replication only for numeric correlations, but most depression predictors are categorical.

Impact Applying the numeric rule literally would have falsely failed all categorical predictors.

Resolution Extended replication to Cramer's V in each half plus non-negative rank agreement of category depression rates; documented the adaptation and its limitation.

Lesson Workflow reuse requires explicit adaptation when variable types differ, and the adaptation must be reported.

2026-11-25 – Original Depression Screening Limitation Confirmed
Issue The original depression EDA screened only five pre-selected variables.

Impact One additional validated predictor, `Home_division`, was missed by the original scope.

Resolution Created `results/reports/depression_full_screen.md` and `results/tables/depression_full_screen_summary.json` using all 12 non-target columns; explicitly reported new predictors, failed predictors, and ranking changes.

Lesson Scope restrictions can materially limit an AI analyst's discovery of weaker but stable associations.

2026-11-25 – Cross-Dataset Source String Mismatch
Issue The updated cross-dataset generator asserted the wrong wording for the depression full-screen scope line.

Impact Verification failed 17/18 checks on "Depression full-screen scope" before the report was written.

Resolution Changed the assertion to the exact phrase "Reviewed all 13 columns and screened all 12 non-target columns." and reran verification, which passed 18/18.

Lesson Source-report assertions must be copied from generated text rather than inferred from adjacent wording.

2026-11-25 – Cross-Dataset Recalculation Limitation
Issue The recalculated comparison and reliability assessment used completed reports rather than recomputing raw-data associations.

Impact Numeric consistency depends on the accuracy of `depression_full_screen.md` and `stress_blind_test.md`.

Resolution Disclosed the dependency in the assumptions, analytical decisions, limitations, and verification notes of `results/reports/cross_dataset_comparison.md`.

Lesson A synthesis can verify internal consistency but should not claim independent statistical recomputation when it did not occur.

2026-11-25 – Cross-Dataset Missing-Value Coverage Check
Issue The comparison generator searched for the phrase "Missing values for every column", but the full-screen report uses the heading "### Missing Values for Every Column".

Impact The comparison report incorrectly stated that the depression per-column missing-value table was absent.

Resolution Corrected the case-sensitive source assertion and regenerated `results/reports/cross_dataset_comparison.md`.

Lesson Case-sensitive verification strings must be checked against exact generated headings, not paraphrased.

2026-11-25 – Project Brief PDF Input Limitation
Issue The built-in PDF reader could not render `project_brief.pdf` to the model.

Impact The assessment criteria could not be read directly from the PDF attachment.

Resolution Extracted the PDF text locally with `pypdf`; the first extraction failed with a Windows `UnicodeEncodeError`, then succeeded after setting stdout to UTF-8.

Lesson Use local PDF text extraction with explicit UTF-8 output when the model cannot accept PDF input.

2026-11-26 – Model Log Verification Regex Error
Issue The verification one-liner for `results/tables/model_call_log.md` used a regex character class containing backticks inside a PowerShell command; PowerShell stripped or altered the quoting, producing `re.PatternError: unterminated character set at position 22`.

Impact The first verification command failed before checking the log fields or referenced artifact paths.

Resolution Re-ran the verification with a backtick-splitting approach using `chr(96)` instead of a regex character class.

Lesson Avoid regex patterns containing shell-sensitive characters in PowerShell one-liners; use simple string splitting or a script file when possible.

2026-11-26 – Summary JSON Inspection Quoting Error
Issue A Python one-liner used nested escaped double quotes inside `exec`; PowerShell altered the quoting and produced `SyntaxError: unterminated string literal`.

Impact The first attempt to inspect summary JSON keys failed before reading either file.

Resolution Re-ran the inspection from a temporary Python script file with explicit UTF-8 reads.

Lesson Use temporary script files for multi-line Python inspection under PowerShell instead of nested one-liners.
