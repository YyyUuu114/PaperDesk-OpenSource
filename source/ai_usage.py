"""Normalize reported token usage and estimate request cost from published rates."""
from __future__ import annotations

from dataclasses import dataclass
import math

from ai_pricing import OPENAI_RATES as OPENAI_RATES
from ai_pricing import TokenRates, deepseek_pricing_period, pricing_for_model


_OPENAI_TIERS = {'default': 1., 'standard': 1., 'flex': .5, 'batch': .5,
                 'fast': 2., 'priority': 2.}
# https://developers.openai.com/api/docs/guides/ultrafast-mode
_ULTRAFAST_MODELS = {'gpt-6-astra', 'gpt-6.1-sol'}


@dataclass(frozen=True)
class CostEstimate:
    amount: float
    currency: str
    pricing_label: str
    checked_on: str


def _count(value):
    return value if type(value) is int and value >= 0 else None


def usage_summary(usage):
    """Return normalized counts, or None when required usage is unavailable.

    Cache writes are disjoint from reads and ordinary input. Positive writes
    without a complete TTL breakdown remain visible but cannot be priced.
    Supports Responses, Chat Completions and DeepSeek's cache-hit field.
    """
    if not isinstance(usage, dict):
        return None
    input_tokens = _count(usage.get('input_tokens', usage.get('prompt_tokens')))
    output_tokens = _count(usage.get('output_tokens', usage.get('completion_tokens')))
    if input_tokens is None or output_tokens is None:
        return None
    details = usage.get('input_tokens_details', usage.get('prompt_tokens_details'))
    if details is None:
        details = {}
    if not isinstance(details, dict):
        return None
    cached = _count(details.get('cached_tokens', usage.get('prompt_cache_hit_tokens', 0)))
    writes = _count(details.get('cache_write_tokens', 0))
    if cached is None or writes is None:
        return None
    breakdown = details.get('cache_write_tokens_details')
    if breakdown is None:
        write_30m = write_12h = 0 if writes == 0 else None
    elif isinstance(breakdown, dict):
        write_30m = _count(breakdown.get('ttl_30m_tokens'))
        write_12h = _count(breakdown.get('ttl_12h_tokens'))
        if write_30m is not None and write_12h is not None:
            if 'cache_write_tokens' not in details:
                writes = write_30m + write_12h
            elif write_30m + write_12h != writes:
                write_30m = write_12h = None
    else:
        write_30m = write_12h = None
    ordinary = input_tokens - cached - writes
    if ordinary < 0:
        return None
    if 'prompt_cache_hit_tokens' in usage and cached != _count(usage['prompt_cache_hit_tokens']):
        return None
    if 'prompt_cache_miss_tokens' in usage and ordinary != _count(usage['prompt_cache_miss_tokens']):
        return None
    output_details = usage.get('output_tokens_details', usage.get('completion_tokens_details')) or {}
    reasoning = _count(output_details.get('reasoning_tokens')) if isinstance(output_details, dict) else None
    total = _count(usage.get('total_tokens'))
    return {
        'input_tokens': input_tokens, 'output_tokens': output_tokens,
        'total_tokens': total if total is not None else input_tokens + output_tokens,
        'ordinary_input_tokens': ordinary, 'cached_read_tokens': cached,
        'cache_write_tokens': writes, 'cache_write_30m_tokens': write_30m,
        'cache_write_12h_tokens': write_12h, 'reasoning_tokens': reasoning,
        'cache_breakdown_known': write_30m is not None and write_12h is not None,
    }


