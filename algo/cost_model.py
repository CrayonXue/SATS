"""Uniform clean ancilla, logical controls before elementary decomposition."""
METRIC = 'ancilla_controls_v1'


def mcx_cost(c):
    if not isinstance(c, int) or c < 0:
        raise ValueError('control count must be a nonnegative integer')
    return c


def gate_cost(kind, controls=0):
    if kind == 'MCX':
        return mcx_cost(controls)
    if kind == 'MCP':
        return 2 * (mcx_cost(controls) + 1)
    return 0


def esop_cost(cubes, gates=()):
    """Normalized XOR terms; both forward and inverse circuits are included."""
    return 2 * (sum(mask.bit_count() for mask, _ in cubes)
                + sum(mask.bit_count() for mask, _, _ in gates))


def direct_cost(n, point_count):
    return 2 * n * point_count
