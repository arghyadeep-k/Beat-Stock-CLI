"""Rule-based recommendation engine combining technical + fundamental signals
into an overall stance, buy/sell zones, stoploss, target and risk-reward."""

from dataclasses import dataclass, field
from typing import Optional

from stock_research.fundamental import FundamentalAnalysis
from stock_research.technical import TechnicalAnalysis

_FLAG_SCORE = {"good": 1.0, "neutral": 0.0, "weak": -1.0}


@dataclass
class Recommendation:
    stance: str
    technical_score: float
    fundamental_score: float
    overall_score: float
    reasons: list = field(default_factory=list)
    buy_zone: Optional[tuple] = None
    buy_zone_note: str = ""
    target_zone: Optional[tuple] = None
    stoploss: Optional[float] = None
    risk_reward: Optional[float] = None
    risk_reward_note: str = ""


def _technical_score(ta: TechnicalAnalysis, reasons: list) -> float:
    points = []

    cross = ta.ma_cross
    if cross.signal == "golden cross":
        points.append(1.0); reasons.append(("bullish", cross.note))
    elif cross.signal == "death cross":
        points.append(-1.0); reasons.append(("bearish", cross.note))
    elif cross.signal == "bullish":
        points.append(0.5); reasons.append(("bullish", cross.note))
    elif cross.signal == "bearish":
        points.append(-0.5); reasons.append(("bearish", cross.note))

    rsi = ta.rsi
    if rsi.signal == "oversold":
        points.append(0.5); reasons.append(("bullish", rsi.note))
    elif rsi.signal == "overbought":
        points.append(-0.5); reasons.append(("bearish", rsi.note))

    macd = ta.macd
    if macd.signal == "bullish crossover":
        points.append(1.0); reasons.append(("bullish", macd.note))
    elif macd.signal == "bearish crossover":
        points.append(-1.0); reasons.append(("bearish", macd.note))
    elif macd.signal == "bullish":
        points.append(0.5); reasons.append(("bullish", macd.note))
    elif macd.signal == "bearish":
        points.append(-0.5); reasons.append(("bearish", macd.note))

    bb = ta.bollinger
    if bb.signal == "near lower band":
        points.append(0.5); reasons.append(("bullish", bb.note))
    elif bb.signal == "near upper band":
        points.append(-0.5); reasons.append(("bearish", bb.note))

    return sum(points) / len(points) if points else 0.0


def _fundamental_score(fa: FundamentalAnalysis, reasons: list) -> float:
    points = []
    for group in (fa.valuation, fa.profitability, fa.growth, fa.health):
        for m in group:
            if m.flag in _FLAG_SCORE and m.flag != "neutral":
                points.append(_FLAG_SCORE[m.flag])
                tone = "bullish" if m.flag == "good" else "bearish"
                reasons.append((tone, f"{m.label}: {m.display} — {m.note}"))
            elif m.flag in _FLAG_SCORE:
                points.append(0.0)
    return sum(points) / len(points) if points else 0.0


def _stance(score: float) -> str:
    if score >= 0.5:
        return "Strong Buy"
    if score >= 0.15:
        return "Buy"
    if score > -0.15:
        return "Hold"
    if score > -0.5:
        return "Sell"
    return "Strong Sell"


def _nearest_support(ta: TechnicalAnalysis) -> Optional[float]:
    price = ta.price
    candidates = []
    if ta.swing_low is not None and ta.swing_low < price:
        candidates.append(ta.swing_low)
    s1 = ta.pivot_levels.get("S1")
    if s1 is not None and s1 < price:
        candidates.append(s1)
    if ta.sma50.value is not None and ta.sma50.value < price:
        candidates.append(ta.sma50.value)
    return max(candidates) if candidates else None


def _nearest_resistance(ta: TechnicalAnalysis) -> Optional[float]:
    price = ta.price
    candidates = []
    if ta.swing_high is not None and ta.swing_high > price:
        candidates.append(ta.swing_high)
    r1 = ta.pivot_levels.get("R1")
    if r1 is not None and r1 > price:
        candidates.append(r1)
    return min(candidates) if candidates else None


def build_recommendation(ta: TechnicalAnalysis, fa: FundamentalAnalysis) -> Recommendation:
    reasons: list = []
    tech_score = _technical_score(ta, reasons)
    fund_score = _fundamental_score(fa, reasons)
    overall = 0.5 * tech_score + 0.5 * fund_score
    stance = _stance(overall)

    price = ta.price
    atr = ta.atr.value

    support = _nearest_support(ta)
    resistance = _nearest_resistance(ta)

    conflicting = (tech_score > 0.3 and fund_score < -0.3) or (tech_score < -0.3 and fund_score > 0.3)

    buy_zone = None
    buy_zone_note = ""
    stoploss = None
    target_zone = None
    risk_reward = None
    risk_reward_note = ""

    if conflicting:
        buy_zone_note = (
            "Technical and fundamental signals are pulling in opposite directions — "
            "wait for confirmation before entering."
        )
    else:
        if support is not None:
            zone_width = (atr * 0.3) if atr else price * 0.01
            buy_zone = (round(support, 2), round(support + zone_width, 2))
            buy_zone_note = f"Anchored to nearest support/structure at {support:,.2f}."
        elif atr:
            buy_zone = (round(price - atr, 2), round(price - 0.5 * atr, 2))
            buy_zone_note = "No clear structural support found — zone derived from ATR pullback."

        if support is not None and atr:
            structural_stop = support
            atr_stop = price - 2 * atr
            stoploss = round(max(structural_stop, atr_stop), 2) if structural_stop < price else round(atr_stop, 2)
        elif atr:
            stoploss = round(price - 2 * atr, 2)
        elif support is not None:
            stoploss = round(support, 2)

        if stoploss is not None and stoploss < price:
            risk = price - stoploss
            if resistance is not None and resistance > price:
                target_zone = (round(resistance - (atr * 0.3 if atr else 0), 2), round(resistance, 2))
                reward = resistance - price
            else:
                reward = risk * 2
                target_zone = (round(price + reward * 0.9, 2), round(price + reward, 2))
            risk_reward = round(reward / risk, 2) if risk > 0 else None
            if risk_reward is not None and risk_reward < 2:
                risk_reward_note = (
                    f"Risk-reward of {risk_reward}:1 is below the commonly recommended 2:1 — "
                    "size the position accordingly or wait for a better entry."
                )
            elif risk_reward is not None:
                risk_reward_note = f"Risk-reward of {risk_reward}:1 meets a favorable threshold."

    return Recommendation(
        stance=stance,
        technical_score=round(tech_score, 2),
        fundamental_score=round(fund_score, 2),
        overall_score=round(overall, 2),
        reasons=reasons,
        buy_zone=buy_zone,
        buy_zone_note=buy_zone_note,
        target_zone=target_zone,
        stoploss=stoploss,
        risk_reward=risk_reward,
        risk_reward_note=risk_reward_note,
    )
