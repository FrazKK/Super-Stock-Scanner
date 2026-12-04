"""Minimal stand-in for the `tradingview-screener` package, which was removed from PyPI and GitHub in Dec 2026.

Covers only what this repo uses: Query().set_markets().select().where().order_by().limit().get_scanner_data()
and col(...) with ==, !=, >, >=, <, <=, .between() and .isin(). It posts to TradingView's public scanner
endpoint exactly as the original library did and returns (total_count, DataFrame) with a 'ticker' column
followed by the selected columns.
"""
from __future__ import annotations

import pandas as pd
import requests

URL = "https://scanner.tradingview.com/{market}/scan"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Origin": "https://www.tradingview.com",
    "Referer": "https://www.tradingview.com/",
}


class Column:
    def __init__(self, name: str):
        self.name = name

    @staticmethod
    def _right(other):
        return other.name if isinstance(other, Column) else other

    def _f(self, op, other):
        return {"left": self.name, "operation": op, "right": self._right(other)}

    def __gt__(self, other):
        return self._f("greater", other)

    def __ge__(self, other):
        return self._f("egreater", other)

    def __lt__(self, other):
        return self._f("less", other)

    def __le__(self, other):
        return self._f("eless", other)

    def __eq__(self, other):
        return self._f("equal", other)

    def __ne__(self, other):
        return self._f("nequal", other)

    def between(self, low, high):
        return {"left": self.name, "operation": "in_range", "right": [self._right(low), self._right(high)]}

    def isin(self, values):
        return {"left": self.name, "operation": "in_range", "right": list(values)}

    __hash__ = object.__hash__


def col(name: str) -> Column:
    return Column(name)


class Query:
    def __init__(self):
        self.market = "america"
        self.query = {
            "markets": ["america"],
            "symbols": {"query": {"types": []}, "tickers": []},
            "options": {"lang": "en"},
            "columns": ["name", "close", "volume", "market_cap_basic"],
            "sort": {"sortBy": "volume", "sortOrder": "desc"},
            "range": [0, 50],
        }

    def set_markets(self, *markets):
        self.market = markets[0] if len(markets) == 1 else "global"
        self.query["markets"] = list(markets)
        return self

    def select(self, *columns):
        self.query["columns"] = list(columns)
        return self

    def where(self, *filters):
        self.query["filter"] = list(filters)
        return self

    def order_by(self, column, ascending=True):
        self.query["sort"] = {"sortBy": column, "sortOrder": "asc" if ascending else "desc"}
        return self

    def limit(self, n):
        self.query["range"] = [self.query["range"][0], n]
        return self

    def get_scanner_data(self, timeout=30, **kwargs):
        r = requests.post(URL.format(market=self.market), json=self.query, headers=HEADERS, timeout=timeout, **kwargs)
        if not r.ok:
            # keep the server's message (e.g. 'Unknown field "x"') in the error so callers can drop bad columns
            raise requests.HTTPError(f"{r.status_code} {r.reason}: {r.text}", response=r)
        j = r.json()
        cols = self.query["columns"]
        rows = [[row["s"], *row["d"]] for row in j.get("data") or []]
        return j.get("totalCount", len(rows)), pd.DataFrame(rows, columns=["ticker", *cols])
