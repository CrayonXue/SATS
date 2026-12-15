"""EPOEM-2 (Tran et al., ISMVL 2016, section III), with a phase-cost adapter.

A term is (support, rhs): support is an ordered tuple of GF(2) row masks,
and bit j of rhs specifies row j's required parity. Synthesis preserves
support families; RREF is used only for the output mapping and evaluation.
"""
from collections import defaultdict
from functools import lru_cache
import itertools
import random


def _validate_n(n):
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        raise ValueError('input width n must be an integer >= 1')


def _validated_points(n, points):
    _validate_n(n)
    try:
        points = tuple(points)
    except TypeError as exc:
        raise ValueError('points must be an iterable of addresses') from exc
    if any(not isinstance(x, int) or isinstance(x, bool) or x < 0
           or x.bit_length() > n for x in points):
        raise ValueError('address outside input domain')
    unique = frozenset(points)
    if len(unique) != len(points):
        raise ValueError('duplicate input addresses')
    return unique


def _validated_terms(n, terms):
    """Check every raw row before RREF can discard or cancel an invalid term."""
    _validate_n(n)
    try:
        terms = tuple((tuple(rows), rhs) for rows, rhs in terms)
    except (TypeError, ValueError) as exc:
        raise ValueError('invalid POE term') from exc
    for rows, rhs in terms:
        if (not isinstance(rhs, int) or isinstance(rhs, bool) or rhs < 0
                or rhs.bit_length() > len(rows)
                or any(not isinstance(r, int) or isinstance(r, bool) or r < 0
                       for r in rows)):
            raise ValueError('invalid POE term')
        if any(r.bit_length() > n for r in rows):
            raise ValueError('term uses out-of-range input')
    return terms


def fact2(a, b, pivot=None):
    """Proposition 1: XOR two different polarities of one support family."""
    rows, av = a
    other, bv = b
    if rows != other or av == bv:
        raise ValueError('fact2 requires distinct polarities in the same support family')
    diff = av ^ bv
    if pivot is None:
        pivot = (diff & -diff).bit_length() - 1
    if not diff >> pivot & 1:
        raise ValueError('pivot must have different polarity')
    out, rhs = [], 0
    for i, row in enumerate(rows):
        if i == pivot:
            continue
        val = (av >> i) & 1
        if diff >> i & 1:
            row ^= rows[pivot]
            val ^= (av >> pivot) & 1
        rhs |= val << len(out)
        out.append(row)
    return tuple(out), rhs


def fact3(terms, rng):
    """Proposition 2: closest matching pair, completing term, three fact2s."""
    if len(terms) != 3 or len({t[0] for t in terms}) != 1:
        raise ValueError('fact3 requires three terms in one support family')
    if len({t[1] for t in terms}) != 3:
        raise ValueError('fact3 requires distinct terms')
    pairs = list(itertools.combinations(range(3), 2))
    distance = min((terms[i][1] ^ terms[j][1]).bit_count() for i, j in pairs)
    i, j = rng.choice([(i, j) for i, j in pairs
                       if (terms[i][1] ^ terms[j][1]).bit_count() == distance])
    a, b, c = terms[i], terms[j], terms[3-i-j]
    d = (a[0], a[1] ^ b[1] ^ c[1])
    diff = a[1] ^ b[1]
    pivot = rng.choice([i for i in range(len(a[0])) if diff >> i & 1])
    p, q = fact2(a, b, pivot), fact2(c, d, pivot)
    diff2 = p[1] ^ q[1]
    pivot2 = rng.choice([i for i in range(len(p[0])) if diff2 >> i & 1])
    return fact2(p, q, pivot2), d


