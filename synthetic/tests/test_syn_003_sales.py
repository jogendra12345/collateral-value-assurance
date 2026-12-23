from collections import Counter
from dataclasses import replace
from datetime import date

import pytest

from synthetic.calendar import Quarter, full_quarters, whole_weeks
from synthetic.checks import market_problems
from synthetic.market import Sale, make_sales
from synthetic.settings import MarketSettings


def test_syn_003_the_19_full_quarters() -> None:
    quarters = full_quarters(date(2021, 12, 1), date(2026, 11, 30))
    assert (len(quarters), str(quarters[0]), str(quarters[-1])) == (
        19,
        "2022Q1",
        "2026Q3",
    )


def test_syn_005_the_260_whole_weeks() -> None:
    weeks = whole_weeks(date(2021, 12, 1), date(2026, 11, 30))
    assert len(weeks) == 260
    assert (weeks[0].start, weeks[0].end) == (date(2021, 12, 5), date(2021, 12, 9))
    assert (weeks[-1].start, weeks[-1].end) == (date(2026, 11, 22), date(2026, 11, 26))


def test_syn_003_number_of_rows(sales: list[Sale], market: MarketSettings) -> None:
    assert len(sales) == market.rows


def test_syn_003_every_cell_has_30_clean_rows_by_both_dates(
    sales: list[Sale], market: MarketSettings
) -> None:
    clean = [sale for sale in sales if sale.clean]
    by_day = Counter(
        (s.district, s.property_type, Quarter.of(s.registered)) for s in clean
    )
    by_week = Counter((s.district, s.property_type, s.week.quarter) for s in clean)
    for district, kind in market.benchmark_cells():
        for quarter in full_quarters(market.period_start, market.period_end):
            assert by_day[district, kind, quarter] >= 30
            assert by_week[district, kind, quarter] >= 30


def test_syn_003_finished_sales_break_no_rule(
    sales: list[Sale], market: MarketSettings
) -> None:
    assert market_problems(sales, market) == []


def thin(sales: list[Sale], quarter: Quarter, keep: int) -> list[Sale]:
    cell = [
        s for s in sales
        if s.clean and (s.district, s.property_type) == ("Al Waab", "residence")
        and Quarter.of(s.registered) == quarter
    ]  # fmt: skip
    dropped = {id(sale) for sale in cell[keep:]}
    return [sale for sale in sales if id(sale) not in dropped]


def test_syn_003_thin_cell_is_named(sales: list[Sale], market: MarketSettings) -> None:
    problems = market_problems(thin(sales, Quarter(2024, 2), 29), market)
    assert any(
        "Al Waab residence 2024Q2" in problem and "29" in problem
        for problem in problems
    )


@pytest.mark.parametrize("quarter", [Quarter(2021, 4), Quarter(2026, 4)])
def test_syn_003_incomplete_quarter_is_not_checked(
    sales: list[Sale], market: MarketSettings, quarter: Quarter
) -> None:
    assert not any(
        str(quarter) in problem
        for problem in market_problems(thin(sales, quarter, 3), market)
    )


def test_syn_003_only_types_with_a_real_label(sales: list[Sale]) -> None:
    assert not {"commercial_shop", "service_building"} & {
        sale.property_type for sale in sales
    }


def test_syn_001_another_seed_changes_sales_and_keeps_the_rules(
    sales: list[Sale], market: MarketSettings
) -> None:
    for seed in (1, 2, 3):
        other = market.model_copy(update={"seed": seed})
        made = make_sales(other)
        assert made != sales
        assert market_problems(made, other) == []


def test_syn_001_same_seed_gives_the_same_sales(
    sales: list[Sale], market: MarketSettings
) -> None:
    assert make_sales(market) == sales


def test_syn_004_trend_outside_its_limit_is_named(
    sales: list[Sale], market: MarketSettings
) -> None:
    raised = [
        replace(sale, value=sale.value * 105 / 100)
        if (sale.district, sale.property_type) == ("Al Waab", "residence")
        and Quarter.of(sale.registered) == Quarter(2026, 3)
        else sale
        for sale in sales
    ]
    assert any(
        "Al Waab residence" in problem for problem in market_problems(raised, market)
    )
