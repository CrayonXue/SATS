"""Input identity, exact circuit support and control-count verification."""
import csv
import hashlib
import json
from pathlib import Path

from algo.esop_tools import apply_gate, equivalent, linear_cost, minterms, validate_points
from algo.epoe import verify_sparse

def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(points, streaming=False):
    text = json.dumps(sorted(points), separators=(',', ':')) if streaming else ','.join(map(str, sorted(points)))
    return hashlib.sha256(text.encode()).hexdigest()


def matches_support(n, cover, points):
    """Expand sparse cubes exactly, with symbolic verification for large cubes."""
    if sum(1 << (n - mask.bit_count()) for mask, _ in cover) > 1000000:
        return equivalent(cover, minterms(n, points), n)
    support = set()
    for mask, value in cover:
        addresses = [value]
        for bit in range(n):
            if not mask & (1 << bit):
                addresses += [address | (1 << bit) for address in addresses]
        support.symmetric_difference_update(addresses)
    return support == points


def verify(n, points, solution, method):
    state = validate_points(n, points)
    if method == 'epoe':
        cost = verify_sparse(n, state, solution['terms'])['total_cost']
    else:
        gates = solution.get('gates') or []
        require(method != 'abc' or not gates, 'ABC baseline contains address transformations')
        for mask, value, target in gates:
            require(0 <= mask < 1 << n and 0 <= target < n, 'Invalid gate width')
            state = apply_gate(state, (mask, value, target))
        for mask, value in solution['cover']:
            require(0 <= mask < 1 << n and 0 <= value <= mask and value & ~mask == 0, 'Invalid cube')
        require(matches_support(n, solution['cover'], state), 'Incorrect circuit support')
        cost = linear_cost(solution['cover'], gates)
    require(cost == solution['total_cost'], 'Incorrect circuit cost')
    return cost


def write_csv(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    require(bool(rows), 'No rows to write')
    with path.open('w', newline='', encoding='utf-8') as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
