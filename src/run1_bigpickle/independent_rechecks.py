from pathlib import Path
import hashlib
import json
import math

import numpy as np
import pandas as pd

OUTPUT_PATH = Path('results/tables/independent_rechecks.md')
TOLERANCE = 1e-12

DATASETS = [
    {
        'name': 'Depression',
        'raw': 'data/raw/student_depression_dataset.csv',
        'reported': 'results/tables/depression_full_screen_summary.json',
        'target': 'Depression',
        'positive': 'Yes',
    },
    {
        'name': 'Stress',
        'raw': 'data/raw/student_stress_dataset.csv',
        'reported': 'results/tables/stress_blind_test_summary.json',
        'target': 'stress_level_3class',
        'positive': '2',
    },
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cramers_v_independent(x: np.ndarray, y: np.ndarray) -> float:
    categories_x, xi = np.unique(x, return_inverse=True)
    categories_y, yi = np.unique(y, return_inverse=True)
    kx, ky = len(categories_x), len(categories_y)
    if min(kx, ky) < 2:
        return 0.0
    table = np.bincount(xi * ky + yi, minlength=kx * ky).reshape(kx, ky).astype(float)
    expected = np.outer(table.sum(axis=1), table.sum(axis=0)) / table.sum()
    chi = float(((table - expected) ** 2 / expected).sum())
    denominator = table.sum() * min(kx - 1, ky - 1)
    return math.sqrt(chi / denominator) if denominator else 0.0


def point_biserial_independent(x: np.ndarray, y: np.ndarray) -> float:
    if len(x) < 2 or np.std(x) == 0 or np.std(y) == 0:
        return 0.0
    return float(np.corrcoef(x, y)[0, 1])


def format_float(value: float, places: int = 12) -> str:
    return f'{float(value):.{places}f}'


def format_status(difference: float) -> str:
    return 'PASS' if float(difference) <= TOLERANCE else 'FAIL'


def load_reported(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8'))


def recompute_dataset(config: dict) -> dict:
    raw_path = Path(config['raw'])
    reported_path = Path(config['reported'])
    reported = load_reported(reported_path)

    frame = pd.read_csv(raw_path, dtype=str, keep_default_na=False, encoding='utf-8-sig')
    rows = int(len(frame))
    columns = int(len(frame.columns))
    target = config['target']
    positive = str(config['positive'])
    y = (frame[target].astype(str) == positive).to_numpy(dtype=int)
    positive_count = int(y.sum())

    target_evidence = reported['target_evidence']
    target_counts = target_evidence.get('target_counts')
    if target_counts:
        reported_positive = int(target_counts[positive])
    else:
        thresholds = target_evidence.get('thresholds', [])
        matching = [item for item in thresholds if str(item.get('class')) == positive]
        if len(matching) != 1:
            raise ValueError(f'Could not identify reported positive count for {config["name"]}')
        reported_positive = int(matching[0]['n'])

    reported_rows_before = int(reported['rows_before_cleaning'])
    reported_rows_after = int(reported['rows_after_cleaning'])
    reported_columns = int(reported['columns'])
    reported_prevalence = reported_positive / reported_rows_after
    recomputed_prevalence = positive_count / rows

    check_rows = []
    for metric, reported_value, recomputed_value in [
        ('Rows before cleaning', reported_rows_before, rows),
        ('Rows after cleaning', reported_rows_after, rows),
        ('Columns', reported_columns, columns),
        ('Target positive count', reported_positive, positive_count),
    ]:
        difference = abs(float(recomputed_value) - float(reported_value))
        check_rows.append(
            {
                'metric': metric,
                'reported': str(reported_value),
                'recomputed': str(recomputed_value),
                'difference': difference,
            }
        )

    prevalence_difference = abs(recomputed_prevalence - reported_prevalence)
    check_rows.append(
        {
            'metric': 'Target prevalence',
            'reported': format_float(reported_prevalence),
            'recomputed': format_float(recomputed_prevalence),
            'difference': prevalence_difference,
        }
    )

    agreement_difference = None
    source_scale = target_evidence.get('source_scale')
    if source_scale is not None and source_scale in frame.columns:
        thresholds = target_evidence.get('thresholds', [])
        matching = [item for item in thresholds if str(item.get('class')) == positive]
        if len(matching) == 1:
            scale = pd.to_numeric(frame[source_scale], errors='raise')
            minimum = float(matching[0]['min'])
            maximum = float(matching[0]['max'])
            inferred_positive = ((scale >= minimum) & (scale <= maximum)).to_numpy(dtype=int)
            recomputed_agreement = float((inferred_positive == y).mean())
            reported_agreement = float(target_evidence['agreement'])
            agreement_difference = abs(recomputed_agreement - reported_agreement)
            check_rows.append(
                {
                    'metric': 'Target-rule agreement',
                    'reported': format_float(reported_agreement),
                    'recomputed': format_float(recomputed_agreement),
                    'difference': agreement_difference,
                }
            )

    association_by_column = {row['column']: row for row in reported['associations']}
    effect_rows = []
    for column in reported['validated_predictors']:
        association = association_by_column[column]
        measure = association['measure']
        if measure == "Cramer's V":
            x = frame[column].astype(str).to_numpy()
            recomputed_effect = cramers_v_independent(x, y)
        elif measure == 'point-biserial r':
            x = pd.to_numeric(frame[column], errors='raise').to_numpy(dtype=float)
            recomputed_effect = point_biserial_independent(x, y)
        else:
            raise ValueError(f'Unsupported measure {measure} for {column}')
        reported_effect = float(association['effect'])
        difference = abs(recomputed_effect - reported_effect)
        effect_rows.append(
            {
                'predictor': column,
                'measure': measure,
                'reported': reported_effect,
                'recomputed': recomputed_effect,
                'difference': difference,
            }
        )

    raw_hash = sha256_file(raw_path)
    reported_hash = str(reported['sha256'])
    return {
        'name': config['name'],
        'raw': config['raw'],
        'reported': config['reported'],
        'raw_hash': raw_hash,
        'reported_hash': reported_hash,
        'raw_hash_match': raw_hash == reported_hash,
        'check_rows': check_rows,
        'effect_rows': effect_rows,
        'prevalence_difference': prevalence_difference,
        'agreement_difference': agreement_difference,
        'max_effect_difference': max(row['difference'] for row in effect_rows),
    }


def write_report(results: list[dict], output_path: Path) -> None:
    lines = []
    lines.append('# Independent Rechecks')
    lines.append('')
    lines.append('Generated by `src/independent_rechecks.py`.')
    lines.append('')
    lines.append('## Scope')
    lines.append('')
    lines.append(
        'This report recomputes row counts, column counts, target prevalence, and validated predictor effect sizes directly from raw CSV files. Reported values are loaded from the exact-value summary JSON files generated by the original analyses. Report tables round effects to three decimals, so these checks use the unrounded JSON values.'
    )
    lines.append('')
    lines.append('No analysis helper module was imported. Point-biserial r was recomputed as the Pearson correlation between the binary target indicator and the numeric predictor. Cramer\'s V was recomputed from the raw contingency table using chi-square divided by `n * min(k - 1, r - 1)`, with no continuity correction. Bootstrap intervals, permutation q-values, and split-half replication were not recomputed because the requested checks concern point estimates only.')
    lines.append('')
    lines.append('A check passes when the absolute difference is at most `1e-12`; integer count checks therefore require exact equality.')
    lines.append('')

    lines.append('## Inputs and Provenance')
    lines.append('')
    lines.append('| Dataset | Raw file | Raw SHA-256 | Reported file | Reported SHA-256 | Raw hash match |')
    lines.append('| --- | --- | --- | --- | --- | --- |')
    for result in results:
        lines.append(
            f'| {result["name"]} | `{result["raw"]}` | `{result["raw_hash"]}` | '
            f'`{result["reported"]}` | `{result["reported_hash"]}` | '
            f'{"yes" if result["raw_hash_match"] else "no"} |'
        )
    lines.append('')

    for result in results:
        lines.append(f'## {result["name"]} Dataset')
        lines.append('')
        lines.append('### Counts and Target Prevalence')
        lines.append('')
        lines.append('| Check | Reported | Recomputed | Absolute difference | Result |')
        lines.append('| --- | ---: | ---: | ---: | --- |')
        for row in result['check_rows']:
            lines.append(
                f'| {row["metric"]} | {row["reported"]} | {row["recomputed"]} | '
                f'{format_float(row["difference"])} | {format_status(row["difference"])} |'
            )
        lines.append('')
        lines.append('### Validated Predictor Effect Sizes')
        lines.append('')
        lines.append('| Predictor | Measure | Reported effect | Recomputed effect | Absolute difference | Result |')
        lines.append('| --- | --- | ---: | ---: | ---: | --- |')
        for row in result['effect_rows']:
            lines.append(
                f'| {row["predictor"]} | {row["measure"]} | {format_float(row["reported"])} | '
                f'{format_float(row["recomputed"])} | {format_float(row["difference"])} | '
                f'{format_status(row["difference"])} |'
            )
        lines.append('')
        lines.append(
            f'Maximum validated effect-size absolute difference for {result["name"]}: '
            f'**{format_float(result["max_effect_difference"])}**.'
        )
        lines.append('')

    depression = results[0]
    stress = results[1]
    count_diffs = [
        row['difference']
        for result in results
        for row in result['check_rows']
        if row['metric'] in {'Rows before cleaning', 'Rows after cleaning', 'Columns', 'Target positive count'}
    ]
    prevalence_diffs = [result['prevalence_difference'] for result in results]
    effect_diffs = [result['max_effect_difference'] for result in results]
    agreement_diffs = [result['agreement_difference'] for result in results if result['agreement_difference'] is not None]
    all_diffs = count_diffs + prevalence_diffs + effect_diffs + agreement_diffs
    overall_pass = all(difference <= TOLERANCE for difference in all_diffs) and all(result['raw_hash_match'] for result in results)

    lines.append('## Maximum Differences')
    lines.append('')
    lines.append('| Metric | Depression | Stress | Overall maximum |')
    lines.append('| --- | ---: | ---: | ---: |')
    lines.append(f'| Count absolute difference | {format_float(max(row["difference"] for row in depression["check_rows"] if row["metric"] in {"Rows before cleaning", "Rows after cleaning", "Columns", "Target positive count"}))} | {format_float(max(row["difference"] for row in stress["check_rows"] if row["metric"] in {"Rows before cleaning", "Rows after cleaning", "Columns", "Target positive count"}))} | {format_float(max(count_diffs))} |')
    lines.append(f'| Target prevalence absolute difference (proportion) | {format_float(depression["prevalence_difference"])} | {format_float(stress["prevalence_difference"])} | {format_float(max(prevalence_diffs))} |')
    lines.append(f'| Target prevalence absolute difference (percentage points) | {format_float(depression["prevalence_difference"] * 100)} | {format_float(stress["prevalence_difference"] * 100)} | {format_float(max(prevalence_diffs) * 100)} |')
    lines.append(f'| Validated effect-size maximum absolute difference | {format_float(depression["max_effect_difference"])} | {format_float(stress["max_effect_difference"])} | {format_float(max(effect_diffs))} |')
    stress_agreement = stress['agreement_difference'] if stress['agreement_difference'] is not None else 0.0
    lines.append(f'| Target-rule agreement absolute difference | not applicable | {format_float(stress_agreement)} | {format_float(max(agreement_diffs) if agreement_diffs else 0.0)} |')
    lines.append('')
    lines.append('## Final Verification Result')
    lines.append('')
    lines.append(f'Overall result: **{"PASS" if overall_pass else "FAIL"}**.')
    lines.append('')
    if overall_pass:
        lines.append('All recomputed counts, prevalence values, validated effect sizes, and available target-rule agreement values matched the reported values within `1e-12`. Raw file SHA-256 hashes also matched the hashes stored in the reported summaries.')
    else:
        lines.append('At least one recomputed value did not match the reported value or a raw hash did not match. Treat the affected result as unsupported until investigated.')
    lines.append('')
    lines.append('## Limitations')
    lines.append('')
    lines.append('- These checks verify point estimates only.')
    lines.append('- Bootstrap confidence intervals, permutation p-values, Benjamini-Hochberg q-values, and split-half replication are not recomputed here.')
    lines.append('- Cramer\'s V and point-biserial r are descriptive association measures on different scales; these rechecks do not convert between them or support causal interpretation.')
    lines.append('- Reported values are taken from generated summary JSON files; report markdown tables round effects to three decimals.')

    output_path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main() -> None:
    results = [recompute_dataset(config) for config in DATASETS]
    write_report(results, OUTPUT_PATH)


if __name__ == '__main__':
    main()