def synthesize(n, points, seed=0):
    """Sections III.C a-d, starting from the minterm ON-set (not ABC)."""
    points = _validated_points(n, points)
    rng = random.Random(seed)
    pending = [(tuple(1 << i for i in range(n)), set(points))]
    final = []
    while pending:
        rows, values = pending.pop()
        # Find_Common_list: largest disjoint pairing with one polarity XOR.
        while len(values) >= 4:
            groups = defaultdict(list)
            for a, b in itertools.combinations(sorted(values), 2):
                groups[a ^ b].append((a, b))
            size = max(map(len, groups.values()), default=0)
            if size < 2:
                break
            diff = rng.choice(sorted(d for d, pairs in groups.items() if len(pairs) == size))
            pairs = groups[diff]
            pivot = rng.choice([i for i in range(len(rows)) if diff >> i & 1])
            merged = [fact2((rows, a), (rows, b), pivot) for a, b in pairs]
            pending.append((merged[0][0], {v for _, v in merged}))
            values.difference_update(x for pair in pairs for x in pair)
        # Preserve this remainder even when common groups were found.
        # Find_Result: replace three polarities by P3 XOR completing D.
        while len(values) > 2:
            selected = rng.sample(sorted(values), 3)
            large, remainder = fact3([(rows, v) for v in selected], rng)
            final.append(large)
            values.difference_update(selected)
            if remainder[1] in values:
                values.remove(remainder[1])
            else:
                values.add(remainder[1])
        if len(values) == 2:
            a, b = sorted(values)
            diff = a ^ b
            pivot = rng.choice([i for i in range(len(rows)) if diff >> i & 1])
            final.append(fact2((rows, a), (rows, b), pivot))
        elif values:
            final.append((rows, next(iter(values))))
    return normalize_terms(final)


@lru_cache(maxsize=16384)
def canonical(term):
    rows, rhs = term
    if rhs < 0 or rhs.bit_length() > len(rows) or any(r < 0 for r in rows):
        raise ValueError('invalid POE term')
    basis = {}
    for i, row in enumerate(rows):
        val = rhs >> i & 1
        for pivot in sorted(basis):
            if row >> pivot & 1:
                r, v = basis[pivot]
                row ^= r
                val ^= v
        if not row:
            if val:
                return None
            continue
        pivot = (row & -row).bit_length()-1
        for old, (r, v) in list(basis.items()):
            if r >> pivot & 1:
                basis[old] = r ^ row, v ^ val
        basis[pivot] = row, val
    ordered = [basis[p] for p in sorted(basis)]
    return tuple(r for r, _ in ordered), sum(v << i for i, (_, v) in enumerate(ordered))


def normalize_terms(terms):
    parity = set()
    for rows, rhs in terms:
        term = canonical((tuple(rows), rhs))
        if term is not None:
            if term in parity:
                parity.remove(term)
            else:
                parity.add(term)
    return tuple(sorted(parity))


def cover_terms(cover):
    return tuple((tuple(1 << i for i in range(mask.bit_length()) if mask >> i & 1),
                  sum(((value >> i) & 1) << j for j, i in
                      enumerate(i for i in range(mask.bit_length()) if mask >> i & 1)))
                 for mask, value in cover)


@lru_cache(maxsize=32768)
def term_truth(n, term):
    rows, rhs = term
    if any(r.bit_length() > n for r in rows):
        raise ValueError('term uses out-of-range input')
    return sum(1 << x for x in range(1 << n)
               if all(((x & r).bit_count() & 1) == (rhs >> j & 1)
                      for j, r in enumerate(rows)))


def truth(n, terms):
    _validate_n(n)
    if not 1 <= n <= 8:
        raise ValueError('exhaustive verifier supports 1<=n<=8')
    result = 0
    for term in _validated_terms(n, terms):
        result ^= term_truth(n, term)
    return result


def partition(n, terms):
    terms = normalize_terms(terms)
    masks = [term_truth(n, t) for t in terms]
    return terms, [any(i != j and mask & other for j, other in enumerate(masks))
                   for i, mask in enumerate(masks)]


def score(n, terms):
    terms = normalize_terms(_validated_terms(n, terms))
    basis = sum(4 * sum(r.bit_count()-1 for r in rows) for rows, _ in terms)
    parity = sum(2 * len(rows) for rows, _ in terms)
    return dict(total_cost=basis+parity, factor_cost=basis, phase_cost=parity,
                ancillas=1, terms=terms)


