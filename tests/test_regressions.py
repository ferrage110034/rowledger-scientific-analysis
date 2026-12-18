"""Regression tests for defects found by running real datasets end to end.

Each test pins a bug that actually produced a wrong or empty result on a real
input file, so it cannot silently come back:

  * a small table with a low-cardinality non-numeric column lost its group column
    (the old `len(rows)//3` threshold excluded it), so per-group summaries were
    empty -- seen on a 7-row Chinese-headed CSV;
  * `viz._bar_ctx` passed categorical_summary's {value,count,rows} straight to
    the figure scene, which reads `label`, so every bar chart raised KeyError --
    the whole run dropped to `partial`;
  * a case naming a group column that looked numeric must still become the
    grouping field, not a measured quantity.
"""
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

import viz  # noqa: E402


class TestBarContextNormalisation(unittest.TestCase):
    """viz._bar_ctx must accept the {value,count} shape categorical_summary emits."""

    def test_value_key_becomes_label(self):
        ctx = viz._bar_ctx([], 'group', [{'value': 'A', 'count': 3, 'rows': [1, 2, 3]},
                                         {'value': 'B', 'count': 2, 'rows': [4, 5]}])
        self.assertEqual([lv['label'] for lv in ctx['levels']], ['A', 'B'])
        self.assertEqual([lv['count'] for lv in ctx['levels']], [3, 2])

    def test_label_key_passes_through(self):
        ctx = viz._bar_ctx([], 'g', [{'label': 'A', 'count': 1}])
        self.assertEqual(ctx['levels'][0]['label'], 'A')

    def test_bar_figure_builds(self):
        import figures
        tmp = Path(tempfile.mkdtemp(prefix='ledger-bar-'))
        ctx = viz._bar_ctx([], 'group', [{'value': 'A', 'count': 3},
                                         {'value': 'B', 'count': 2}])
        man = figures.build_figure('bar', ctx, tmp / 'b.svg', tmp / 'b.png',
                                   dpi=300, width_in=3.5)
        self.assertEqual(man['kind'], 'bar')
        self.assertEqual(man['categories'], 2)
        self.assertTrue((tmp / 'b.svg').exists())
        self.assertTrue((tmp / 'b.png').exists())


class TestAutoPlanGroupDetection(unittest.TestCase):
    """A case-named group column must survive auto-planning on small tables."""

    def _write(self, text):
        tmp = Path(tempfile.mkdtemp(prefix='ledger-plan-'))
        path = tmp / 'data.csv'
        path.write_text(text, encoding='utf-8')
        return tmp, path

    def test_small_table_keeps_non_numeric_group_column(self):
        import run_case
        tmp, path = self._write('批次,温度,读数\nA,20.1,1.2\nA,20.0,1.3\nB,25.4,NA\n'
                                'B,25.5,2.1\nC,30.2,3.3\nC,30.3,3.4\nC,30.3,3.4\n')
        plan = run_case._auto_plan({'case_id': 'x', 'group': '批次'}, path, tmp)
        self.assertEqual(plan['group'], '批次')
        self.assertIn('批次', plan['categorical'])
        self.assertIn('温度', plan['numeric'])
        self.assertNotIn('批次', plan['numeric'])

    def test_named_integer_label_column_is_group(self):
        import run_case
        tmp, path = self._write('site,value\n1,10\n1,11\n2,20\n2,21\n3,30\n3,31\n')
        plan = run_case._auto_plan({'case_id': 'y', 'group': 'site'}, path, tmp)
        self.assertEqual(plan['group'], 'site')
        self.assertNotIn('site', plan['numeric'])


if __name__ == '__main__':
    unittest.main()