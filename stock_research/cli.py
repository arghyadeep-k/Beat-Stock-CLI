import typer
from rich.console import Console

from stock_research.data import TickerNotFoundError, fetch_stock_data
from stock_research.fundamental import analyze_fundamentals
from stock_research.report import render_report
from stock_research.scoring import build_recommendation
from stock_research.technical import compute_technicals

app = typer.Typer(add_completion=False)


@app.command()
def main(
    ticker: str = typer.Argument(..., help="Ticker symbol, e.g. AAPL, RELIANCE.NS, INFY.BO"),
    period: str = typer.Option("1y", "--period", help="History window: 6mo, 1y, 2y, 5y, etc."),
    no_fundamentals: bool = typer.Option(False, "--no-fundamentals", help="Skip the fundamentals section."),
):
    """Run fundamental + technical analysis on TICKER and print a CLI report."""
    console = Console()
    try:
        data = fetch_stock_data(ticker.upper(), period=period)
    except TickerNotFoundError as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)
    except Exception as e:
        console.print(f"[bold red]Error fetching data for '{ticker}':[/bold red] {e}")
        raise typer.Exit(code=1)

    ta = compute_technicals(data.history)
    fa = analyze_fundamentals(data)
    rec = build_recommendation(ta, fa)

    render_report(data, ta, fa, rec, show_fundamentals=not no_fundamentals)


if __name__ == "__main__":
    app()
