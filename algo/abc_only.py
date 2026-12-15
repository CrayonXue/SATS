"""ABC ESOP minimization on the original function, with no circuit transform."""
import random
import subprocess

from .esop_tools import (equivalent, linear_cost, merge_disjoint, minterms,
                         normalize, validate_points)


def optimize_cover_only(n, points, *, backend, seed=0, on_improvement=None):
    """One verified covering portfolio; callers can vary seed/ABC quality.

    Shuffling PLA columns changes only the minimizer's variable ordering. All
    output literals are mapped back to their original qubits. No gate is added
    or applied to the function implemented by the returned cover. The result
    is the best cover found, not a proof of minimum ESOP cost.
    """
    original = validate_points(n, points)
    order = list(range(n))
    random.Random(seed).shuffle(order)
    permuted = frozenset(sum(((x >> old) & 1) << new for new, old in enumerate(order))
                          for x in original)

    def restore(mask):
        return sum(((mask >> new) & 1) << old for new, old in enumerate(order))

    best = merge_disjoint(n, original)
    best_cost = linear_cost(best)
    def candidates():
        yield merge_disjoint(n, permuted)
        yield from getattr(backend, 'iter_covers', backend.covers)(n, permuted)

    timeouts = 0
    try:
        for candidate in candidates():
            candidate = normalize(candidate, n)
            cover = normalize(((restore(mask), restore(value)) for mask, value in candidate), n)
            if not equivalent(cover, minterms(n, original), n):
                raise ValueError('backend cover is not equivalent to the original function')
            cost = linear_cost(cover)
            if cost < best_cost:
                best, best_cost = cover, cost
                if on_improvement is not None:
                    on_improvement(dict(cover=best, gates=(), total_cost=best_cost))
    except subprocess.TimeoutExpired:
        timeouts = 1
    return dict(success=True, metric='ancilla_controls_v1', initial_cost=2*n*len(original),
                total_cost=best_cost, cover_cost=best_cost, transform_cost=0,
                no_trans_cost=best_cost, cover=best, gates=(), final_points=original,
                backend_timeouts=timeouts)