def phase_program(n, terms):
    """Executable certificate: reversible gates and integer phase indicator.

    X encodes (mask,value,target), P encodes (mask,value); arbitrary theta
    multiplies every P indicator. Polarity uses open controls, as in ESOP.
    """
    terms = normalize_terms(_validated_terms(n, terms))
    def block(term, parity):
        rows, rhs = term
        gates, control, value = [], 0, 0
        for j, row in enumerate(rows):
            pivot = (row & -row).bit_length()-1
            control |= 1 << pivot
            value |= (rhs >> j & 1) << pivot
            for i in range(n):
                if i != pivot and row >> i & 1:
                    gates.append(('X', 1 << i, 1 << i, pivot))
        middle = ('X', control, value, n) if parity else ('P', control, value)
        return gates + [middle] + gates[::-1]
    compute = []
    for term in terms:
        compute.extend(block(term, True))
    return compute + ([('P', 1 << n, 1 << n)] if compute else []) + compute[::-1]



def simulate(n, program, address):
    state, phase = address, 0
    for op in program:
        if state & op[1] == op[2]:
            if op[0] == 'X':
                state ^= 1 << op[3]
            else:
                phase += 1
    return state & ((1 << n)-1), state >> n, phase


def verify(n, points, terms):
    points = _validated_points(n, points)
    terms = normalize_terms(_validated_terms(n, terms))
    if truth(n, terms) != sum(1 << x for x in points):
        raise ValueError('EPOE does not equal the complete target truth table')
    program = phase_program(n, terms)
    for x in range(1 << n):
        if simulate(n, program, x) != (x, 0, int(x in points)):
            raise ValueError('phase/input/ancilla restoration failed')
    return score(n, terms)


def verify_sparse(n, points, terms, expansion_budget=1000000):
    """Verify exact parity support and return the existing control-count score.

    Expand each distinct, consistent canonical term at cost 2**(n-rank).
    The budget caps the *sum* of those sizes, including overlaps, and is
    checked before any expansion. Exceeding it raises ValueError; no partial
    verification or ON-set-only check is accepted. Duplicate terms cancel
    before expansion, but all raw rows are validated before normalization.

    RREF has one pivot per row and no pivot in any other row. Thus the basis
    CNOTs in phase_program use only free bits as controls and put each row's
    parity on its pivot. Each block toggles the ancilla on precisely its
    affine support and reverses its basis CNOTs to restore the address.
    The outer compute/phase/reverse-compute restores the ancilla for every
    address. This structural argument needs no dense circuit simulation.
    """
    points = _validated_points(n, points)
    if (not isinstance(expansion_budget, int) or isinstance(expansion_budget, bool)
            or expansion_budget < 0):
        raise ValueError('expansion_budget must be a nonnegative integer')
    result = score(n, terms)
    terms = result['terms']
    expansion = 0
    for rows, _ in terms:
        expansion += 1 << (n - len(rows))
        if expansion > expansion_budget:
            raise ValueError('EPOE support expansion exceeds expansion_budget')

    support = set()
    for rows, rhs in terms:
        pivots = tuple(row & -row for row in rows)
        # A particular solution sets free bits to zero and pivots to rhs.
        address = sum(pivot for j, pivot in enumerate(pivots) if rhs >> j & 1)
        free = ((1 << n) - 1) ^ sum(pivots)
        directions = []
        while free:
            bit = free & -free
            free ^= bit
            # Changing one free bit changes exactly the pivots containing it.
            directions.append(bit | sum(pivot for row, pivot in zip(rows, pivots)
                                        if row & bit))
        # Gray-code assignments enumerate each affine solution once, using
        # one XOR per transition and no materialized per-term support list.
        for assignment in range(1 << len(directions)):
            if assignment:
                address ^= directions[(assignment & -assignment).bit_length() - 1]
            if address in support:
                support.remove(address)
            else:
                support.add(address)
    if support != points:
        raise ValueError('EPOE parity support does not equal the complete target ON-set')

    program = phase_program(n, terms)
    controls = sum(op[1].bit_count() for op in program if op[0] == 'X')
    if controls != result['total_cost']:
        raise ValueError('EPOE phase program control cost does not match score')
    return result
