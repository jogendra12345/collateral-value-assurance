from decimal import Decimal

from synthetic.calendar import Quarter
from synthetic.checks import quarter_medians
from synthetic.market import Sale
from synthetic.settings import MarketSettings

START, END = Quarter(2025, 3), Quarter(2026, 3)
FALLING = {("The Pearl", "residential_unit"), ("Lusail", "residential_unit")}


def test_syn_004_pearl_and_lusail_units_fall_10_to_15_percent(
    sales: list[Sale],
) -> None:
    medians = quarter_medians(sales)
    for cell in FALLING:
        change = medians[*cell, END] / medians[*cell, START] - 1
        assert Decimal("-0.15") <= change <= Decimal("-0.10"), cell


def test_syn_004_every_other_cell_stays_within_3_percent_in_total(
    sales: list[Sale], market: MarketSettings
) -> None:
    medians = quarter_medians(sales)
    for cell in set(market.benchmark_cells()) - FALLING:
        assert abs(medians[*cell, END] / medians[*cell, START] - 1) <= Decimal(
            "0.03"
        ), cell


def test_syn_004_earlier_four_quarters_are_stable_for_every_cell(
    sales: list[Sale], market: MarketSettings
) -> None:
    medians = quarter_medians(sales)
    for cell in market.benchmark_cells():
        quarter = Quarter(2023, 1)
        while quarter <= START:
            change = medians[*cell, quarter] / medians[*cell, quarter.plus(-4)] - 1
            assert abs(change) <= Decimal("0.03"), (cell, quarter)
            quarter = quarter.plus(1)
