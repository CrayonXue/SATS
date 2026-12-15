"""Online grouping of labeled addresses."""
from collections import Counter


def grouped_positives(stream, group_size, stats: dict | None = None):
    """Yield sorted tuples of distinct positives, preserving every occurrence.

    At ``group_size`` pending distinct addresses, emit one copy of each and
    subtract those copies from the counter. At end of input, repeatedly emit
    all remaining keys until empty, including singleton tails of repeated keys.
    No input lookahead occurs beyond the sample making a full group available.

    At most ``group_size`` counter keys and one output tuple are stored. Each
    multiplicity needs O(log(length + 1)) bits. A long run of one address may
    require consuming the entire input before the first output, but uses one
    counter entry. Neither source samples nor output groups are accumulated.

    The four stats fields are reset when iteration starts; unrelated caller
    fields are preserved. Peaks include newly arrived samples before emission.
    ``pending_multiplicity_peak`` counts all pending occurrences, not just the
    largest single-address count. Emission stats are updated before each yield.
    """
    if not isinstance(group_size, int) or group_size < 1:
        raise ValueError("group_size must be a positive integer")
    if stats is None:
        stats = {}
    stats.update(groups=0, emitted_positives=0,
                 pending_distinct_peak=0, pending_multiplicity_peak=0)
    pending = Counter()
    multiplicity = 0

    def emit():
        nonlocal multiplicity
        group = tuple(sorted(pending))
        for x in group:
            pending[x] -= 1
            if pending[x] == 0:
                del pending[x]
        multiplicity -= len(group)
        stats["groups"] += 1
        stats["emitted_positives"] += len(group)
        return group

    for x, y in stream:
        if not y:
            continue
        pending[x] += 1
        multiplicity += 1
        stats["pending_distinct_peak"] = max(
            stats["pending_distinct_peak"], len(pending)
        )
        stats["pending_multiplicity_peak"] = max(
            stats["pending_multiplicity_peak"], multiplicity
        )
        if len(pending) == group_size:
            yield emit()
    while pending:
        yield emit()
