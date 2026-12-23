"""SYN-012: make everything, check it, and only then save it."""

import hashlib
import os
import shutil
from collections.abc import Callable, Iterable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from multiprocessing import get_context
from pathlib import Path

from synthetic.bank_checks import bank_problems
from synthetic.bank_settings import Settings
from synthetic.bulletins import Bulletin, make_bulletins
from synthetic.checks import market_problems
from synthetic.demo_reports import Case, facts, make_cases, report_problems
from synthetic.files import json_bytes, to_csv, to_json
from synthetic.market import Sale, make_sales
from synthetic.peers import Market
from synthetic.portfolio import assign_firms, make_groups, make_properties
from synthetic.records import BankData, make_records
from synthetic.valuations import make_valuations

Render = Callable[[list[Bulletin]], Iterable[bytes]]


class RulesBroken(Exception):
    """The finished data breaks a rule; nothing is saved."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Dataset:
    sales: list[Sale]
    bulletins: list[Bulletin]
    bank: BankData
    cases: list[Case]
    market: Market


def make_dataset(settings: Settings) -> Dataset:
    sales = make_sales(settings.market)
    market = Market(sales, settings.market)
    properties = make_properties(settings)
    firms = assign_firms(properties, settings)
    groups = make_groups(properties, firms, settings)
    valuations = make_valuations(properties, firms, market, settings)
    bank = make_records(properties, groups, valuations, settings)
    return Dataset(
        sales=sales,
        bulletins=make_bulletins(sales, settings.market),
        bank=bank,
        cases=make_cases(properties, bank, market, settings),
        market=market,
    )


def problems(data: Dataset, settings: Settings) -> list[str]:
    return [
        *market_problems(data.sales, settings.market),
        *bank_problems(data.bank, data.market, settings),
        *report_problems(data.cases, data.market, settings),
    ]


def render_pdfs(bulletins: list[Bulletin]) -> Iterable[bytes]:
    from synthetic.pdf import to_pdf  # needs Pango, so only when PDFs are made

    # Two workers fewer than the machine has, so it stays usable.
    workers = max(1, (os.cpu_count() or 1) - 2)
    # "spawn": a forked copy of a process with threads can hang.
    with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
        yield from pool.map(to_pdf, bulletins, chunksize=5)


def save(
    data: Dataset, settings: Settings, config: Path, out: Path, render: Render
) -> None:
    """Check, write to a temporary folder, then replace the old output."""
    if broken := problems(data, settings):
        raise RulesBroken(broken)
    new, old = out.with_name(out.name + ".new"), out.with_name(out.name + ".old")
    for left_over in (new, old):
        shutil.rmtree(left_over, ignore_errors=True)
    try:
        _write(data, settings, config, new, render)
    except BaseException:
        shutil.rmtree(new, ignore_errors=True)
        raise
    if out.exists():
        out.rename(old)
    new.rename(out)
    shutil.rmtree(old, ignore_errors=True)


def _write(
    data: Dataset, settings: Settings, config: Path, folder: Path, render: Render
) -> None:
    sums: dict[str, str] = {}

    def put(name: str, content: bytes) -> None:
        file = folder / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)
        sums[name] = hashlib.sha256(content).hexdigest()

    for bulletin, pdf in zip(data.bulletins, render(data.bulletins), strict=True):
        put(f"mx1/{bulletin.name}.json", to_json(bulletin))
        put(f"mx1/{bulletin.name}.csv", to_csv(bulletin))
        put(f"mx1/{bulletin.name}.pdf", pdf)
    bank = data.bank
    put("mx4/properties.json", json_bytes(bank.properties))
    put("mx4/loans.json", json_bytes(bank.loans))
    put("mx4/borrower-groups.json", json_bytes(bank.borrower_groups))
    put("mx4/valuations.json", json_bytes(bank.valuations))
    put("mx5/firms.json", json_bytes(bank.firms))
    put("mx5/valuers.json", json_bytes(bank.valuers))
    manifest = _manifest(data, settings, config, sums)
    (folder / "manifest.json").write_bytes(json_bytes(manifest))


def _manifest(
    data: Dataset, settings: Settings, config: Path, sums: dict[str, str]
) -> dict[str, object]:
    return {
        "warning": "For tests and G1 only. sim-external and CVA must never use it.",
        "seed": settings.market.seed,
        "config_sha256": config_checksum(config),
        "rows": {
            "bulletins": len(data.bulletins),
            "sales": len(data.sales),
            "properties": len(data.bank.properties),
            "loans": len(data.bank.loans),
            "borrower_groups": len(data.bank.borrower_groups),
            "valuations": len(data.bank.valuations),
            "firms": len(data.bank.firms),
            "valuers": len(data.bank.valuers),
        },
        "reports": [facts(case) for case in data.cases],
        "planted_errors": [
            {"bulletin": bulletin.name, **planted}
            for bulletin in data.bulletins
            for planted in bulletin.planted
        ],
        "files": dict(sorted(sums.items())),
    }


def config_checksum(folder: Path) -> str:
    """The same on Windows and Linux, whatever the line endings."""
    digest = hashlib.sha256()
    for file in sorted(folder.glob("*.yaml")):
        digest.update(file.name.encode() + b"\n")
        digest.update(file.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()
