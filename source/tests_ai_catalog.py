"""Curated model IDs, capabilities, and provider-specific budget estimates."""
import unittest

from ai_pricing import TokenRates
from ai_session import PROVIDERS, MODEL_OPTIONS, MODEL_CAPABILITIES, planned_cost
from ai_usage import CacheStats, estimate_cost, format_cache_stats


class AICatalogTests(unittest.TestCase):
    def test_two_provider_catalog_preserves_official_defaults_and_legacy_alias(self):
        self.assertEqual(PROVIDERS, [
            ('OpenAI', 'https://api.openai.com/v1', 'gpt-6.1-terra', 'responses'),
            ('DeepSeek', 'https://api.deepseek.com', 'deepseek-flash', 'chat')])
        expected = {0: ['gpt-6.1-terra', 'gpt-6.1-sol', 'gpt-6-astra', 'gpt-6-luna'],
                    1: ['deepseek-flash', 'deepseek-v4-flash', 'deepseek-v4-pro']}
        self.assertEqual({provider: [model for _, model in options]
                          for provider, options in MODEL_OPTIONS.items()}, expected)
        self.assertEqual(set(MODEL_CAPABILITIES), set(expected[0] + expected[1]))
        self.assertFalse(MODEL_CAPABILITIES['deepseek-v4-pro']['vision'])
        self.assertTrue(all(MODEL_CAPABILITIES[model]['vision'] for model in expected[0] + expected[1][:2]))
        for model in expected[0]:
            self.assertEqual(MODEL_CAPABILITIES[model]['reasoning_supported_none'],
                             model in ('gpt-6.1-terra', 'gpt-6-luna'))

    def test_all_openai_prices_distinguish_ordinary_read_and_both_write_ttls(self):
        usage = {'input_tokens': 1000, 'output_tokens': 50,
                 'input_tokens_details': {'cached_tokens': 200, 'cache_write_tokens': 700,
                  'cache_write_tokens_details': {'ttl_30m_tokens': 300, 'ttl_12h_tokens': 400}}}
        # 100 ordinary + 200 reads + 300 short writes + 400 long writes + 50 output.
        expected_usd = {'gpt-6.1-terra': .001735, 'gpt-6.1-sol': .003470,
                        'gpt-6-astra': .017450, 'gpt-6-luna': .0001745}
        for model, expected in expected_usd.items():
            with self.subTest(model=model):
                self.assertAlmostEqual(estimate_cost(model, usage), expected)
                self.assertAlmostEqual(estimate_cost(model, usage, 'flex'), expected / 2)
        self.assertAlmostEqual(estimate_cost('gpt-6.1-sol', usage, 'ultrafast'), .003470 * 6)
        self.assertAlmostEqual(estimate_cost('gpt-6-astra', usage, 'ultrafast'), .017450 * 6)
        self.assertIsNone(estimate_cost('gpt-6.1-terra', usage, 'ultrafast'))

    def test_all_openai_long_context_threshold_uses_full_request_rates(self):
        rates = {'gpt-6.1-terra': (1., 5.), 'gpt-6.1-sol': (2., 10.),
                 'gpt-6-astra': (10., 50.), 'gpt-6-luna': (.1, .5)}
        for model, (input_rate, output_rate) in rates.items():
            with self.subTest(model=model):
                self.assertAlmostEqual(estimate_cost(model, {'input_tokens': 272000, 'output_tokens': 100}),
                                       (272000 * input_rate + 100 * output_rate) / 1_000_000)
                self.assertAlmostEqual(estimate_cost(model, {'input_tokens': 272001, 'output_tokens': 100}),
                                       (272001 * input_rate * 2 + 100 * output_rate * 1.5) / 1_000_000)

    def test_pro_and_flash_estimates_use_distinct_peak_prices(self):
        usage = {'prompt_tokens': 1000, 'completion_tokens': 100, 'prompt_cache_hit_tokens': 200}
        self.assertAlmostEqual(estimate_cost('deepseek-v4-pro', usage), .00996)
        self.assertAlmostEqual(estimate_cost('deepseek-flash', usage), .002408)
        self.assertEqual(estimate_cost('deepseek-flash', usage), estimate_cost('deepseek-v4-flash', usage))
        self.assertIsNone(estimate_cost('deepseek-v4-pro', usage, 'flex'))

    def test_preflight_estimates_selected_model_with_new_cache_write_cost(self):
        messages = [{'role': 'user', 'content': 'Test'}]
        units = 548  # 512 overhead + 4 UTF-8 bytes + 32 per message.
        expected_rates = {'gpt-6.1-terra': (1.25, 5.), 'gpt-6.1-sol': (2.5, 10.),
                          'gpt-6-astra': (12.5, 50.), 'gpt-6-luna': (.125, .5),
                          'deepseek-flash': (2., 8.), 'deepseek-v4-flash': (2., 8.),
                          'deepseek-v4-pro': (9., 27.)}
        for model, (input_rate, output_rate) in expected_rates.items():
            with self.subTest(model=model):
                self.assertAlmostEqual(planned_cost(model, messages, 100),
                                       (units * input_rate + 100 * output_rate) / 1_000_000)
        manual = TokenRates(3., 1., 4., 5., 7.)
        self.assertAlmostEqual(planned_cost('gpt-6-astra', messages, 100, manual),
                               (units * 4. + 100 * 7.) / 1_000_000)
        self.assertIsNone(planned_cost('unknown', messages, 100))


