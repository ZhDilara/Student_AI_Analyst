# Analyst-on-Demand for Student Mental Health Datasets

Individual AI Project, 20595 Business Analytics (Bocconi, 2026).

**Question:** Which factors are most consistently associated with student mental health outcomes across multiple educational datasets, and how reliably can an AI analyst identify them?

**Short answer:** No factor is consistently associated with the outcome across both datasets. Academic performance is associated with lower odds of depression in one dataset and has no effect on stress in the other; social support and academic pressure cannot be tested, because their only measures are constant. On reliability: two AI runs on the same data reached opposite conclusions, and every correction came from human review.

## Where to find each part

| Deliverable | File |
|---|---|
| Error analysis | [`error_analysis.md`](error_analysis.md) |
| Reflection | [`reflection.md`](reflection.md) |
| Code of the agents | `src/` (see below) |
| **Final analysis report** | [`analysis_report.md`](analysis_report.md) (also as `analysis_report.pdf`) |
| Technical report of run 2 (written by the agent) | [`results/rerun_deepseek_agent/report.md`](results/rerun_deepseek_agent/report.md) |
| Research question, hypothesis | [`plan.md`](plan.md) |
| Standing instructions given to the agent | [`AGENTS.md`](AGENTS.md) |
| Data dictionary | [`data/README.md`](data/README.md) |
| Manual check without the agent | `docs/manual_check/` |

## Repository structure

```
.
├── README.md                     this file: start here
├── analysis_report.md / .pdf     FINAL ANALYSIS REPORT
├── error_analysis.md             errors found, where, and how they were analysed
├── reflection.md / .pdf          one-page reflection
├── plan.md                       question, hypothesis, falsification criterion
├── AGENTS.md                     standing instructions for the OpenCode agent
├── mistakes.md                   mistake log kept by the agent during run 1
├── data/
│   ├── raw/                      the two datasets (never edited)
│   └── README.md                 column dictionary
├── src/
│   ├── rerun_deepseek_agent/     RUN 2 scripts 01–11, in run order (the analysis used in the report)
│   ├── final_report_figures.py   draws the two figures in analysis_report.md from run-2 outputs
│   └── run1_bigpickle/           RUN 1 scripts (superseded, kept as evidence)
├── results/
│   ├── rerun_deepseek_agent/     RUN 2 outputs: tables, model results, figures, technical report.md
│   ├── final_report/             the two figures used in analysis_report.md
│   └── run1_bigpickle/           RUN 1 outputs: reports/, tables/, figures/ (superseded, kept as evidence)
├── logs/
│   └── rerun_deepseek_agent_log.md   RUN 2: full prompt, pre-registration, every unrequested choice, deviations, changes after review
└── docs/
    ├── manual_check/             Excel recomputation with formulas and screenshots (no agent)
    ├── archive/                  run-1 self-review files written by the agent
    └── project_brief.pdf         course brief
```

**What to read, in order:** `analysis_report.md` → `error_analysis.md` → `reflection.md`. Everything in `run1_bigpickle/` is the first, superseded run; it is kept only because `error_analysis.md` cites it as evidence.

## The two runs

| | Run 1 | Run 2 |
|---|---|---|
| Model | `opencode/big-pickle` (not on the permitted list; see `error_analysis.md` E10) | DeepSeek V4.1 Flash Free |
| Mode | agent, several sessions | agent, one fresh session; plan approved before execution |
| Inputs | everything in the folder | raw CSVs, `plan.md`, `AGENTS.md`, column meanings from `data/README.md` only |
| Method | bivariate screening | bivariate + multivariable logistic regression, VIF, practical-importance rule |
| Rules fixed before results | no | yes (log §2) |
| Main report | `results/run1_bigpickle/reports/final_report.md` | `results/rerun_deepseek_agent/report.md` |

Run 1 files were moved into `run1_bigpickle/` folders for clarity; their content is unchanged, so paths written inside run-1 files refer to the original layout (`results/reports/`, `src/*.py`).

## How to reproduce run 2

Requires [uv](https://docs.astral.sh/uv/). From the repository root:

```bash
for f in src/rerun_deepseek_agent/[0-9]*.py; do
  uv run --with pandas,numpy,scipy,statsmodels,matplotlib python "$f"
done
```

Outputs are written to `results/rerun_deepseek_agent/`. Seed 42. Script `10_internal_consistency.py` writes `10_verification.txt`; it is a consistency check written by the same agent, not an independent verification.

## Notes

- The data appear synthetic (constant columns, exact algebraic relations between scores); see `error_analysis.md` E9. Findings say little about real students.
- No causal claims are made.
- Cleaned copies of the data (`01_depression_clean.csv`, `02_stress_clean.csv`) are written by run-2 scripts 01–02 to `results/rerun_deepseek_agent/` and read by the later scripts.