@dataclass
class CacheStats:
    """In-memory totals for requests with an explicitly reported cache-read count."""

    request_count: int = 0
    known_usage: int = 0
    input_tokens: int = 0
    cached_read_tokens: int = 0
    cache_write_tokens: int = 0
    output_tokens: int = 0
    hit_requests: int = 0
    known_write_usage: int = 0

    def record(self, usage):
        self.request_count += 1
        summary = usage_summary(usage)
        if summary is None:
            return
        details = usage.get('input_tokens_details', usage.get('prompt_tokens_details')) or {}
        if 'cached_tokens' not in details and 'prompt_cache_hit_tokens' not in usage:
            return
        self.known_usage += 1
        self.input_tokens += summary['input_tokens']
        self.cached_read_tokens += summary['cached_read_tokens']
        self.output_tokens += summary['output_tokens']
        self.hit_requests += summary['cached_read_tokens'] > 0
        if ('cache_write_tokens' in details or
                (isinstance(details.get('cache_write_tokens_details'), dict) and summary['cache_breakdown_known'])):
            self.known_write_usage += 1
            self.cache_write_tokens += summary['cache_write_tokens']

    @property
    def token_hit_rate(self):
        if self.input_tokens:
            return self.cached_read_tokens / self.input_tokens
        return None


def format_cache_stats(stats: CacheStats) -> str:
    rate = stats.token_hit_rate
    coverage = f'{stats.known_usage}/{stats.request_count} 笔有缓存用量'
    if rate is None:
        return f'累计缓存读取占比暂无 · {coverage}'
    return f'累计缓存读取占比 {rate:.1%}（{stats.cached_read_tokens}/{stats.input_tokens} 输入 token）· {coverage}'


def estimate_request_cost(model, usage, service_tier='default', *, rates: TokenRates | None = None,
                          deepseek_auto=True, started_at=None, finished_at=None) -> CostEstimate | None:
    """Price a response in the provider's display currency, using its reported tier and usage."""
    preset = pricing_for_model(model)
    summary = usage_summary(usage)
    if (preset is None or summary is None or not summary['cache_breakdown_known']
            or not isinstance(service_tier, str)):
        return None

    manual = rates is not None
    if manual and not isinstance(rates, TokenRates):
        return None
    rates = rates if manual else preset.rates
    label = '手动单价' if manual else preset.pricing_label
    factor = 1.
    input_multiplier = output_multiplier = 1.

    if preset.off_peak_rates is not None:
        if service_tier not in ('default', 'standard') or summary['cache_write_tokens']:
            return None
        if deepseek_auto and not manual:
            period = deepseek_pricing_period(started_at, finished_at)
            if period == 'off_peak':
                rates = preset.off_peak_rates
                label = '公开空闲价'
            elif period is None:
                label = '公开高峰价（保守估算）'
        checked_rates = (rates.input, rates.cached_read, rates.output)
    else:
        factor = _OPENAI_TIERS.get(service_tier)
        if service_tier == 'ultrafast' and model.strip() in _ULTRAFAST_MODELS:
            factor = 6.
        if factor is None:
            return None
        if summary['input_tokens'] > 272_000:
            input_multiplier, output_multiplier = 2., 1.5
        checked_rates = rates

    try:
        if not all(type(rate) in (int, float) and math.isfinite(rate) and rate >= 0 for rate in checked_rates):
            return None
        input_cost = (summary['ordinary_input_tokens'] * rates.input
                      + summary['cached_read_tokens'] * rates.cached_read
                      + summary['cache_write_30m_tokens'] * (rates.cache_write_30m or 0.)
                      + summary['cache_write_12h_tokens'] * (rates.cache_write_12h or 0.))
        output_cost = summary['output_tokens'] * rates.output
        amount = (input_cost * input_multiplier + output_cost * output_multiplier) * factor / 1_000_000
    except (OverflowError, TypeError):
        return None
    if not math.isfinite(amount):
        return None
    return CostEstimate(amount, preset.currency, label, preset.checked_on)


def estimate_cost(model, usage, service_tier='default', *, rates: TokenRates | None = None):
    """Return the amount in the model's currency, or None for unpriceable usage."""
    estimate = estimate_request_cost(model, usage, service_tier, rates=rates, deepseek_auto=False)
    return estimate.amount if estimate else None
