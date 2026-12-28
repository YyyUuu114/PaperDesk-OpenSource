"""Offline catalog, Beijing periods, and native-currency cost estimates."""
from datetime import datetime, timedelta, timezone
import unittest

from ai_pricing import TokenRates, deepseek_pricing_period, pricing_for_model
from ai_session import planned_cost
from ai_usage import estimate_request_cost, usage_summary


def beijing_timestamp(value):
    return datetime.fromisoformat(value).replace(tzinfo=timezone(timedelta(hours=8))).timestamp()


class PricingTests(unittest.TestCase):
    def test_catalog_presets_carry_prices_currency_and_provenance(self):
        openai = {
            'gpt-6.1-terra': (1., .05, 1.25, 2.5, 5.),
            'gpt-6.1-sol': (2., .1, 2.5, 5., 10.),
            'gpt-6-astra': (10., 1., 12.5, 25., 50.),
            'gpt-6-luna': (.1, .01, .125, .25, .5),
        }
        for model, rates in openai.items():
            with self.subTest(model=model):
                preset = pricing_for_model(model)
                self.assertEqual((preset.currency, preset.rates), ('USD', rates))
                self.assertIsNone(preset.off_peak_rates)
                self.assertEqual(preset.checked_on, '2026-11-11')
                self.assertEqual(preset.source_url, 'https://developers.openai.com/api/docs/pricing')
        for model, peak, off_peak in (
            ('deepseek-flash', (2., .04, None, None, 8.), (1., .02, None, None, 4.)),
            ('deepseek-v4-pro', (9., .3, None, None, 27.), (4.5, .15, None, None, 13.5)),
        ):
            with self.subTest(model=model):
                preset = pricing_for_model(model)
                self.assertEqual((preset.currency, preset.rates, preset.off_peak_rates), ('CNY', peak, off_peak))
                self.assertEqual(preset.checked_on, '2026-11-11')
                self.assertEqual(preset.source_url, 'https://api-docs.deepseek.com/zh-cn/quick_start/pricing/')
        for alias in ('deepseek-v4-flash', 'deepseek-v4-flash-vision-exp'):
            self.assertEqual(pricing_for_model(alias), pricing_for_model('deepseek-flash'))
        self.assertIsNone(pricing_for_model('unknown'))

    def test_beijing_intervals_include_weekends_and_announced_holidays(self):
        cases = (
            ('2026-11-11T09:00:00', '2026-11-11T11:59:59', 'peak'),
            ('2026-11-11T12:00:00', '2026-11-11T13:59:59', 'off_peak'),
            ('2026-11-11T14:00:00', '2026-11-11T17:59:59', 'peak'),
            ('2026-11-11T18:00:00', '2026-11-12T08:59:59', 'off_peak'),
            ('2026-02-14T10:00:00', '2026-02-14T10:00:30', 'off_peak'),  # Make-up Saturday.
            ('2026-02-16T10:00:00', '2026-02-16T10:00:30', 'off_peak'),
            ('2027-06-09T10:00:00', '2027-06-09T10:00:30', 'off_peak'),
            ('2027-06-10T10:00:00', '2027-06-10T10:00:30', 'peak'),
            ('2026-12-31T23:59:45', '2027-01-01T00:00:10', 'off_peak'),
        )
        for start, finish, period in cases:
            with self.subTest(start=start, finish=finish):
                self.assertEqual(deepseek_pricing_period(beijing_timestamp(start), beijing_timestamp(finish)), period)

    def test_rate_boundary_and_unknown_calendar_use_conservative_peak(self):
        usage = {'prompt_tokens': 1000, 'completion_tokens': 100, 'prompt_cache_hit_tokens': 200,
                 'prompt_cache_miss_tokens': 800}
        cases = (
            ('2026-11-11T11:59:59', '2026-11-11T12:00:00'),
            ('2026-11-11T11:00:00', '2026-11-11T14:30:00'),  # Endpoints both peak, with a break between them.
            ('2026-11-11T17:59:59', '2026-11-11T18:00:01'),
            ('2028-02-05T10:00:00', '2028-02-05T10:00:30'),
            ('2027-12-31T23:59:59', '2028-01-01T00:00:00'),
        )
        for start, finish in cases:
            with self.subTest(start=start, finish=finish):
                estimate = estimate_request_cost('deepseek-flash', usage, started_at=beijing_timestamp(start),
                                                 finished_at=beijing_timestamp(finish))
                self.assertAlmostEqual(estimate.amount, .002408)
                self.assertEqual(estimate.currency, 'CNY')
                self.assertIn('保守', estimate.pricing_label)
        for start, finish in ((None, None), (float('nan'), 0), (2, 1), (True, 1), (10**1000, 10**1000)):
            with self.subTest(start=start, finish=finish):
                self.assertIsNone(deepseek_pricing_period(start, finish))

    def test_deepseek_estimate_uses_auto_period_but_budget_remains_peak(self):
        usage = {'prompt_tokens': 1000, 'completion_tokens': 100, 'prompt_cache_hit_tokens': 200,
                 'prompt_cache_miss_tokens': 800}
        start = beijing_timestamp('2026-11-11T12:00:00')
        finish = start + 20
        for model, peak in (('deepseek-flash', .002408), ('deepseek-v4-pro', .00996)):
            with self.subTest(model=model):
                auto = estimate_request_cost(model, usage, started_at=start, finished_at=finish)
                self.assertAlmostEqual(auto.amount, peak / 2)
                self.assertEqual(auto.currency, 'CNY')
                self.assertIn('空闲', auto.pricing_label)
                peak_only = estimate_request_cost(model, usage, deepseek_auto=False, started_at=start, finished_at=finish)
                self.assertAlmostEqual(peak_only.amount, peak)
                self.assertEqual(peak_only.pricing_label, '公开高峰价')
                in_peak = estimate_request_cost(model, usage, started_at=start - 3600, finished_at=finish - 3600)
                self.assertEqual(in_peak, peak_only)
        self.assertAlmostEqual(planned_cost('deepseek-flash', [{'role': 'user', 'content': 'Test'}], 100), .001896)

    def test_manual_rates_keep_native_currency_and_openai_service_multipliers(self):
        usage = {'input_tokens': 300_000, 'output_tokens': 100,
                 'input_tokens_details': {'cached_tokens': 50_000, 'cache_write_tokens': 150_000,
                                          'cache_write_tokens_details': {'ttl_30m_tokens': 50_000,
                                                                         'ttl_12h_tokens': 100_000}}}
        manual = TokenRates(3., 1., 4., 5., 7.)
        estimate = estimate_request_cost('gpt-6-astra', usage, 'priority', rates=manual)
        expected_input = (100_000 * 3 + 50_000 + 50_000 * 4 + 100_000 * 5) * 2
        self.assertAlmostEqual(estimate.amount, (expected_input + 100 * 7 * 1.5) * 2 / 1_000_000)
        self.assertEqual((estimate.currency, estimate.pricing_label), ('USD', '手动单价'))
        start = beijing_timestamp('2026-11-11T12:00:00')
        deepseek = estimate_request_cost('deepseek-flash', {'prompt_tokens': 1000, 'completion_tokens': 100},
                                         rates=TokenRates(3., 1., None, None, 7.), started_at=start, finished_at=start)
        self.assertAlmostEqual(deepseek.amount, .0037)
        self.assertEqual((deepseek.currency, deepseek.pricing_label), ('CNY', '手动单价'))

    def test_inconsistent_usage_and_unrecognized_tiers_remain_unknown(self):
        usage = {'prompt_tokens': 1000, 'completion_tokens': 100, 'prompt_cache_hit_tokens': 200}
        contradictory = ({**usage, 'prompt_cache_miss_tokens': 801},
                         {**usage, 'prompt_tokens_details': {'cached_tokens': 201}},
                         {**usage, 'prompt_tokens_details': []})
        for invalid in contradictory:
            self.assertIsNone(usage_summary(invalid))
            self.assertIsNone(estimate_request_cost('deepseek-flash', invalid))
        self.assertIsNone(estimate_request_cost('gpt-6.1-terra', usage, 'scale'))
        self.assertIsNone(estimate_request_cost('gpt-6.1-terra', usage, 'ultrafast'))
        self.assertIsNone(estimate_request_cost('gpt-6.1-terra', usage, {}))

    def test_invalid_manual_rates_fail_and_explicit_zero_is_valid(self):
        usage = {'input_tokens': 1000, 'output_tokens': 100}
        for invalid in (TokenRates(-1., 0., 0., 0., 0.), TokenRates(0., 0., float('inf'), 0., 0.),
                        TokenRates(0., False, 0., 0., 0.), TokenRates(0., 0., None, 0., 0.)):
            self.assertIsNone(estimate_request_cost('gpt-6.1-terra', usage, rates=invalid))
        zero = TokenRates(0., 0., 0., 0., 0.)
        result = estimate_request_cost('gpt-6.1-terra', usage, rates=zero)
        self.assertEqual(result.amount, 0.)
        self.assertEqual(planned_cost('gpt-6.1-terra', [], 100, rates=zero), 0.)


if __name__ == '__main__':
    unittest.main()
