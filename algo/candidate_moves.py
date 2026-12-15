"""Support-guided proposals shared by both SATS evaluators."""
from collections import Counter
import itertools
import random


def candidate_moves(n, points, budget, seed):
    """Mix low-control gates and data-guided multi-gate alignments.

    At most 16*|points| pairs are inspected, rather than all pairs. Frequent
    XOR differences expose repeated structure; near pairs supply local gains.
    Reservoir sampling avoids allocating n*(n-1) gates for large n.
    """
    if len(points) < 2:
        return
    rng = random.Random(seed)
    ordered = sorted(points)
    anchors = rng.sample(ordered, min(16, len(ordered)))
    differences = Counter(a ^ b for a in anchors for b in ordered if a != b)
    # Rank by how many literal cancellations one alignment can unlock per gate.
    patterns = sorted(differences, key=lambda d: (
        -differences[d] / max(1, d.bit_count() - 1), d.bit_count(), d))
    macros, guarded = [], []
    full = (1 << n) - 1
    # Bound proposal construction too, including cases that yield duplicates.
    for diff in patterns[:budget]:
        bits = [i for i in range(n) if diff >> i & 1]
        if len(bits) < 2:
            continue
        rng.shuffle(bits)
        for pivot_index in bits[:2]:
            pivot = 1 << pivot_index
            move = tuple((pivot, pivot, target) for target in bits if target != pivot_index)
            macros.append(move)
            # Localize the same alignment to either polarity of a shared bit.
            common = full ^ diff
            if common:
                guards = [i for i in range(n) if common >> i & 1]
                guard = 1 << rng.choice(guards)
                a = next(a for a in anchors if a ^ diff in points)
                mask = pivot | guard
                guarded.append(tuple((mask, pivot | (a & guard), t)
                                     for _, _, t in move))
        if len(macros) >= budget:
            break
    singles = []
    count = n * (n - 1)
    for index in rng.sample(range(count), min(count, budget)):
        control, target = divmod(index, n - 1)
        target += target >= control
        singles.append(((1 << control, 1 << control, target),))
    emitted = set()
    # Round-robin prevents one family from consuming the whole budget.
    for group in itertools.zip_longest(macros, singles, guarded):
        for move in group:
            if move is not None and move not in emitted:
                emitted.add(move)
                yield move
                if len(emitted) >= budget:
                    return
