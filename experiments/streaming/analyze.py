"""Summarize per-stream total-cost reductions and configured gate distributions."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import statistics

from .data import gate_statistics
from .run import cases, load_config, validate_config
from experiments.verification import require, verify, write_csv


def analyze(config, results, output, *, verify_circuits=False):
    """Analyze raw records against the supplied complete configuration."""
    results, output = Path(results), Path(output)
    validate_config(config)
    source, distribution = config['inputs'], config['gate_distribution']
    require(distribution['group_size'] in source['group_sizes'], 'Gate distribution batch size is not configured')
    for component, arities in distribution['controls'].items():
        require(component in ('transform_mcx', 'cover_mcx') and bool(arities) and
                len(arities) == len(set(arities)) and
                all(isinstance(k, int) and 0 <= k <= source['n'] for k in arities),
                'Invalid gate distribution controls')
    require(bool(distribution['controls']), 'No gate distribution components configured')
    require(set(distribution['bins']) == set(distribution['controls']), 'Missing gate-count bins')
    for bins in distribution['bins'].values():
        require(bool(bins) and bins[0] == 0 and all(isinstance(x, int) and x >= 0 for x in bins)
                and all(a < b for a, b in zip(bins, bins[1:])), 'Invalid gate-count bins')
    method, = config['methods']
    remaining = set(results.glob('g*/f*/*.json'))
    streams, reductions, frequencies = [], defaultdict(list), Counter()
    certificates = 0
    for function_id in range(source['functions']):
        for g in source['group_sizes']:
            initial, cost, groups = 0, 0, 0
            for case in cases(config, function_id, g):
                path = results / f'g{g}' / f'f{function_id}' / (case['id'] + '.json')
                require(path in remaining, f'Missing streaming result: {path}')
                remaining.remove(path)
                item = json.loads(path.read_bytes())
                require(item['status'] == 'complete', 'Incomplete stream result')
                identity = item['identity']
                require(identity['method'] == method and identity['case'] == case, 'Stream input or method differs')
                require(identity['settings']['seconds'] == config['seconds_per_address'] * g,
                        'Stream time budget differs from config')
                solution = item['solution']
                if verify_circuits:
                    verify(source['n'], case['points'], solution, method)
                counts = gate_statistics(solution, source['n'])
                require(counts['total_controls'] == solution['total_cost'], 'Gate costs differ')
                if g == distribution['group_size']:
                    for component, arities in distribution['controls'].items():
                        for arity in arities:
                            frequencies[component, arity, counts[component].get(str(arity), 0)] += 1
                initial += 2 * source['n'] * len(case['points'])
                cost += solution['total_cost']
                groups += 1
            require(initial > 0, f'Function {function_id} has no positive samples; reduction is undefined')
            reduction = 1 - cost / initial
            reductions[g].append(reduction)
            streams.append(dict(function_id=function_id, g=g, groups=groups,
                                initial_cost=initial, total_cost=cost, reduction=reduction))
            certificates += groups
    require(not remaining, 'Unexpected or duplicate streaming result files')
    summary = [dict(g=g, functions=len(v), mean=statistics.mean(v),
                    sample_sd=statistics.stdev(v) if len(v) > 1 else None)
               for g, v in sorted(reductions.items())]
    write_csv(output / 'streams.csv', streams)
    write_csv(output / 'summary.csv', summary)
    write_csv(output / 'gate_frequencies.csv', [dict(g=distribution['group_size'], component=c,
              controls=k, gates=count, groups=frequency) for (c, k, count), frequency in sorted(frequencies.items())])
    report = dict(complete=True, source='current_algorithm', certificates=certificates,
                  circuit_audit=verify_circuits, streams=len(streams),
                  aggregation='total_cost_ratio', gate_distribution=distribution)
    (output / 'verification.json').write_text(json.dumps(report, indent=2))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--verify-circuits', action='store_true', help='Verify exact support and recompute circuit cost')
    args = parser.parse_args()
    config = load_config()
    report = analyze(config, args.results, args.output, verify_circuits=args.verify_circuits)
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
