"""Paired full-game scores for a predeclared, balanced five-arm V12 run.

One independent opening seed contributes a single row, including games where
the policy made no changes. The uncertainty calculation treats the four
seat/first cells as fixed strata and the opening seed as the sampling unit.
"""

import math
from collections.abc import Mapping
from statistics import variance


_ARMS = ("B", "E", "L", "J", "C")
_CELLS = tuple((seat, first) for seat in (0, 1) for first in (0, 1))
_REQUIRED = frozenset(("seed", "seat", "first", *_ARMS))
_CONTRASTS = {
    "J-B": {"J": 1, "B": -1},
    "J-L": {"J": 1, "L": -1},
    "J-E": {"J": 1, "E": -1},
    "J-C": {"J": 1, "C": -1},
    "E-B": {"E": 1, "B": -1},
    "L-B": {"L": 1, "B": -1},
    "J-L-E+B": {"J": 1, "L": -1, "E": -1, "B": 1},
}
_Z95 = 1.959963984540054


def _stats(groups, weights, total):
    cells = {}
    net = 0.0
    var_mean = 0.0
    for (seat, first), group in groups.items():
        diff = [
            sum(row[arm] * k for arm, k in weights.items()) for row in group
        ]
        n = len(diff)
        gain = math.fsum(diff)
        net += gain
        cells[f"{seat},{first}"] = {"n": n, "net": gain, "mean": gain / n}
        if n > 1:
            var_mean += (n / total) ** 2 * variance(diff) / n

    mean = net / total
    if total == len(_CELLS):
        # One observation in each cell cannot estimate within-cell variance.
        se = ci = None
    else:
        se = math.sqrt(var_mean)
        radius = _Z95 * se
        ci = [mean - radius, mean + radius]
    return {
        "net": net,
        "mean": mean,
        "se": se,
        "ci95": ci,
        "degenerate": se == 0.0,
        "by_cell": cells,
    }


def summarize(rows, *, expected=1024):
    """Return JSON-ready gains in win-score units. Invalid runs raise ValueError.

    B is the baseline, E changes T3-4, L changes T5-6, J changes both.
    C trains both stages on the same diagonal full-game difference
    Y[i,j] - Y[1-i,1-j] from four independent policy draws on the same opening.
    The interaction is descriptive.
    """
    if type(expected) is not int or expected < 4 or expected % 4:
        raise ValueError("expected must be a positive multiple of four")
    groups = {cell: [] for cell in _CELLS}
    seeds = set()
    for i, row in enumerate(rows, start=1):
        if not isinstance(row, Mapping) or not _REQUIRED.issubset(row):
            raise ValueError(f"row {i} needs seed, seat, first and all five scores")
        seed = row["seed"]
        if type(seed) is not int or seed in seeds:
            raise ValueError(f"row {i} needs a unique integer seed")
        seeds.add(seed)
        for key in ("seat", "first"):
            if type(row[key]) is not int or row[key] not in (0, 1):
                raise ValueError(f"row {i} needs integer {key} in {{0,1}}")
        scores = {}
        for arm in _ARMS:
            x = row[arm]
            if type(x) not in (float, int) or x not in (0, 0.5, 1):
                raise ValueError(f"row {i} needs {arm} in {{0,0.5,1}}")
            scores[arm] = float(x)
        groups[row["seat"], row["first"]].append(scores)
    if len(seeds) != expected:
        raise ValueError(f"expected {expected} distinct openings, received {len(seeds)}")
    if any(len(group) != expected // 4 for group in groups.values()):
        raise ValueError("seat/first cells must have equal opening counts")
    comparisons = {
        key: _stats(groups, weights, expected)
        for key, weights in _CONTRASTS.items()
    }
    main = comparisons["J-B"]
    passed = (
        main["mean"] >= 0.02
        and main["ci95"] is not None
        and main["ci95"][0] > 0
        and all(comparisons[key]["mean"] > 0 for key in ("J-L", "J-E", "J-C"))
    )
    supported = passed and all(
        not comparisons[key]["degenerate"] and comparisons[key]["ci95"][0] > 0
        for key in ("J-B","J-E","J-L","J-C")
    )
    return {
        "n": expected,
        "totals": {
            arm: math.fsum(row[arm] for group in groups.values() for row in group)
            for arm in _ARMS
        },
        "comparisons": comparisons,
        "pass_gate": passed,
        "positive_lower_bounds": supported,
        "notes": [
            "Cells use seat,first. Net is a score sum. Mean and CI are per opening.",
            "Two-sided approximate 95% normal intervals use stratified paired differences.",
            "A degenerate interval has zero observed within-cell variance. It does not imply certainty.",
            "A null interval means one opening per cell. The gate cannot pass without an interval.",
            "The gate is an engineering decision. Secondary contrasts and interactions are descriptive.",
        ],
    }
