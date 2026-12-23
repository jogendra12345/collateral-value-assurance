from decimal import Decimal
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

from synthetic.seed import even_normals, stream

SOURCE = Path(__file__).resolve().parents[1] / "src" / "synthetic"


def test_syn_001_same_seed_and_part_give_the_same_draws() -> None:
    assert [stream(7319, "sales").random() for _ in range(3)] == [
        stream(7319, "sales").random() for _ in range(3)
    ]


def test_syn_001_known_first_draw_is_the_same_on_every_platform() -> None:
    assert stream(7319, "sales").getrandbits(32) == 1517742360
    assert stream(7319, "sales").random() != stream(7320, "sales").random()


def test_syn_001_parts_have_separate_streams() -> None:
    assert stream(7319, "sales").random() != stream(7319, "valuers").random()


@given(
    st.integers(min_value=30, max_value=400), st.integers(min_value=0, max_value=2**32)
)
def test_syn_001_even_normals_are_decimal_and_centred(count: int, seed: int) -> None:
    draws = even_normals(stream(seed, "x"), count)
    assert len(draws) == count
    assert all(isinstance(draw, Decimal) and draw == round(draw, 6) for draw in draws)
    assert abs(sorted(draws)[count // 2]) < Decimal("0.15")


def test_syn_001_generator_imports_nothing_from_cva_or_sim_external() -> None:
    for file in SOURCE.rglob("*.py"):
        text = file.read_text(encoding="utf-8")
        for package in ("cva", "sim_external"):
            assert f"import {package}" not in text and f"from {package}" not in text, (
                file
            )
