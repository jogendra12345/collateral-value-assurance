import copy
from pathlib import Path

import pytest

from synthetic.bank_settings import Settings, load_settings
from synthetic.bulletins import Bulletin, make_bulletins
from synthetic.generate import Dataset, make_dataset
from synthetic.market import Sale, make_sales
from synthetic.records import BankData
from synthetic.settings import MarketSettings, load_market

CONFIG = Path(__file__).resolve().parents[2] / "config" / "defaults" / "synthetic"


@pytest.fixture(scope="session")
def market() -> MarketSettings:
    return load_market(CONFIG)


@pytest.fixture(scope="session")
def sales(market: MarketSettings) -> list[Sale]:
    return make_sales(market)


@pytest.fixture(scope="session")
def bulletins(sales: list[Sale], market: MarketSettings) -> list[Bulletin]:
    return make_bulletins(sales, market)


@pytest.fixture(scope="session")
def settings() -> Settings:
    return load_settings(CONFIG)


@pytest.fixture(scope="session")
def data(settings: Settings) -> Dataset:
    return make_dataset(settings)


@pytest.fixture
def bank(data: Dataset) -> BankData:
    """A copy that a test may change."""
    return copy.deepcopy(data.bank)
