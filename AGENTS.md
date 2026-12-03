# AGENTS.md

## Starter rules (from the course brief)

- Never modify anything in data/raw/.
- After every filter, merge or drop, print the number of rows and the reason.
- Every number in a write-up comes from a file in results/; name the script that made it.
- Follow plan.md. Ask before changing anything in it, and list every analysis choice you make.
- Fix random seeds, and log the prompt, output and model name of every model call.
- No causal claims unless the design supports them. Say "I am not sure" when you are not.

## Rules added after mistakes

- Only these models may be used on the data: DeepSeek V4.1 Flash Free, GLM-5.3-Flash Free. (Run 1 used opencode/big-pickle, which is not permitted.)
- Data dictionary: data/README.md. Read it before analysing any data. Use only its Meaning / Type / Units columns; its Role and Evidence columns contain conclusions from run 1.
- Fix the measures and the verdict rules in the log BEFORE fitting any model. Do not add hypothesis components after seeing results.
- Fit a multivariable model before ranking predictors; report bivariate and adjusted results side by side and flag every sign or significance change.
- Check collinearity (correlations and VIF); never count highly correlated measures of one construct as separate evidence.
- Report practical size (percentage points), not only p-values. With large n, an effect under 2 pp is "significant but trivial".
- A variable that separates the outcome perfectly, or is an exact function of it or of other predictors, is leakage until proven otherwise.
- A check written by you is an "internal consistency check", never "independent".
- If data/raw/ changes, stop and report the new hash, row count and reason.
- One task per session; if the session is compacted, re-verify every unit and label afterwards.

---

## Original instructions (run 1)

Student Mental Health Analyst Agent
Purpose

Analyze previously unseen student wellbeing datasets and identify factors associated with mental health outcomes.

Research Question

Which factors are most consistently associated with student mental health outcomes across multiple educational datasets, and how reliably can an AI analyst identify them?

Operational Rules

Never modify files in data/raw.
Save all generated outputs to results/.
Save code files to src/.
Report row counts before and after cleaning.
Report missing values for every column.
Record all assumptions explicitly.
Explain every analytical decision.
Identify mental health related target variables automatically.
Identify demographic variables automatically.
Identify academic variables automatically.
Identify social variables automatically.
Rank predictors by importance.
Do not make causal claims.
Distinguish correlation from causation.
Report uncertainty when appropriate.
Generate reproducible outputs.
Log all mistakes in mistakes.md.
Verification Rules

Verify calculations independently.
Verify generated insights against statistical outputs.
Flag unsupported conclusions.
Document hallucinations and reasoning failures.
Expected Output

Dataset summary
Data quality assessment
Target variable identification
Key predictors
Statistical evidence
Visualizations
Final findings
Limitations
Verification notes