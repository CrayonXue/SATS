"""Generate deterministic random batches from config.json and run the methods."""
import argparse
import hashlib
import json
from pathlib import Path
import random

from experiments.runtime import execute
from experiments.verification import digest, require

HERE = Path(__file__).resolve().parent


def inputs(config=None):
    if config is None:
        config = json.loads((HERE / 'config.json').read_bytes())
    settings = config['inputs']
    require(settings['sampling'] == 'floyd', 'Unsupported input sampling algorithm')
    samples = settings['samples_per_condition']
    require(isinstance(samples, int) and samples > 0, 'Invalid sample count')
    cases, seen = [], set()
    for group in settings['groups']:
        for condition in group['conditions']:
            n = condition['n']
            require(isinstance(n, int) and n > 0, 'Invalid input width')
            require(('k' in condition) != ('g' in condition), 'Specify either k or g for each condition')
            if 'k' in condition:
                require(all(isinstance(k, int) and 0 <= k <= n for k in condition['k']), 'Invalid k')
                sizes = [2**k for k in condition['k']]
            else:
                sizes = condition['g']
            for g in sizes:
                require(isinstance(g, int) and 0 < g <= 1 << n, 'Invalid batch size')
                require((n, g) not in seen, 'Duplicate input condition')
                seen.add((n, g))
                for sample in range(samples):
                    parts = [str(group['seed']), str(n), str(g)]
                    if group['seed_tag']:
                        parts.append(group['seed_tag'])
                    parts.append(str(sample))
                    seed = int.from_bytes(hashlib.sha256(':'.join(parts).encode('utf-8')).digest()[:8], 'big')
                    rng = random.Random(seed)
                    points = set()
                    # Floyd sampling: uniform without replacement, using O(g) memory.
                    for offset in range(g):
                        j = (1 << n) - g + offset
                        t = rng.randrange(j + 1)
                        points.add(j if t in points else t)
                    points = sorted(points)
                    cases.append(dict(id=f'n{n}_g{g}_s{sample}', n=n, g=g, sample=sample,
                                      seed=seed, points=points, points_sha256=digest(points)))
    require(bool(cases), 'No input conditions configured')
    return cases


def run(config, output, *, n=None, g=None, sample=None,
        shard_index=0, shard_count=1, abc=None):
    """Run selected cases using one complete configuration dictionary."""
    output = Path(output)
    require(0 <= shard_index < shard_count, 'Invalid shard index/count')
    selected = [c for c in inputs(config) if all(v is None or c[k] == v
                for k, v in [('n', n), ('g', g), ('sample', sample)])]
    require(bool(selected), 'No matching input')
    selected = selected[shard_index::shard_count]
    require(bool(selected), 'Empty shard')
    for case in selected:
        for method in config['methods']:
            execute(case, config, method, output / method / (case['id'] + '.json'), abc)
            print(case['id'], method, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--n', type=int, help='Select a configured input width')
    parser.add_argument('--g', type=int, help='Select a configured batch size')
    parser.add_argument('--sample', type=int, help='Select a configured sample index')
    parser.add_argument('--shard-index', type=int, default=0)
    parser.add_argument('--shard-count', type=int, default=1)
    parser.add_argument('--abc', type=Path)
    args = parser.parse_args()
    config = json.loads((HERE / 'config.json').read_bytes())
    run(config, args.output, n=args.n, g=args.g, sample=args.sample,
        shard_index=args.shard_index, shard_count=args.shard_count, abc=args.abc)


if __name__ == '__main__':
    main()
