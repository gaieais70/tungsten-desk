"""Regression tests for data faults that have reached the models before.

Run:  python -m unittest discover tests
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
from build_observations import clean_sentences
from futures import compare, month_average
from harvest_market import repair_splits


class Splits(unittest.TestCase):
    def test_unapplied_consolidation_is_applied(self):
        rows = [('2025-08-12', 0.025), ('2025-08-13', 0.025), ('2025-08-14', 2.5), ('2025-08-25', 2.4)]
        self.assertEqual([c for _, c in repair_splits(rows, [('2025-08-25', 1, 100)])], [2.5, 2.5, 2.5, 2.4])

    def test_duplicate_split_is_undone_once(self):
        rows = [('2025-07-03', 7.29), ('2025-07-07', 8.13), ('2025-07-08', 5.27)]
        fixed = repair_splits(rows, [('2025-07-07', 2, 3), ('2025-07-08', 2, 3)])
        self.assertEqual([c for _, c in fixed], [4.86, 5.42, 5.27])

    def test_correctly_adjusted_history_is_untouched(self):
        rows = [('2025-07-03', 5.0), ('2025-07-07', 5.1), ('2025-07-08', 5.2)]
        self.assertEqual(repair_splits(rows, [('2025-07-07', 1, 10)]), rows)


class Sentences(unittest.TestCase):
    def test_non_quotes_are_dropped(self):
        for s in ('Market attention is focused on key psychological thresholds: RMB 400,000/standard ton for tungsten '
                  'concentrate and RMB 600,000/ton for APT.',
                  'After mid-October, when tungsten prices touched their yearly low and the price of 65% wolframite '
                  'concentrate fell below RMB 300,000/standard ton, producers bought APT.',
                  'In the tungsten powder market, price expectations have reached as high as RMB 900,000/ton.'):
            self.assertNotIn('RMB', clean_sentences(s))

    def test_quote_beside_a_psychological_price_is_kept(self):
        out = clean_sentences('The price of 65% wolframite concentrate was RMB 173,000/ton, and the psychological price '
                              'of some suppliers reached 175,000/ton, but it was difficult to complete a transaction.')
        self.assertIn('173,000', out)
        self.assertNotIn('175,000', out)


class Futures(unittest.TestCase):
    def test_month_average_needs_full_coverage(self):
        line = [['2027-01-01', 100.0], ['2027-03-02', 160.0]]
        self.assertAlmostEqual(month_average(line, '2027-02'), 144.5)
        self.assertIsNone(month_average(line, '2027-03'))

    def test_trade_is_judged_on_the_forecast_published_before_it(self):
        def h(published, forecast):
            return {'published': published, 'contract': '2027-03', 'forecast': forecast, 'lo': 80, 'hi': 105}
        trade = {'trade_date': '2026-12-06', 'contract': '2027-03', 'price': '100', 'lots': '2', 'source': '', 'url': ''}
        obs = [{'date': '2026-12-22', 'stream': 'apt_eu_usd_mtu', 'low': '1', 'high': '1'}]
        row = compare([trade], [h('2026-10-28', 70), h('2026-11-20', 90), h('2026-12-06', 100)], obs)[0]
        self.assertEqual((row['at_trade']['forecast'], row['latest']['forecast']), (90, 100))
        self.assertEqual(row['at_trade']['error_pct'], -10.0)
        self.assertIsNone(row['month_avg_spot'])


if __name__ == '__main__':
    unittest.main()
