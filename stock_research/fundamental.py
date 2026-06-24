"""Fundamental ratio analysis with rule-of-thumb qualitative thresholds.

Thresholds are generic heuristics (not sector-adjusted) intended to give a
quick directional read, not a precise valuation.
"""

from dataclasses import dataclass
from typing import Optional

from stock_research.data import StockData, fetch_fundamentals


@dataclass
class FundamentalMetric:
    label: str
    value: Optional[float]
    display: str
    flag: str  # "good" / "neutral" / "weak" / "n/a"
    note: str


@dataclass
class FundamentalAnalysis:
    valuation: list
    profitability: list
    growth: list
    health: list
    dividend: list


def _pct(v: Optional[float]) -> str:
    return f"{v * 100:.1f}%" if v is not None else "n/a"


def _num(v: Optional[float]) -> str:
    return f"{v:.2f}" if v is not None else "n/a"


def _metric(label, value, display, flag, note) -> FundamentalMetric:
    if value is None:
        return FundamentalMetric(label, None, "n/a", "n/a", "Data not available from source.")
    return FundamentalMetric(label, value, display, flag, note)


def analyze_fundamentals(data: StockData) -> FundamentalAnalysis:
    f = fetch_fundamentals(data)

    valuation = [
        _metric(
            "P/E (trailing)", f["trailingPE"], _num(f["trailingPE"]),
            "good" if f["trailingPE"] is not None and f["trailingPE"] < 20 else
            "weak" if f["trailingPE"] is not None and f["trailingPE"] > 35 else "neutral",
            "P/E below ~20 is generally considered reasonably priced; above ~35 is expensive.",
        ),
        _metric(
            "P/E (forward)", f["forwardPE"], _num(f["forwardPE"]),
            "good" if f["forwardPE"] is not None and f["forwardPE"] < 20 else
            "weak" if f["forwardPE"] is not None and f["forwardPE"] > 35 else "neutral",
            "Forward P/E reflects expected earnings; lower suggests cheaper relative to growth.",
        ),
        _metric(
            "P/B", f["priceToBook"], _num(f["priceToBook"]),
            "good" if f["priceToBook"] is not None and f["priceToBook"] < 3 else
            "weak" if f["priceToBook"] is not None and f["priceToBook"] > 6 else "neutral",
            "P/B below ~3 is typically reasonable; above ~6 signals a rich valuation.",
        ),
        _metric(
            "PEG", f["pegRatio"], _num(f["pegRatio"]),
            "good" if f["pegRatio"] is not None and f["pegRatio"] < 1 else
            "weak" if f["pegRatio"] is not None and f["pegRatio"] > 2 else "neutral",
            "PEG < 1 suggests the stock is attractively priced relative to its growth rate.",
        ),
        _metric(
            "EV/EBITDA", f["enterpriseToEbitda"], _num(f["enterpriseToEbitda"]),
            "good" if f["enterpriseToEbitda"] is not None and f["enterpriseToEbitda"] < 12 else
            "weak" if f["enterpriseToEbitda"] is not None and f["enterpriseToEbitda"] > 20 else "neutral",
            "EV/EBITDA below ~12 is generally reasonable; above ~20 is rich.",
        ),
    ]

    profitability = [
        _metric(
            "Return on Equity", f["returnOnEquity"], _pct(f["returnOnEquity"]),
            "good" if f["returnOnEquity"] is not None and f["returnOnEquity"] > 0.15 else
            "weak" if f["returnOnEquity"] is not None and f["returnOnEquity"] < 0.05 else "neutral",
            "ROE above ~15% indicates efficient use of shareholder capital.",
        ),
        _metric(
            "Return on Assets", f["returnOnAssets"], _pct(f["returnOnAssets"]),
            "good" if f["returnOnAssets"] is not None and f["returnOnAssets"] > 0.07 else
            "weak" if f["returnOnAssets"] is not None and f["returnOnAssets"] < 0.02 else "neutral",
            "ROA above ~7% reflects efficient asset utilization.",
        ),
        _metric(
            "Operating Margin", f["operatingMargins"], _pct(f["operatingMargins"]),
            "good" if f["operatingMargins"] is not None and f["operatingMargins"] > 0.15 else
            "weak" if f["operatingMargins"] is not None and f["operatingMargins"] < 0.05 else "neutral",
            "Higher operating margin signals stronger core-business profitability.",
        ),
        _metric(
            "Net Profit Margin", f["profitMargins"], _pct(f["profitMargins"]),
            "good" if f["profitMargins"] is not None and f["profitMargins"] > 0.10 else
            "weak" if f["profitMargins"] is not None and f["profitMargins"] < 0.03 else "neutral",
            "Net margin above ~10% indicates healthy bottom-line conversion.",
        ),
    ]

    growth = [
        _metric(
            "Revenue Growth (YoY)", f["revenueGrowth"], _pct(f["revenueGrowth"]),
            "good" if f["revenueGrowth"] is not None and f["revenueGrowth"] > 0.10 else
            "weak" if f["revenueGrowth"] is not None and f["revenueGrowth"] < 0 else "neutral",
            "Consistent double-digit revenue growth signals strong demand.",
        ),
        _metric(
            "Earnings Growth (YoY)", f["earningsGrowth"], _pct(f["earningsGrowth"]),
            "good" if f["earningsGrowth"] is not None and f["earningsGrowth"] > 0.10 else
            "weak" if f["earningsGrowth"] is not None and f["earningsGrowth"] < 0 else "neutral",
            "Positive, growing earnings support a higher valuation multiple.",
        ),
    ]

    health = [
        _metric(
            "Debt/Equity", f["debtToEquity"], _num(f["debtToEquity"]),
            "good" if f["debtToEquity"] is not None and f["debtToEquity"] < 50 else
            "weak" if f["debtToEquity"] is not None and f["debtToEquity"] > 150 else "neutral",
            "Debt/Equity below ~50 indicates conservative leverage; above ~150 is highly leveraged.",
        ),
        _metric(
            "Current Ratio", f["currentRatio"], _num(f["currentRatio"]),
            "good" if f["currentRatio"] is not None and f["currentRatio"] > 1.5 else
            "weak" if f["currentRatio"] is not None and f["currentRatio"] < 1 else "neutral",
            "Current ratio above 1.5 suggests comfortable short-term liquidity.",
        ),
    ]

    dividend = []
    if f["dividendYield"] is not None:
        # yfinance reports dividendYield already as a percentage value (e.g. 0.37 == 0.37%),
        # unlike most other ratio fields here which are fractions (e.g. payoutRatio).
        yield_pct = f["dividendYield"]
        dividend.append(
            _metric(
                "Dividend Yield", yield_pct, f"{yield_pct:.2f}%",
                "good" if yield_pct > 2 else "neutral",
                "A meaningful yield can cushion downside and signals cash generation.",
            )
        )
    if f["payoutRatio"] is not None:
        dividend.append(
            _metric(
                "Payout Ratio", f["payoutRatio"], _pct(f["payoutRatio"]),
                "good" if f["payoutRatio"] < 0.6 else
                "weak" if f["payoutRatio"] > 0.9 else "neutral",
                "Payout ratio below ~60% suggests the dividend is well covered by earnings.",
            )
        )

    return FundamentalAnalysis(
        valuation=valuation, profitability=profitability, growth=growth,
        health=health, dividend=dividend,
    )
