import unittest

from reef.properties import CachedRefrigerantBackend, IdealR290Backend, per_solve_cached_backend


class CountingIdealBackend(IdealR290Backend):
    def __init__(self):
        self.state_pt_calls = 0

    def state_pt(self, pressure_pa, temperature_k):
        self.state_pt_calls += 1
        return super().state_pt(pressure_pa, temperature_k)


class PropertyCacheTests(unittest.TestCase):
    def test_reuses_identical_deterministic_query_within_cache(self):
        base = CountingIdealBackend()
        cached = CachedRefrigerantBackend(base)
        first = cached.state_pt(500_000.0, 290.0)
        second = cached.state_pt(500_000.0, 290.0)
        self.assertIs(first, second)
        self.assertEqual(base.state_pt_calls, 1)

        cached.state_pt(500_000.0, 291.0)
        self.assertEqual(base.state_pt_calls, 2)

    def test_each_solve_cache_is_fresh_even_when_given_cached_backend(self):
        base = CountingIdealBackend()
        first_cache = per_solve_cached_backend(base)
        first_cache.state_pt(500_000.0, 290.0)
        second_cache = per_solve_cached_backend(first_cache)
        second_cache.state_pt(500_000.0, 290.0)
        self.assertIsNot(first_cache, second_cache)
        self.assertEqual(base.state_pt_calls, 2)


if __name__ == "__main__":
    unittest.main()