class CacheStatsTests(unittest.TestCase):
    def test_weighted_reads_omit_unreported_usage_and_are_separate_from_cost(self):
        read = {'input_tokens': 1000, 'output_tokens': 50,
                'input_tokens_details': {'cached_tokens': 130, 'cache_write_tokens': 870,
                                         'cache_write_tokens_details': {'ttl_30m_tokens': 870, 'ttl_12h_tokens': 0}}}
        miss = {'input_tokens': 3000, 'output_tokens': 150,
                'input_tokens_details': {'cached_tokens': 0, 'cache_write_tokens': 0}}
        unreported = {'input_tokens': 9000, 'output_tokens': 60}
        cost = estimate_cost('gpt-6.1-terra', read)
        stats = CacheStats()
        self.assertIsNone(stats.token_hit_rate)
        self.assertIn('暂无', format_cache_stats(stats))
        for usage in (read, miss, unreported, None, {'input_tokens': -1, 'output_tokens': 50}):
            stats.record(usage)
        self.assertEqual((stats.request_count, stats.known_usage, stats.hit_requests, stats.known_write_usage),
                         (5, 2, 1, 2))
        self.assertEqual((stats.input_tokens, stats.cached_read_tokens, stats.cache_write_tokens, stats.output_tokens),
                         (4000, 130, 870, 200))
        self.assertAlmostEqual(stats.token_hit_rate, .0325)
        self.assertIn('130/4000', format_cache_stats(stats))
        self.assertIn('2/5 笔', format_cache_stats(stats))
        self.assertAlmostEqual(cost, .001344)
        self.assertEqual(estimate_cost('gpt-6.1-terra', read), cost)
        self.assertAlmostEqual(estimate_cost('gpt-6.1-terra', unreported), .0093)

    def test_deepseek_hit_and_explicit_miss_keep_write_availability_separate(self):
        stats = CacheStats()
        for hit in (125, 0):
            stats.record({'prompt_tokens': 500, 'completion_tokens': 10,
                          'prompt_cache_hit_tokens': hit, 'prompt_cache_miss_tokens': 500 - hit})
        stats.record({'prompt_tokens': 500, 'completion_tokens': 20,
                      'prompt_cache_hit_tokens': 125, 'prompt_cache_miss_tokens': 500})
        self.assertEqual((stats.request_count, stats.known_usage, stats.hit_requests), (3, 2, 1))
        self.assertEqual((stats.cache_write_tokens, stats.known_write_usage), (0, 0))
        self.assertAlmostEqual(stats.token_hit_rate, .125)


if __name__ == '__main__':
    unittest.main()
