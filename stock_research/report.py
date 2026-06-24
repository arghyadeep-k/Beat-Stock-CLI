"""Rich-rendered terminal report."""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from stock_research.data import StockData
from stock_research.fundamental import FundamentalAnalysis
from stock_research.scoring import Recommendation
from stock_research.technical import TechnicalAnalysis

_FLAG_COLOR = {"good": "green", "neutral": "yellow", "weak": "red", "n/a": "dim"}
_SIGNAL_COLOR = {
    "oversold": "green", "overbought": "red", "neutral": "yellow",
    "bullish": "green", "bearish": "red", "golden cross": "green",
    "death cross": "red", "bullish crossover": "green", "bearish crossover": "red",
    "above": "green", "below": "red", "near lower band": "green",
    "near upper band": "red", "within bands": "yellow",
    "high volume": "cyan", "low volume": "dim", "normal": "yellow", "n/a": "dim",
}
_STANCE_COLOR = {
    "Strong Buy": "bold green", "Buy": "green", "Hold": "yellow",
    "Sell": "red", "Strong Sell": "bold red",
}


def render_header(console: Console, data: StockData):
    change = data.day_change_pct
    change_str = f"{change:+.2f}%" if change is not None else "n/a"
    change_color = "green" if (change or 0) >= 0 else "red"
    price = data.current_price
    price_str = f"{price:,.2f}" if price is not None else "n/a"

    title = f"{data.name or data.ticker} ({data.ticker})"
    body = Text()
    body.append(f"Price: {price_str} ", style="bold")
    body.append(f"({change_str})\n", style=change_color)
    body.append(f"Sector: {data.sector or 'n/a'}  |  Industry: {data.industry or 'n/a'}")
    console.print(Panel(body, title=title, border_style="blue"))


def _metric_rows(table: Table, metrics):
    for m in metrics:
        flag_color = _FLAG_COLOR.get(m.flag, "white")
        table.add_row(m.label, m.display, Text(m.flag, style=flag_color), m.note)


def render_fundamentals(console: Console, fa: FundamentalAnalysis):
    table = Table(title="Fundamental Analysis", show_lines=False, expand=True)
    table.add_column("Metric", style="bold")
    table.add_column("Value")
    table.add_column("Flag")
    table.add_column("Reasoning", overflow="fold")

    for group_name, group in (
        ("Valuation", fa.valuation), ("Profitability", fa.profitability),
        ("Growth", fa.growth), ("Financial Health", fa.health), ("Dividend", fa.dividend),
    ):
        if not group:
            continue
        table.add_row(Text(group_name, style="bold underline"), "", "", "")
        _metric_rows(table, group)

    console.print(table)


def render_technicals(console: Console, ta: TechnicalAnalysis):
    table = Table(title="Technical Analysis", show_lines=False, expand=True)
    table.add_column("Indicator", style="bold")
    table.add_column("Value")
    table.add_column("Signal")
    table.add_column("Reasoning", overflow="fold")

    rows = [
        ("SMA20", ta.sma20), ("SMA50", ta.sma50), ("SMA200", ta.sma200),
        ("EMA20", ta.ema20), ("MA Trend", ta.ma_cross), ("RSI(14)", ta.rsi),
        ("MACD", ta.macd), ("Bollinger Bands", ta.bollinger), ("ATR(14)", ta.atr),
        ("Volume", ta.volume),
    ]
    for label, m in rows:
        val_str = f"{m.value:,.2f}" if m.value is not None else "n/a"
        sig_color = _SIGNAL_COLOR.get(m.signal, "white")
        table.add_row(label, val_str, Text(m.signal, style=sig_color), m.note)

    console.print(table)


def render_levels(console: Console, ta: TechnicalAnalysis):
    lines = Text()
    if ta.swing_high is not None:
        lines.append(f"Recent swing high: {ta.swing_high:,.2f}\n")
    if ta.swing_low is not None:
        lines.append(f"Recent swing low:  {ta.swing_low:,.2f}\n")
    if ta.pivot_levels:
        lines.append("\nWeekly pivot levels:\n", style="bold")
        for key in ("R2", "R1", "P", "S1", "S2"):
            if key in ta.pivot_levels:
                lines.append(f"  {key}: {ta.pivot_levels[key]:,.2f}\n")
    if not lines.plain.strip():
        lines.append("Not enough history to compute support/resistance levels.")
    console.print(Panel(lines, title="Support / Resistance", border_style="magenta"))


def render_recommendation(console: Console, rec: Recommendation, currency: str = ""):
    stance_style = _STANCE_COLOR.get(rec.stance, "white")
    body = Text()
    body.append("Stance: ", style="bold")
    body.append(f"{rec.stance}\n\n", style=stance_style)
    body.append(
        f"Technical score: {rec.technical_score:+.2f}   "
        f"Fundamental score: {rec.fundamental_score:+.2f}   "
        f"Overall: {rec.overall_score:+.2f}\n\n"
    )

    if rec.buy_zone:
        body.append("Buy zone: ", style="bold")
        body.append(f"{rec.buy_zone[0]:,.2f} - {rec.buy_zone[1]:,.2f} {currency}\n")
    if rec.buy_zone_note:
        body.append(f"  {rec.buy_zone_note}\n", style="dim")

    if rec.target_zone:
        body.append("Target / sell zone: ", style="bold")
        body.append(f"{rec.target_zone[0]:,.2f} - {rec.target_zone[1]:,.2f} {currency}\n")

    if rec.stoploss is not None:
        body.append("Stoploss: ", style="bold")
        body.append(f"{rec.stoploss:,.2f} {currency}\n", style="red")

    if rec.risk_reward is not None:
        body.append("Risk-Reward: ", style="bold")
        body.append(f"{rec.risk_reward}:1\n")
    if rec.risk_reward_note:
        body.append(f"  {rec.risk_reward_note}\n", style="dim")

    if rec.reasons:
        body.append("\nReasoning:\n", style="bold")
        for tone, note in rec.reasons:
            color = "green" if tone == "bullish" else "red"
            body.append("  • ", style=color)
            body.append(f"{note}\n")

    console.print(Panel(body, title="Recommendation", border_style=stance_style.split()[-1]))


def render_report(
    data: StockData,
    ta: TechnicalAnalysis,
    fa: FundamentalAnalysis,
    rec: Recommendation,
    show_fundamentals: bool = True,
):
    console = Console()
    render_header(console, data)
    if show_fundamentals:
        render_fundamentals(console, fa)
    render_technicals(console, ta)
    render_levels(console, ta)
    render_recommendation(console, rec, currency=data.currency or "")
