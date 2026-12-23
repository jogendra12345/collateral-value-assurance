import csv
import io
import json
import re
import sys

import pypdfium2
import pytest

from synthetic.bulletins import Bulletin
from synthetic.files import NOTICE, to_csv, to_json


@pytest.fixture(scope="module")
def with_errors(bulletins: list[Bulletin]) -> Bulletin:
    """The bulletin with the most kinds of error."""
    return max(bulletins, key=lambda b: len({p["kind"] for p in b.planted}))


def test_syn_007_json_and_csv_hold_the_same_rows(bulletins: list[Bulletin]) -> None:
    for bulletin in bulletins:
        data = json.loads(to_json(bulletin))
        tables = [data["real_estate_sales"], data["residential_units_sales"]]
        lines = list(csv.reader(io.StringIO(to_csv(bulletin).decode("utf-8"))))
        expected = []
        for table in tables:
            expected += [table["columns"]]
            expected += [
                [row[name] for name in table["columns"]] for row in table["rows"]
            ]
            expected += [[table["total"].get(name, "") for name in table["columns"]]]
        assert lines == expected


def test_syn_007_json_does_not_tell_which_rows_are_errors(
    with_errors: Bulletin,
) -> None:
    assert with_errors.planted
    for kind in ("planted", "duplicate", "missing_area", "misspelled"):
        assert kind.encode() not in to_json(with_errors)


@pytest.mark.pdf
def test_syn_007_pdf_holds_the_same_rows(with_errors: Bulletin) -> None:
    from synthetic.pdf import to_pdf

    document = pypdfium2.PdfDocument(to_pdf(with_errors))
    text = "".join(page.get_textpage().get_text_range() for page in document)
    packed = re.sub(r"\s|\ufffe|\u0002", "", text)
    position = 0
    for table in (with_errors.table_1, with_errors.table_2):
        for row in table:
            wanted = "".join(row).replace(" ", "")
            position = packed.find(wanted, position)
            assert position >= 0, row
    assert NOTICE.replace(" ", "") in packed


@pytest.mark.pdf
def test_syn_001_pdf_is_the_same_twice(with_errors: Bulletin) -> None:
    from synthetic.pdf import to_pdf

    assert to_pdf(with_errors) == to_pdf(with_errors)


@pytest.mark.pdf
@pytest.mark.parametrize(
    "url", ["https://example.com/a.png", "file:///etc/passwd", "data:,x"]
)
def test_syn_007_external_url_fails(url: str) -> None:
    from synthetic.pdf import UrlRefused, render

    with pytest.raises(UrlRefused):
        render(f'<img src="{url}">')


@pytest.mark.pdf
def test_syn_007_pdfs_never_load_the_vulnerable_pillow_module(
    with_errors: Bulletin,
) -> None:
    """Guards the pillow entries in config/security-exceptions.yaml (PLT-013)."""
    from synthetic.pdf import to_pdf

    assert to_pdf(with_errors)
    assert "PIL.Image" in sys.modules
    assert "PIL.ImageMath" not in sys.modules


@pytest.mark.pdf
def test_syn_007_all_pdfs_come_back_in_order(bulletins: list[Bulletin]) -> None:
    from synthetic.generate import render_pdfs
    from synthetic.pdf import to_pdf

    some = bulletins[:3]
    assert list(render_pdfs(some)) == [to_pdf(bulletin) for bulletin in some]


@pytest.mark.pdf
def test_syn_007_text_is_escaped(with_errors: Bulletin) -> None:
    from dataclasses import replace

    from synthetic.pdf import to_html

    row = ["<b>x</b>", *with_errors.table_1[0][1:]]
    assert "&lt;b&gt;x&lt;/b&gt;" in to_html(replace(with_errors, table_1=[row]))
