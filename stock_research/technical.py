"""Technical analysis indicators computed on a daily OHLCV history."""

from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd


@dataclass
class Metric:
    value: Optional[float]
    signal: str  # short qualitative label, e.g. "oversold", "bullish"
    note: str = ""  # one-line reasoning


@dataclass
class TechnicalAnalysis:
    price: float
    sma20: Metric
    sma50: Metric
    sma200: Metric
    ema20: Metric
    ma_cross: Metric
    rsi: Metric
    macd: Metric
    bollinger: Metric
    atr: Metric
    volume: Metric
    pivot_levels: dict
    swing_high: Optional[float]
    swing_low: Optional[float]


def _sma(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window=window, min_periods=window).mean()


def _ema(series: pd.Series, window: int) -> pd.Series:
    return series.ewm(span=window, adjust=False).mean()


def _rsi(series: pd.Series, window: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(100).where(avg_loss != 0, rsi)


def _macd(series: pd.Series, fast=12, slow=26, signal=9):
    macd_line = _ema(series, fast) - _ema(series, slow)
    signal_line = _ema(macd_line, signal)
    hist = macd_line - signal_line
    return macd_line, signal_line, hist


def _atr(history: pd.DataFrame, window: int = 14) -> pd.Series:
    high, low, close = history["High"], history["Low"], history["Close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return tr.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()


def _weekly_pivot_levels(history: pd.DataFrame) -> dict:
    """Classic pivot points from the last fully completed week."""
    weekly = history.resample("W").agg({"High": "max", "Low": "min", "Close": "last"})
    if len(weekly) < 2:
        return {}
    last_complete = weekly.iloc[-2]
    h, l, c = last_complete["High"], last_complete["Low"], last_complete["Close"]
    pivot = (h + l + c) / 3
    return {
        "R2": pivot + (h - l),
        "R1": 2 * pivot - l,
        "P": pivot,
        "S1": 2 * pivot - h,
        "S2": pivot - (h - l),
    }


def _swing_points(history: pd.DataFrame, lookback: int = 60, order: int = 5):
    """Recent swing high/low via local extrema over a rolling window."""
    window = history.tail(lookback)
    if window.empty:
        return None, None
    highs = window["High"]
    lows = window["Low"]
    roll_max = highs.rolling(2 * order + 1, center=True, min_periods=1).max()
    roll_min = lows.rolling(2 * order + 1, center=True, min_periods=1).min()
    swing_highs = highs[highs == roll_max]
    swing_lows = lows[lows == roll_min]
    swing_high = float(swing_highs.iloc[-1]) if not swing_highs.empty else float(highs.max())
    swing_low = float(swing_lows.iloc[-1]) if not swing_lows.empty else float(lows.min())
    return swing_high, swing_low


def compute_technicals(history: pd.DataFrame) -> TechnicalAnalysis:
    close = history["Close"]
    price = float(close.iloc[-1])

    sma20 = _sma(close, 20)
    sma50 = _sma(close, 50)
    sma200 = _sma(close, 200)
    ema20 = _ema(close, 20)

    def ma_metric(series: pd.Series, label: str) -> Metric:
        val = series.iloc[-1]
        if pd.isna(val):
            return Metric(None, "n/a", "Not enough history to compute.")
        signal = "above" if price > val else "below"
        note = f"Price is {signal} {label} ({val:,.2f})."
        return Metric(float(val), signal, note)

    sma20_m = ma_metric(sma20, "SMA20")
    sma50_m = ma_metric(sma50, "SMA50")
    sma200_m = ma_metric(sma200, "SMA200")
    ema20_m = ma_metric(ema20, "EMA20")

    if pd.isna(sma50.iloc[-1]) or pd.isna(sma200.iloc[-1]):
        cross = Metric(None, "n/a", "Not enough history for golden/death cross.")
    else:
        gap = sma50.iloc[-1] - sma200.iloc[-1]
        prev_gap = (
            sma50.iloc[-2] - sma200.iloc[-2]
            if len(sma50) > 1 and not pd.isna(sma50.iloc[-2]) and not pd.isna(sma200.iloc[-2])
            else gap
        )
        if gap > 0 and prev_gap <= 0:
            cross = Metric(float(gap), "golden cross", "SMA50 just crossed above SMA200 — bullish trend shift.")
        elif gap < 0 and prev_gap >= 0:
            cross = Metric(float(gap), "death cross", "SMA50 just crossed below SMA200 — bearish trend shift.")
        elif gap > 0:
            cross = Metric(float(gap), "bullish", "SMA50 is above SMA200 — established uptrend.")
        else:
            cross = Metric(float(gap), "bearish", "SMA50 is below SMA200 — established downtrend.")

    rsi_series = _rsi(close)
    rsi_val = rsi_series.iloc[-1]
    if pd.isna(rsi_val):
        rsi_m = Metric(None, "n/a", "Not enough history to compute RSI.")
    elif rsi_val < 30:
        rsi_m = Metric(float(rsi_val), "oversold", f"RSI at {rsi_val:.1f} suggests oversold conditions.")
    elif rsi_val > 70:
        rsi_m = Metric(float(rsi_val), "overbought", f"RSI at {rsi_val:.1f} suggests overbought conditions.")
    else:
        rsi_m = Metric(float(rsi_val), "neutral", f"RSI at {rsi_val:.1f} is in a neutral range.")

    macd_line, signal_line, hist = _macd(close)
    if pd.isna(macd_line.iloc[-1]) or pd.isna(signal_line.iloc[-1]):
        macd_m = Metric(None, "n/a", "Not enough history to compute MACD.")
    else:
        m_val, s_val = macd_line.iloc[-1], signal_line.iloc[-1]
        prev_diff = macd_line.iloc[-2] - signal_line.iloc[-2] if len(macd_line) > 1 else m_val - s_val
        cur_diff = m_val - s_val
        if cur_diff > 0 and prev_diff <= 0:
            macd_m = Metric(float(cur_diff), "bullish crossover", "MACD just crossed above signal line — bullish momentum shift.")
        elif cur_diff < 0 and prev_diff >= 0:
            macd_m = Metric(float(cur_diff), "bearish crossover", "MACD just crossed below signal line — bearish momentum shift.")
        elif cur_diff > 0:
            macd_m = Metric(float(cur_diff), "bullish", "MACD is above its signal line.")
        else:
            macd_m = Metric(float(cur_diff), "bearish", "MACD is below its signal line.")

    bb_mid = sma20
    bb_std = close.rolling(20, min_periods=20).std()
    bb_upper = bb_mid + 2 * bb_std
    bb_lower = bb_mid - 2 * bb_std
    if pd.isna(bb_upper.iloc[-1]) or pd.isna(bb_lower.iloc[-1]):
        bb_m = Metric(None, "n/a", "Not enough history to compute Bollinger Bands.")
    else:
        u, l_, mid = bb_upper.iloc[-1], bb_lower.iloc[-1], bb_mid.iloc[-1]
        if price >= u:
            bb_m = Metric(float(u), "near upper band", f"Price is at/above the upper Bollinger Band ({u:,.2f}) — stretched to the upside.")
        elif price <= l_:
            bb_m = Metric(float(l_), "near lower band", f"Price is at/below the lower Bollinger Band ({l_:,.2f}) — stretched to the downside.")
        else:
            bb_m = Metric(float(mid), "within bands", f"Price is trading between the bands ({l_:,.2f} - {u:,.2f}).")

    atr_series = _atr(history)
    atr_val = atr_series.iloc[-1]
    atr_m = (
        Metric(float(atr_val), "n/a", f"Average true range of {atr_val:,.2f} over 14 periods — used to size stoploss distance.")
        if not pd.isna(atr_val)
        else Metric(None, "n/a", "Not enough history to compute ATR.")
    )

    avg_vol20 = history["Volume"].rolling(20, min_periods=1).mean().iloc[-1]
    cur_vol = history["Volume"].iloc[-1]
    if avg_vol20 and avg_vol20 > 0:
        ratio = cur_vol / avg_vol20
        if ratio > 1.5:
            vol_m = Metric(float(ratio), "high volume", f"Volume is {ratio:.1f}x the 20-day average — heightened interest.")
        elif ratio < 0.5:
            vol_m = Metric(float(ratio), "low volume", f"Volume is {ratio:.1f}x the 20-day average — light participation.")
        else:
            vol_m = Metric(float(ratio), "normal", f"Volume is in line with the 20-day average ({ratio:.1f}x).")
    else:
        vol_m = Metric(None, "n/a", "Not enough history to compute average volume.")

    pivots = _weekly_pivot_levels(history)
    swing_high, swing_low = _swing_points(history)

    return TechnicalAnalysis(
        price=price,
        sma20=sma20_m,
        sma50=sma50_m,
        sma200=sma200_m,
        ema20=ema20_m,
        ma_cross=cross,
        rsi=rsi_m,
        macd=macd_m,
        bollinger=bb_m,
        atr=atr_m,
        volume=vol_m,
        pivot_levels=pivots,
        swing_high=swing_high,
        swing_low=swing_low,
    )
