# stock-research

CLI tool for quick fundamental + technical analysis on any stock ticker, with
a rule-based recommendation (buy/sell zones, stoploss, target, risk-reward).

## Install

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
```

## Usage

```bash
.venv/bin/stockcli AAPL
.venv/bin/stockcli RELIANCE.NS --period 2y
.venv/bin/stockcli INFY.BO --no-fundamentals
```

Use exchange suffixes for non-US tickers (`.NS` for NSE, `.BO` for BSE, etc.) —
yfinance resolves whatever Yahoo Finance recognizes.

## What it shows

- **Fundamentals**: valuation (P/E, P/B, PEG, EV/EBITDA), profitability (ROE,
  ROA, margins), growth (revenue/earnings YoY), financial health
  (debt/equity, current ratio), dividend.
- **Technicals**: SMAs/EMA, golden/death cross, RSI, MACD, Bollinger Bands,
  ATR, volume vs average.
- **Support/Resistance**: recent swing high/low, weekly pivot points.
- **Recommendation**: overall stance (Strong Buy → Strong Sell), buy zone,
  target/sell zone, stoploss, risk-reward ratio — each with the reasoning
  behind it.

All thresholds are generic rules of thumb, not sector-adjusted investment
advice — use as a research starting point, not a signal to trade on blindly.
