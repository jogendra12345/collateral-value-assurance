"""SYN-007: the PDF form of a bulletin. Needs Pango: run it in the container image."""

from collections.abc import Sequence
from html import escape
from typing import NoReturn

from weasyprint import HTML
from weasyprint.urls import FatalURLFetchingError, URLFetcher

from synthetic.bulletins import TABLE_1, TABLE_2, Bulletin, Row
from synthetic.files import NOTICE, TITLE_1, TITLE_2

# Separate borders: WeasyPrint takes almost twice as long with collapsed ones.
_STYLE = """
@page {
  size: A4 landscape; margin: 12mm 8mm;
  @bottom-center { content: counter(page); font: 7pt "DejaVu Sans"; }
}
body { font: 5.5pt "DejaVu Sans"; }
h1 { font-size: 16pt; margin-top: 60mm; text-align: center; }
h2 { font-size: 10pt; break-before: page; }
p { font-size: 9pt; text-align: center; }
table { border-collapse: separate; border-spacing: 0; width: 100%; }
th, td { border-bottom: 0.2pt solid #575756; padding: 1pt 1.5pt; text-align: left; }
.total { font-weight: bold; }
"""


class UrlRefused(FatalURLFetchingError):  # type: ignore[misc]
    """A page asked for a URL (SEC-84). Fatal: WeasyPrint only logs other errors."""


class _NoUrls(URLFetcher):  # type: ignore[misc]
    def fetch(self, url: str, headers: object = None) -> NoReturn:
        raise UrlRefused(url)


def to_pdf(bulletin: Bulletin) -> bytes:
    return render(to_html(bulletin))


def to_html(bulletin: Bulletin) -> str:
    week = bulletin.week
    style = f"<style>{_STYLE}</style>"
    head = f'<meta charset="utf-8"><title>{escape(NOTICE)}</title>{style}'
    cover = (
        "<h1>Weekly Bulletin For Real Estate and Residential Units</h1>"
        f"<p>{week.start:%d/%m/%Y} - {week.end:%d/%m/%Y}</p><p>{escape(NOTICE)}</p>"
    )
    first = _table(TITLE_1, TABLE_1, bulletin.table_1, bulletin.total_1)
    second = _table(TITLE_2, TABLE_2, bulletin.table_2, bulletin.total_2)
    return (
        f'<!DOCTYPE html><html lang="en"><head>{head}</head>'
        f"<body>{cover}{first}{second}</body></html>"
    )


def _table(title: str, columns: Sequence[str], rows: list[Row], total: Row) -> str:
    return "".join(
        [
            f"<h2>{escape(title)}</h2><table><thead>{_row(columns, 'th')}</thead>",
            "<tbody>",
            *[_row(row, "td") for row in rows],
            _row(total, "td", ' class="total"'),
            "</tbody></table>",
        ]
    )


def _row(cells: Sequence[str], tag: str, extra: str = "") -> str:
    inner = "".join(f"<{tag}>{escape(text)}</{tag}>" for text in cells)
    return f"<tr{extra}>{inner}</tr>"


def render(html: str) -> bytes:
    pdf: bytes = HTML(string=html, url_fetcher=_NoUrls()).write_pdf()
    return pdf
