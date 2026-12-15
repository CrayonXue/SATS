"""Summarize paired random-batch results produced by the release runner."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import statistics

from .run import HERE, inputs
from experiments.verification import digest, require, verify, write_csv

def analyze(config, results, output, *, verify_circuits=False):
    """Analyze raw records against the supplied complete configuration."""
    results, output = Path(results), Path(output)
    methods = config['methods']
    cases = {(c['n'], c['g'], c['sample']): c for c in inputs(config)}
    rows, seen, values, budgets = [], set(), defaultdict(list), set()
    for path in sorted(results.glob('*/*.json')):
        item = json.loads(path.read_bytes())
        identity = item['identity']
        method = identity['method']
        if method not in methods:
            continue
        require(item['status'] == 'complete', 'Failed run in result set')
        case = identity['case']
        key = case['n'], case['g'], case['sample']
        require(key in cases and (*key, method) not in seen, 'Duplicate or unexpected case')
        require(case['seed'] == cases[key]['seed'], 'Input seed differs')
        source_digest = digest(case['points'])
        require(source_digest == cases[key]['points_sha256'], 'Unpaired input')
        budgets.add(identity['settings']['seconds'])
        solution = item['solution']
        if verify_circuits:
            verify(key[0], cases[key]['points'], solution, method)
        cost = solution['total_cost']
        initial = 2 * key[0] * key[1]
        reduction = 1 - cost / initial
        seen.add((*key, method))
        values[key[0], key[1], method].append(reduction)
        rows.append(dict(n=key[0], g=key[1], sample=key[2], method=method, total_cost=cost,
                         initial_cost=initial, reduction=reduction, points_sha256=source_digest))
    require(seen == {(*k, m) for k in cases for m in methods}, 'Missing paired results')
    require(len(budgets) == 1, 'Mixed time budgets')
    summary = [dict(n=n, g=g, method=m, count=len(v), mean=statistics.mean(v),
                    sample_sd=statistics.stdev(v) if len(v) > 1 else None) for (n, g, m), v in sorted(values.items())]
    write_csv(output / 'paired_results.csv', rows)
    write_csv(output / 'summary.csv', summary)
    seconds = next(iter(budgets))
    report = dict(complete=True, source='current_algorithm', certificates=len(rows),
                  circuit_audit=verify_circuits, conditions=len(summary),
                  budget_seconds=seconds)
    (output / 'verification.json').write_text(json.dumps(report, indent=2))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--verify-circuits', action='store_true', help='Verify exact support and recompute circuit cost')
    args = parser.parse_args()
    config = json.loads((HERE / 'config.json').read_bytes())
    report = analyze(config, args.results, args.output, verify_circuits=args.verify_circuits)
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
