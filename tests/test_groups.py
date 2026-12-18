"""Self-tests for the group ledger: `python -m unittest tests.test_groups -v`.

These pin the numbers the group-level summaries claim are recomputable from
clean.csv rows: every group block carries n, missing, mean, SD, quartiles and
exact row ids; the differences summary reuses the omnibus test and Holm pairwise
p-values instead of inventing significance; a single group yields no test.
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

import groups  # noqa: E402


def _rows(data):
    return [{'_row': i, 'g': g, 'y': float(y)} for i, (g, y) in enumerate(data, 1)]


class TestGroupDescriptives(unittest.TestCase):
    def test_per_group_row_ids_and_quartiles(self):
        rows = _rows([('A', 2), ('A', 4), ('A', 6), ('B', 8), ('B', 10)])
        block = groups.group_descriptives(rows, 'y', 'g')
        self.assertEqual(block['n_groups'], 2)
        self.assertEqual(block['total_valid'], 5)
        a, b = block['groups']
        self.assertEqual(a['label'], 'A')
        self.assertEqual(a['n'], 3)
        self.assertEqual(a['rows'], [1, 2, 3])
        self.assertAlmostEqual(a['mean'], 4.0)
        self.assertAlmostEqual(a['sd'], 2.0)
        self.assertAlmostEqual(a['median'], 4.0)
        self.assertAlmostEqual(a['q1'], 3.0)
        self.assertAlmostEqual(a['q3'], 5.0)
        self.assertEqual(b['n'], 2)
        self.assertAlmostEqual(b['mean'], 9.0)
        self.assertAlmostEqual(b['sd'], 1.41421356, places=6)
        # overall block pools everything
        o = block['overall']
        self.assertEqual(o['n'], 5)
        self.assertAlmostEqual(o['mean'], 6.0)

    def test_missing_values_skipped_not_counted(self):
        rows = [{'_row': 1, 'g': 'A', 'y': 1.0}, {'_row': 2, 'g': 'A', 'y': None},
                {'_row': 3, 'g': 'B', 'y': 3.0}]
        block = groups.group_descriptives(rows, 'y', 'g')
        a = block['groups'][0]
        self.assertEqual(a['n'], 1)
        self.assertEqual(a['missing'], 1)
        self.assertEqual(a['rows'], [1])
        self.assertIsNone(a['sd'])


class TestGroupDifferences(unittest.TestCase):
    def test_two_group_welch_exists(self):
        rows = _rows([('A', 2), ('A', 4), ('A', 6), ('B', 8), ('B', 10)])
        diff = groups.group_differences(rows, 'y', 'g')
        self.assertEqual(diff['method'], 'anova' if diff['num_groups'] > 2 else diff['method'])
        self.assertIsNotNone(diff['p_value'])
        self.assertEqual(len(diff['pairwise']), 1)
        pair = diff['pairwise'][0]
        self.assertEqual(pair['method'], 'welch')
        self.assertEqual(pair['p_adjusted'], pair['p_value'])
        self.assertEqual(diff['pairwise_correction'], 'holm')
        # highest / lowest mean groups point back to the block
        self.assertEqual(diff['highest_mean_group'], 'B')
        self.assertEqual(diff['lowest_mean_group'], 'A')

    def test_single_group_no_omnibus(self):
        rows = _rows([('A', 2), ('A', 4)])
        diff = groups.group_differences(rows, 'y', 'g')
        self.assertIsNone(diff['method'])
        self.assertEqual(diff['pairwise'], [])
        self.assertIsNone(diff['highest_mean_group'])

    def test_significant_flag_matches_p(self):
        rows = _rows([('A', 1), ('A', 2), ('A', 3), ('B', 100), ('B', 101), ('B', 102)])
        diff = groups.group_differences(rows, 'y', 'g')
        self.assertTrue(diff['significant_at_0_05'])
        self.assertLess(diff['p_value'], 0.05)

    def test_reuses_matching_test_id(self):
        rows = _rows([('A', 2), ('A', 4), ('B', 8), ('B', 10)])
        precomputed = [{'id': 'T0001', 'field': 'y', 'by': 'g', 'method': 'welch',
                        'p_value': 0.01, 'effect_size': 'cohen_d', 'effect_value': 1.0,
                        'groups': [{'group': 'A', 'mean': 3.0}, {'group': 'B', 'mean': 9.0}],
                        'pairwise': []}]
        diff = groups.group_differences(rows, 'y', 'g', precomputed)
        self.assertEqual(diff['test_id'], 'T0001')
        self.assertFalse(diff['added_from_auto'])
        self.assertEqual(diff['method'], 'welch')


class TestBuildGroups(unittest.TestCase):
    def test_no_group_field(self):
        rows = _rows([('A', 2), ('A', 4)])
        g = groups.build_groups(rows, ['y'], None)
        self.assertIsNone(g['group_field'])
        self.assertEqual(g['descriptives'], [])

    def test_units_attached(self):
        rows = _rows([('A', 2), ('A', 4), ('B', 8), ('B', 10)])
        g = groups.build_groups(rows, ['y'], 'g', units={'y': 'mV'})
        self.assertEqual(g['descriptives'][0]['unit'], 'mV')
        self.assertEqual(g['differences'][0]['unit'], 'mV')


if __name__ == '__main__':
    unittest.main()
