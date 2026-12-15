"""Generate configured Boolean streams and run SATS(Merge) on positive batches."""
import argparse
import hashlib
import json
import math
from pathlib import Path

from algo.streaming import grouped_positives
from .data import BooleanStream
from experiments.runtime import execute
from experiments.verification import digest, require

HERE = Path(__file__).resolve().parent


def load_config():
    return validate_config(json.loads((HERE / 'config.json').read_bytes()))


def validate_config(config):
    """Check input and runtime settings without reading a configuration file."""
    source = config['inputs']
    for key in ('n', 'length', 'functions'):
        require(isinstance(source[key], int) and source[key] > 0, f'Invalid input {key}')
    groups = source['group_sizes']
    require(bool(groups) and len(groups) == len(set(groups)) and
            all(isinstance(g, int) and g > 0 for g in groups), 'Invalid batch sizes')
    require(config['methods'] == ['sats_merge'], 'Streaming supports SATS(Merge)')
    require(math.isfinite(config['seconds_per_address']) and config['seconds_per_address'] > 0,
            'Invalid time budget per address')
    return config


def cases(config, function_id, group_size):
    settings = config['inputs']
    source = BooleanStream(settings['n'], settings['length'], settings['seed'], function_id)
    for index, points in enumerate(grouped_positives(source, group_size)):
        key = f"{settings['seed']}:{function_id}:{group_size}:{index}"
        seed = int.from_bytes(hashlib.sha256(key.encode('utf-8')).digest()[:8], 'big')
        yield dict(id=f'f{function_id}_g{group_size}_b{index}', n=settings['n'],
                   function_id=function_id, g=group_size, group_index=index, seed=seed,
                   points=list(points), points_sha256=digest(points, True))


def run(config, output, *, function_id=None, group_size=None):
    """Run selected streams using one complete configuration dictionary."""
    validate_config(config)
    output = Path(output)
    functions = range(config['inputs']['functions'])
    groups = config['inputs']['group_sizes']
    require(function_id is None or function_id in functions, 'Function ID is not configured')
    require(group_size is None or group_size in groups, 'Batch size is not configured')
    method, = config['methods']
    for function_id in [function_id] if function_id is not None else functions:
        for g in [group_size] if group_size is not None else groups:
            settings = {key: config[key] for key in (
                'max_states', 'candidate_budget', 'beam_width', 'heuristic_weight', 'cache_size')}
            settings['cpu_cores'] = config.get('cpu_cores', 1)
            settings['memory_mib'] = config.get('memory_mib')
            settings['seconds'] = config['seconds_per_address'] * g
            for case in cases(config, function_id, g):
                execute(case, settings, method,
                        output / f'g{g}' / f'f{function_id}' / (case['id'] + '.json'))
            print(function_id, g, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--function', type=int, help='Select a configured function ID')
    parser.add_argument('--g', type=int, help='Select a configured batch size')
    args = parser.parse_args()
    config = load_config()
    run(config, args.output, function_id=args.function, group_size=args.g)


if __name__ == '__main__':
    main()
