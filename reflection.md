# Reflection

**What I did.** I used an AI agent (OpenCode) to find which factors are most consistently linked to student mental health in two datasets: depression (4,464 students) and stress (99,181). Run 1 (big-pickle) worked over several sessions with little control from me. Run 2 (DeepSeek) worked in one fresh session, with rules I fixed before it saw any result. I then recomputed the headline numbers myself in Excel. The runs disagreed: run 1 called academic performance "the clearest consistent factor"; run 2 found no factor consistent across both datasets.

## What went wrong, and why

1. **Weak method that the agent never questioned.** Run 1 tested one variable at a time. In a joint model, gender went from no effect (OR 1.04, p = 0.62) to a strong one (OR 0.59, p < 0.001), because 81% of men were single. *Why:* the agent follows the plan literally; it does not ask what the data need.
2. **One construct counted six times.** Four academic scores correlated at 0.76–0.95, yet run 1 reported "six validated academic fields". The GPA odds ratio moved from 0.93 to 1.28 to 0.99 (p = 0.47) depending on one collinear variable. *Why:* the agent wrote a rule for this, but its code stopped at VIF < 10, so the rule was never applied.
3. **Significant treated as important.** With 99,181 rows, attendance (r = −0.02, about 0.05% of variance) was "significant". *Why:* the agent reported p-values but never asked how large an effect must be to matter.
4. **Moving goalposts and changing data.** Run 1 added a factor to my hypothesis and wrote the falsification rule after seeing results. The stress file also shrank from 289,161 rows (0 of 36 predictors validated) to 99,181 (12 validated) with no explanation. *Why:* nothing forced the agent to fix its rules in advance or report changes to its inputs.

## How I found out

I compared the runs, rebuilt key numbers in Excel with formulas on the raw data (Single students: 1,007 / 2,803 = 35.9% depressed; `Health_condition` = Critical: 634 of 634), and checked that `at_risk` follows an exact formula (0 mismatches in 99,181 rows). I also made a mistake myself: my first result was 0.627, because I divided by all students instead of only single ones.

## What it implies for next time

The agent's arithmetic was reliable; its judgement was not. As in Bertran et al. and Kohler et al., two runs answered the same question differently, and, as Alizadeh et al. warn, the first answer leaned towards what I hoped to find. Context also mattered: I told run 2 to ignore one README column, but it had already read it and repeated that list, and after the session was compacted (about 178,000 tokens) a unit label switched from "per point" to "per SD".

Next time I will (1) fix measures and decision rules before any analysis, (2) ask for a multivariable model and effects in percentage points from the start, (3) run each question twice in fresh sessions, (4) keep files the agent should not see outside its folder, and (5) recompute the headline number myself before trusting the conclusion. The agent saved me hours of coding, but deciding what a good analysis looks like stayed my job.
