"""SYN-001: separate, repeatable random streams."""

import hashlib
import random
from collections.abc import Sequence
from decimal import Decimal
from statistics import NormalDist

_PLACES = 6  # draws are rounded, so tiny platform differences never reach a price
_NORMAL = NormalDist()


def stream(seed: int, part: str) -> random.Random:
    """The random stream of one part of the data."""
    digest = hashlib.sha256(f"{seed}/{part}".encode()).digest()
    return random.Random(int.from_bytes(digest, "big"))


def even_normals(rng: random.Random, count: int) -> list[Decimal]:
    """Normal draws spread evenly over the distribution, in random order (SYN-003)."""
    draws = [
        Decimal(
            str(
                round(
                    _NORMAL.inv_cdf((slot + 0.001 + 0.998 * rng.random()) / count),
                    _PLACES,
                )
            )
        )
        for slot in range(count)
    ]
    rng.shuffle(draws)
    return draws


def between(
    rng: random.Random, low: Decimal, high: Decimal, places: int = 4
) -> Decimal:
    """A uniform exact draw between two values."""
    scale = Decimal(10) ** places
    return Decimal(rng.randint(int(low * scale), int(high * scale))) / scale


def share_out(total: int, weights: Sequence[Decimal]) -> list[int]:
    """Split a whole number by weight; the largest remainders get what is left over."""
    whole = sum(weights, Decimal(0))
    exact = [total * weight / whole for weight in weights]
    counts = [int(value) for value in exact]
    order = sorted(range(len(exact)), key=lambda i: (counts[i] - exact[i], i))
    for index in order[: total - sum(counts)]:
        counts[index] += 1
    return counts
