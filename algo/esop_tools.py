"""ESOP cubes use (fixed_mask, value_mask) with qubit zero in the low bit."""
from __future__ import annotations

from functools import lru_cache
import itertools
import math


def validate_points(n, points):
    if not isinstance(n, int) or n < 1:
        raise ValueError('n must be a positive integer')
    values = list(points)
    if any(not isinstance(x, int) or x < 0 or x.bit_length() > n for x in values):
        raise ValueError('points must be integers in [0, 2**n)')
    if len(set(values)) != len(values):
        raise ValueError('duplicate addresses: group samples without losing multiplicities first')
    return frozenset(values)


def normalize(cubes, n):
    parity = set()
    for mask, value in cubes:
        if mask < 0 or mask.bit_length() > n or value < 0 or value & ~mask:
            raise ValueError('invalid cube mask/value')
        cube = (mask, value)
        if cube in parity:
            parity.remove(cube)
        else:
            parity.add(cube)
    return tuple(sorted(parity))


def minterms(n, points):
    return tuple(((1 << n) - 1, x) for x in sorted(points))


def equivalent(left, right, n, node_budget=100000):
    """Exact symbolic Shannon check; fail closed if its explicit budget is exceeded."""
    difference = normalize(tuple(left) + tuple(right), n)
    visits = 0

    @lru_cache(maxsize=None)
    def zero(cubes):
        nonlocal visits
        visits += 1
        if visits > node_budget:
            raise TimeoutError('symbolic ESOP verification node budget exceeded')
        if not cubes:
            return True
        mask = 0
        for fixed, _ in cubes:
            mask |= fixed
        if not mask:
            return False
        bit = mask & -mask
        for value in (0, bit):
            child = normalize(((m & ~bit, v & ~bit) for m, v in cubes
                               if not m & bit or v & bit == value), n)
            if not zero(child):
                return False
        return True

    return zero(difference)


def merge_disjoint(n, points):
    """Merge sibling cubes only; every intermediate cover remains a partition.

    One pass over dimensions suffices for this deterministic dyadic partition.
    Work O(n*b) dictionary operations, at most b cubes for b input points.
    """
    cubes = set(minterms(n, points))
    for i in range(n):
        bit = 1 << i
        for mask, value in tuple(cubes):
            if not mask & bit or value & bit or (mask, value) not in cubes:
                continue
            sibling = (mask, value | bit)
            if sibling in cubes:
                cubes.remove((mask, value))
                cubes.remove(sibling)
                cubes.add((mask ^ bit, value))
    return tuple(sorted(cubes))


def apply_gate(points, gate):
    mask, value, target = gate
    if mask < 0 or value < 0 or value & ~mask or target < 0 or mask & (1 << target):
        raise ValueError('invalid reversible gate')
    return frozenset(x ^ (1 << target) if x & mask == value else x for x in points)


def partition_cover(cubes):
    isolated, joint = [], []
    for i, (mask, value) in enumerate(cubes):
        overlap = any(i != j and not ((value ^ v) & mask & m)
                      for j, (m, v) in enumerate(cubes))
        (joint if overlap else isolated).append((mask, value))
    return isolated, joint


def linear_cost(cubes, gates=(), all_parity=True):
    """Uniform clean-ancilla count; all_parity is retained for API compatibility."""
    from .cost_model import esop_cost
    return esop_cost(cubes, gates)


def exorlink(a, b, reverse=False):
    """Telescoping XOR identity for two arbitrary ternary cubes.

    This produces valid alternatives (including outside-onset cancellation),
    NOT an objective value. Every proposed rewrite is scored by the chosen cost.
    """
    am, av = a
    bm, bv = b
    diff = (am ^ bm) | ((av ^ bv) & am & bm)
    bits = [1 << i for i in range(diff.bit_length()) if diff >> i & 1]
    if reverse:
        bits.reverse()
    result = []
    for bit in bits:
        mask, value = am & ~bit, av & ~bit
        if not (am & bm & bit):
            # 1 XOR q = !q; 1 XOR !q = q.
            mask |= bit
            value |= bit ^ ((av | bv) & bit)
        result.append((mask, value))
        # Previous coordinates use b, subsequent coordinates still use a.
        am = (am & ~bit) | (bm & bit)
        av = (av & ~bit) | (bv & bit)
    return tuple(result)


def rewrite_candidates(covers, n, budget):
    emitted = 0
    for cover in covers:
        for i, j in itertools.combinations(range(len(cover)), 2):
            for reverse in (False, True):
                if emitted >= budget:
                    return
                replacement = exorlink(cover[i], cover[j], reverse)
                candidate = normalize(tuple(c for k, c in enumerate(cover) if k not in (i, j))
                                      + replacement, n)
                if candidate != cover:
                    emitted += 1
                    yield candidate


def compile_phase(n, cubes, gates=(), theta=.1, all_parity=True):
    """Exact D_A(theta), including global phase, with a clean ancilla if needed."""
    from qiskit import QuantumCircuit
    raw = tuple(cubes)
    remaining = set(normalize(raw, n))
    cubes = tuple(c for c in dict.fromkeys(raw) if c in remaining)
    isolated, joint = [], list(cubes)
    qc = QuantumCircuit(n + 1)

    def controlled_x(mask, value, target):
        controls = [i for i in range(n) if mask >> i & 1]
        if target >= qc.num_qubits or target < 0 or mask & (1 << target) or mask.bit_length() > n:
            raise ValueError('invalid gate target/controls')
        negative = [i for i in controls if not value >> i & 1]
        for i in negative:
            qc.x(i)
        if controls:
            qc.mcx(controls, target)
        else:
            qc.x(target)
        for i in reversed(negative):
            qc.x(i)

    for gate in gates:
        controlled_x(*gate)
    for mask, value in joint:
        controlled_x(mask, value, n)
    if joint:
        qc.p(theta, n)
    for mask, value in isolated:
        bits = [i for i in range(n) if mask >> i & 1]
        if not bits:
            qc.global_phase += theta
            continue
        negative = [i for i in bits if not value >> i & 1]
        for i in negative:
            qc.x(i)
        if len(bits) == 1:
            qc.p(theta, bits[0])
        else:
            qc.mcp(theta, bits[:-1], bits[-1])
        for i in reversed(negative):
            qc.x(i)
    for mask, value in reversed(joint):
        controlled_x(mask, value, n)
    for gate in reversed(gates):
        controlled_x(*gate)
    return qc


def native_cost(qc):
    """Example hardware proxy AFTER compilation: 1 per CX, .01 per 1q gate."""
    return sum(1.0 if len(item.qubits) > 1 else .01 for item in qc.data)


def compile_and_score(qc, objective=None, transpile_options=None):
    from qiskit import transpile
    options = dict(basis_gates=['u', 'cx'], optimization_level=1, seed_transpiler=0)
    options.update(transpile_options or {})
    if 'target' in options or 'backend' in options:
        options.pop('basis_gates', None)
    compiled = transpile(qc, **options)
    score = float((objective or native_cost)(compiled))
    if not math.isfinite(score) or score < 0:
        raise ValueError('circuit objective must be finite and nonnegative')
    return compiled, score
