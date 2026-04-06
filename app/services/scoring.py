from __future__ import annotations


def risk_label(score: int) -> str:
    if score >= 75:
        return "high"
    if score >= 45:
        return "medium"
    return "low"


def penalty_for_range(
    value: float | None,
    ideal_min: float,
    ideal_max: float,
    max_penalty: int,
) -> int:
    if value is None:
        return max_penalty // 3
    if ideal_min <= value <= ideal_max:
        return 0

    if value < ideal_min:
        spread = ideal_min - value
        width = max(ideal_min, 1)
    else:
        spread = value - ideal_max
        width = max(ideal_max, 1)

    return int(max_penalty * min(spread / width, 1.0))


def clamp_score(value: int) -> int:
    return max(0, min(100, value))


def choose_recommended_crop(
    rainfall_mm: float | None,
    temperature_c: float | None,
    moisture_pct: float | None,
) -> str:
    if rainfall_mm is not None and rainfall_mm > 120:
        return "Paddy"
    if temperature_c is not None and temperature_c > 32:
        return "Millets"
    if moisture_pct is not None and moisture_pct < 25:
        return "Pulses"
    return "Vegetables"

