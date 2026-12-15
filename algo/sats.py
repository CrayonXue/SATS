"""Support-guided address-transformation search with Merge or ABC covers."""
from collections import OrderedDict
from copy import copy
from functools import lru_cache
import heapq
import itertools
import math
import subprocess
import time

from .candidate_moves import candidate_moves
from .cost_model import METRIC, direct_cost
from .esop_tools import apply_gate, equivalent, linear_cost, merge_disjoint, minterms, normalize, validate_points


class _SearchTimeout(TimeoutError):
    """Distinguish a search deadline from the symbolic verifier's node limit."""


def _abc_cover(n, state, backend, deadline):
    """Keep the cheapest verified ABC objective completed within the budget."""
    if time.perf_counter() >= deadline:
        raise _SearchTimeout('ABC deadline expired')
    target = minterms(n, state)
    best = None
    try:
        for item in backend.iter_candidates(n, state):
            if time.perf_counter() >= deadline:
                break
            if item['source'] not in ('abc_normal', 'abc_quantum') or item['quality'] != backend.quality:
                raise ValueError('Unexpected ABC objective or quality')
            cover = normalize(item['cover'], n)
            if not equivalent(cover, target, n):
                raise ValueError('ABC cover is not equivalent to the requested support')
            cost = linear_cost(cover)
            if time.perf_counter() >= deadline:
                break
            if best is None or cost < best[0]:
                best = cost, cover, item['source']
    except subprocess.TimeoutExpired as exc:
        if best is None:
            raise _SearchTimeout('ABC timed out before returning a verified cover') from exc
    if best is not None:
        return best
    if time.perf_counter() >= deadline:
        raise _SearchTimeout('ABC deadline expired before a cover was verified')
    raise RuntimeError('ABC returned no cover')


def sats(n, points, *, method='merge', backend=None, max_states=64,
         candidate_budget=256, beam_width=24, heuristic_weight=1.5, seed=0,
         time_limit=None, cache_size=4096, on_improvement=None):
    """Run SATS with a per-search LRU cache keyed by the transformed support.

    For method='abc', pass an ABCSearchBackend with an absolute perf_counter
    deadline. The earlier of that deadline and time_limit (seconds) applies.
    A timeout returns the best verified solution, or raises TimeoutError if
    the initial support has no verified ABC solution.
    """
    method = method.lower()
    if method not in ('merge', 'abc'):
        raise ValueError("method must be 'merge' or 'abc'")
    if method == 'merge' and backend is not None:
        raise ValueError("An ABC backend requires method='abc'")
    if method == 'abc' and not callable(getattr(backend, 'iter_candidates', None)):
        raise ValueError("method='abc' requires an ABCSearchBackend")
    original = validate_points(n, points)
    for name, value, minimum in [('max_states', max_states, 0),
                                  ('candidate_budget', candidate_budget, 1),
                                  ('beam_width', beam_width, 1),
                                  ('cache_size', cache_size, 1)]:
        if not isinstance(value, int) or value < minimum:
            raise ValueError(f'{name} must be an integer >= {minimum}')
    if not math.isfinite(heuristic_weight) or heuristic_weight < 0:
        raise ValueError('heuristic_weight must be finite and nonnegative')
    if time_limit is not None and (not math.isfinite(time_limit) or time_limit <= 0):
        raise ValueError('time_limit must be positive and finite')
    deadline = math.inf if time_limit is None else time.perf_counter() + time_limit
    if method == 'abc':
        # Limit subprocesses without changing a caller's reusable backend.
        backend = copy(backend)
        deadline = min(deadline, backend.deadline)
        backend.deadline = deadline

    @lru_cache(maxsize=cache_size)
    def evaluate(state):
        if method == 'abc':
            return _abc_cover(n, state, backend, deadline)
        cover = merge_disjoint(n, state)
        return linear_cost(cover), cover, 'merge'

    initial_h, cover, source = evaluate(original)
    best = (initial_h, original, (), cover, source)

    def publish():
        if on_improvement is not None:
            cost, _, gates, cover, source = best
            on_improvement(dict(total_cost=cost, gates=gates, cover=cover, cover_source=source))

    publish()
    serial = itertools.count()
    pending = [(heuristic_weight * initial_h, next(serial), 0, original, ())]
    visited = OrderedDict([(original, 0)])
    expanded = 0
    stopped = 'max_states'
    while pending and expanded < max_states:
        if time.perf_counter() >= deadline:
            stopped = 'time_limit'
            break
        _, _, g, state, path = heapq.heappop(pending)
        if g > visited.get(state, math.inf):
            continue
        if g >= best[0]:
            continue
        expanded += 1
        for move in candidate_moves(n, state, candidate_budget, seed + expanded):
            if time.perf_counter() >= deadline:
                stopped = 'time_limit'
                break
            new_g = g + sum(2 * m.bit_count() for m, _, _ in move)
            if new_g >= best[0]:
                continue
            child = state
            for gate in move:
                child = apply_gate(child, gate)
            if new_g >= visited.get(child, math.inf):
                continue
            visited[child] = new_g
            visited.move_to_end(child)
            while len(visited) > cache_size:
                visited.popitem(last=False)
            try:
                h, cover, source = evaluate(child)
            except _SearchTimeout:
                stopped = 'time_limit'
                break
            child_path = path + move
            if new_g + h < best[0]:
                best = (new_g + h, child, child_path, cover, source)
                publish()
            priority = new_g + heuristic_weight * h
            heapq.heappush(pending, (priority, next(serial), new_g, child, child_path))
            # Trim during expansion: no transient queue proportional to branching.
            if len(pending) > 2 * beam_width:
                pending = heapq.nsmallest(beam_width, pending)
                heapq.heapify(pending)
        if len(pending) > beam_width:
            pending = heapq.nsmallest(beam_width, pending)
            heapq.heapify(pending)
        if stopped == 'time_limit':
            break
    if time.perf_counter() >= deadline:
        stopped = 'time_limit'
    elif not pending and stopped != 'time_limit':
        stopped = 'exhausted'

    cost, state, path, cover, source = best
    return dict(success=True, metric=METRIC, search_engine=f'sats_{method}',
                initial_cost=direct_cost(n, len(original)), no_trans_cost=initial_h,
                total_cost=cost, final_points=state, gates=path, cover=cover,
                cover_source=source, stop_reason=stopped)
