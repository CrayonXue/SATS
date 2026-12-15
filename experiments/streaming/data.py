"""Lazy Boolean input generation and circuit gate statistics.

The source's remembered labels use O(min(length, 2**n)) entries. This is data
emulator storage, separate from any grouping or optimizer memory budget.
"""

from collections import Counter
import hashlib
import random


class BooleanStream:
    """One-pass iterator of uniform, with-replacement ``(address, label)`` pairs.

    Each unseen address is assigned one of the remaining labels of an exactly
    balanced truth table: draw ``randint(1, remaining_domain)`` and assign one
    iff the ticket is at most ``remaining_ones``. Remembering that label gives
    the exact uniform balanced-function law without allocating the full domain.

    Two independent ``random.Random`` instances are seeded with the big-endian
    integer value of SHA-256 over UTF-8 ``f"{seed}:{function_id}:{domain}"``,
    where domain is ``address`` or ``labels``. Addresses use ``getrandbits(n)``.
    Reconstruct this object with the same arguments to replay the same stream.

    """

    def __init__(self, n, length, seed, function_id):
        if not isinstance(n, int) or n < 1:
            raise ValueError("n must be a positive integer")
        if not isinstance(length, int) or length < 0:
            raise ValueError("length must be a nonnegative integer")
        self.n = n
        self.length = length
        self._address_rng = random.Random(int.from_bytes(hashlib.sha256(
            f"{seed}:{function_id}:address".encode("utf-8")
        ).digest(), "big"))
        self._label_rng = random.Random(int.from_bytes(hashlib.sha256(
            f"{seed}:{function_id}:labels".encode("utf-8")
        ).digest(), "big"))
        self._remaining_domain = 1 << n
        self._remaining_ones = 1 << (n - 1)
        self._labels = {}
        self._samples = 0

    def __iter__(self):
        return self

    def __next__(self):
        if self._samples >= self.length:
            raise StopIteration
        x = self._address_rng.getrandbits(self.n)
        if x not in self._labels:
            y = int(self._label_rng.randint(1, self._remaining_domain)
                    <= self._remaining_ones)
            self._labels[x] = y
            self._remaining_domain -= 1
            self._remaining_ones -= y
        y = self._labels[x]
        self._samples += 1
        return x, y



def gate_statistics(solution, n):
    """Count transformation and cover gates and their total control cost.

    ``solution['gates']`` contains ``(mask, value, target)`` transforms and
    ``solution['cover']`` contains ``(mask, value)`` ancilla-control cubes.
    Both MCX histograms count forward AND inverse gates; keys are decimal
    control counts, including ``'0'`` for an unconditional X.

    ``total_controls`` is twice the sum of transform and cover mask popcounts;
    the phase contributes no controls. Widths, cube predicates, and exclusion
    of every transform target from its controls are validated here. Semantic
    equivalence of the certificate to a Boolean function is the caller's job.
    """
    if not isinstance(n, int) or n < 1:
        raise ValueError("n must be a positive integer")
    limit = 1 << n

    def validate_cube(mask, value):
        if (not isinstance(mask, int) or not isinstance(value, int)
                or not 0 <= mask < limit or value < 0 or value & ~mask):
            raise ValueError("invalid cube mask or value for address width")

    transform = Counter()
    cover = Counter()
    for mask, value, target in solution["gates"]:
        validate_cube(mask, value)
        if (not isinstance(target, int) or not 0 <= target < n
                or mask & (1 << target)):
            raise ValueError("invalid gate target or target included in mask")
        transform[mask.bit_count()] += 2
    for mask, value in solution["cover"]:
        validate_cube(mask, value)
        cover[mask.bit_count()] += 2
    total = transform + cover
    return {
        "transform_mcx": {str(k): transform[k] for k in sorted(transform)},
        "cover_mcx": {str(k): cover[k] for k in sorted(cover)},
        "total_controls": sum(k * count for k, count in total.items()),
    }
