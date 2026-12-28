"""Published rates in each provider's display currency and DeepSeek rate periods."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
import math
from typing import NamedTuple


class TokenRates(NamedTuple):
    """Rates per million tokens. None means that a cache-write rate does not apply."""

    input: float
    cached_read: float
    cache_write_30m: float | None
    cache_write_12h: float | None
    output: float


@dataclass(frozen=True)
class PricingPreset:
    currency: str
    rates: TokenRates
    pricing_label: str
    checked_on: str
    source_url: str
    off_peak_rates: TokenRates | None = None


_CHECKED_ON = '2026-11-11'
_OPENAI_SOURCE = 'https://developers.openai.com/api/docs/pricing'
_DEEPSEEK_SOURCE = 'https://api-docs.deepseek.com/zh-cn/quick_start/pricing/'

OPENAI_RATES = {
    'gpt-6.1-terra': TokenRates(1., .05, 1.25, 2.5, 5.),
    'gpt-6.1-sol': TokenRates(2., .1, 2.5, 5., 10.),
    'gpt-6-astra': TokenRates(10., 1., 12.5, 25., 50.),
    'gpt-6-luna': TokenRates(.1, .01, .125, .25, .5),
}
_FLASH = PricingPreset('CNY', TokenRates(2., .04, None, None, 8.),
                       '公开高峰价', _CHECKED_ON, _DEEPSEEK_SOURCE,
                       off_peak_rates=TokenRates(1., .02, None, None, 4.))
_PRO = PricingPreset('CNY', TokenRates(9., .30, None, None, 27.),
                     '公开高峰价', _CHECKED_ON, _DEEPSEEK_SOURCE,
                     off_peak_rates=TokenRates(4.5, .15, None, None, 13.5))
_PRESETS = {
    **{model: PricingPreset('USD', rates, '公开标准价', _CHECKED_ON, _OPENAI_SOURCE)
       for model, rates in OPENAI_RATES.items()},
    'deepseek-flash': _FLASH,
    'deepseek-v4-flash': _FLASH,
    'deepseek-v4-flash-vision-exp': _FLASH,
    'deepseek-v4-pro': _PRO,
}


def pricing_for_model(model: str) -> PricingPreset | None:
    return _PRESETS.get(model.strip()) if isinstance(model, str) else None


_BEIJING = timezone(timedelta(hours=8))
_PEAK_WINDOWS = ((time(9), time(12)), (time(14), time(18)))
# Inclusive holiday dates from State Council notices, checked 2026-11-11.
# 2026: https://www.beijing.gov.cn/zhengce/zhengcefagui/202511/t20251104_4258873.html
# 2027: https://chinajob.mohrss.gov.cn/h5/c/2026-11-09/635850.shtml
_PUBLIC_HOLIDAYS = {
    2026: (
        (date(2026, 1, 1), date(2026, 1, 3)),
        (date(2026, 2, 15), date(2026, 2, 23)),
        (date(2026, 4, 4), date(2026, 4, 6)),
        (date(2026, 5, 1), date(2026, 5, 5)),
        (date(2026, 6, 19), date(2026, 6, 21)),
        (date(2026, 9, 25), date(2026, 9, 27)),
        (date(2026, 10, 1), date(2026, 10, 7)),
    ),
    2027: (
        (date(2027, 1, 1), date(2027, 1, 3)),
        (date(2027, 2, 5), date(2027, 2, 13)),
        (date(2027, 4, 3), date(2027, 4, 5)),
        (date(2027, 5, 1), date(2027, 5, 5)),
        (date(2027, 6, 9), date(2027, 6, 9)),
        (date(2027, 9, 15), date(2027, 9, 15)),
        (date(2027, 10, 1), date(2027, 10, 7)),
    ),
}


def deepseek_pricing_period(started_at: float | None, finished_at: float | None) -> str | None:
    """Resolve a whole request interval to a Beijing rate period, if known."""
    if type(started_at) not in (int, float) or type(finished_at) not in (int, float):
        return None
    try:
        if not math.isfinite(started_at) or not math.isfinite(finished_at) or finished_at < started_at:
            return None
        day = datetime.fromtimestamp(math.floor(started_at), _BEIJING).date()
        last_day = datetime.fromtimestamp(math.floor(finished_at), _BEIJING).date()
    except (OverflowError, OSError, ValueError):
        return None

    period = 'off_peak'
    while day <= last_day:
        holidays = _PUBLIC_HOLIDAYS.get(day.year)
        if holidays is None:
            return None
        if day.weekday() < 5 and not any(first <= day <= last for first, last in holidays):
            for opening, closing in _PEAK_WINDOWS:
                peak_start = datetime.combine(day, opening, _BEIJING).timestamp()
                peak_end = datetime.combine(day, closing, _BEIJING).timestamp()
                if started_at < peak_start <= finished_at or started_at < peak_end <= finished_at:
                    return None
                if peak_start <= started_at < peak_end:
                    period = 'peak'
        day += timedelta(days=1)
    return period
