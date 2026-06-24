"""yfinance fetch layer. Returns None for any field that isn't available
rather than raising, so downstream analysis can skip unavailable rules."""

from dataclasses import dataclass, field
from typing import Optional

import pandas as pd
import yfinance as yf


class TickerNotFoundError(Exception):
    pass


@dataclass
class StockData:
    ticker: str
    history: pd.DataFrame
    info: dict = field(default_factory=dict)

    @property
    def name(self) -> Optional[str]:
        return self.info.get("longName") or self.info.get("shortName")

    @property
    def sector(self) -> Optional[str]:
        return self.info.get("sector")

    @property
    def industry(self) -> Optional[str]:
        return self.info.get("industry")

    @property
    def currency(self) -> Optional[str]:
        return self.info.get("currency")

    @property
    def current_price(self) -> Optional[float]:
        if not self.history.empty:
            return float(self.history["Close"].iloc[-1])
        return self.info.get("currentPrice")

    @property
    def previous_close(self) -> Optional[float]:
        if len(self.history) >= 2:
            return float(self.history["Close"].iloc[-2])
        return self.info.get("previousClose")

    @property
    def day_change_pct(self) -> Optional[float]:
        cur, prev = self.current_price, self.previous_close
        if cur is None or prev in (None, 0):
            return None
        return (cur - prev) / prev * 100


def fetch_stock_data(ticker: str, period: str = "1y", interval: str = "1d") -> StockData:
    t = yf.Ticker(ticker)
    history = t.history(period=period, interval=interval)
    if history.empty:
        raise TickerNotFoundError(
            f"No price data found for ticker '{ticker}'. Check the symbol "
            f"(e.g. use '.NS' suffix for NSE, '.BO' for BSE)."
        )
    try:
        info = t.info or {}
    except Exception:
        info = {}
    return StockData(ticker=ticker, history=history, info=info)


# (info_key, label) pairs pulled into the fundamentals layer.
FUNDAMENTAL_FIELDS = [
    "trailingPE",
    "forwardPE",
    "priceToBook",
    "pegRatio",
    "enterpriseToEbitda",
    "returnOnEquity",
    "returnOnAssets",
    "profitMargins",
    "operatingMargins",
    "revenueGrowth",
    "earningsGrowth",
    "debtToEquity",
    "currentRatio",
    "dividendYield",
    "payoutRatio",
]


def fetch_fundamentals(data: StockData) -> dict:
    """Pull raw fundamental fields from .info, defaulting missing ones to None."""
    return {key: data.info.get(key) for key in FUNDAMENTAL_FIELDS}
