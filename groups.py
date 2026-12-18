"""Group-level descriptive ledger + group-comparison summary.

The core promise of a "multistep scientific data analysis" Skill is that every
number a report states can be traced back to the rows and the rule that produced
it. The per-scope rows in stats.json already carry that; this module adds the two
things a lab-meeting reader actually asks for on top of them:

* ``group_descriptives`` -- for one field, every group level with n, missing,
  mean, SD, min, Q1, median, Q3, max, the exact row ids, and the SD source.
* ``group_differences`` -- for one field, the omnibus test plus each pairwise
  comparison (Welch t / Mann-Whitney, Holm-adjusted) with its p-value, so the
  sentence "A differs from B" has an identifier behind it.

Nothing here computes a number that is not already derivable from ``clean.csv``;
it only reshapes and labels the quantities computed by analysis/inference.
"""
from collections import defaultdict

# Every descriptive stat in a group block: (key, source artifact, formula/note)
DESCRIPTIVE_SOURCES = {
    'n': 'count of rows with a finite value in this scope (analysis.describe)',
    'missing': 'rows where the value is None or an explicit missing token (sources.project)',
    'mean': 'arithmetic mean of the valid values (statistics.fmean)',
    'sd': 'sample standard deviation (n-1 denominator); None when n<2',
    'median': '50th percentile, linear interpolation (analysis.describe q(.5))',
    'min': 'minimum valid value',
    'q1': '25th percentile, linear interpolation',
    'q3': '75th percentile, linear interpolation',
    'max': 'maximum valid value',
}


def _round(value, digits=6):
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, float):
        return round(value, digits)
    return value


def _group_rows(rows, group_field, field):
    out = defaultdict(list)
    missing = defaultdict(int)
    total = 0
    for row in rows:
        label = str(row.get(group_field)) if row.get(group_field) is not None else '(missing)'
        value = row.get(field)
        if value is None:
            missing[label] += 1
            continue
        total += 1
        out[label].append(row)
    return out, total, missing


def group_descriptives(rows, field, by):
    """Per-group descriptive stats for ``field`` split by ``by``.

    Recomputes from the clean rows (not from the already-flattened summaries list)
    so the strand can be verified independently. Also returns the pooled row with
    ``scope='all'`` and a ``labels`` map for downstream use.
    """
    from analysis import describe  # local import avoids a cycle at module load

    grouped, n_valid, missing = _group_rows(rows, by, field)
    groups = []
    for label in sorted(grouped):
        records = grouped[label]
        desc = describe([r[field] for r in records])
        groups.append({
            'label': label,
            'n': desc['n'],
            'missing': missing.get(label, 0),
            'mean': _round(desc['mean']),
            'sd': _round(desc['sd']),
            'median': _round(desc['median']),
            'min': _round(desc['min']),
            'q1': _round(desc['q1']),
            'q3': _round(desc['q3']),
            'max': _round(desc['max']),
            'rows': [r['_row'] for r in records],
        })
    pooled = describe([r[field] for r in rows if r.get(field) is not None])
    return {
        'field': field,
        'by': by,
        'groups': groups,
        'n_groups': len(groups),
        'total_valid': n_valid,
        'overall': {
            'label': 'All',
            'n': pooled['n'],
            'missing': pooled['missing'],
            'mean': _round(pooled['mean']),
            'sd': _round(pooled['sd']),
            'median': _round(pooled['median']),
            'min': _round(pooled['min']),
            'q1': _round(pooled['q1']),
            'q3': _round(pooled['q3']),
            'max': _round(pooled['max']),
        },
        'sd_source': 'sample SD (n-1), recomputed from clean.csv rows listed in rows[]',
        'definition': DESCRIPTIVE_SOURCES,
    }


def group_differences(rows, field, by, analysis_tests=None):
    """Omnibus + pairwise comparison summary for ``field`` by ``by``.

    ``analysis_tests`` is the list computed by run.compute; the matching test id is
    attached so the summary points at the authoritative record instead of copying.
    When no such test exists the omnibus test is run here with method='auto' so the
    summary is still honest (and records that it was added on this path).
    """
    from inference import group_test, pairwise_tests  # local import

    match = None
    for test in analysis_tests or []:
        if test.get('field') == field and test.get('by') == by and 'error' not in test:
            match = test
            break
    added_here = False
    if match is None:
        try:
            match = group_test(rows, field, by, 'auto')
            added_here = True
        except ValueError:
            # fewer than two groups with valid data -- no omnibus test exists to run
            return {'field': field, 'by': by, 'test_id': None, 'method': None,
                    'requested_method': None, 'method_selection': None,
                    'p_value': None, 'effect_size': None, 'effect_value': None,
                    'df': None, 'df2': None, 'statistic': None,
                    'pairwise': [], 'pairwise_correction': None, 'num_groups': None,
                    'highest_mean_group': None, 'lowest_mean_group': None,
                    'significant_at_0_05': False, 'added_from_auto': False,
                    'note': 'Fewer than two groups with valid observations; no group test possible.'}
    pairwise = match.get('pairwise')
    if not pairwise:
        try:
            pairwise = pairwise_tests(rows, field, by, correction='holm')
        except Exception:
            pairwise = []
    pairs = []
    for pair in pairwise or []:
        pairs.append({
            'a': pair.get('a'),
            'b': pair.get('b'),
            'method': pair.get('method'),
            'statistic': _round(pair.get('statistic')),
            'p_value': _round(pair.get('p_value')),
            'p_raw': _round(pair.get('p_raw', pair.get('p_value'))),
            'p_adjusted': _round(pair.get('p_adjusted', pair.get('p_value'))),
            'n_a': pair.get('n_a'),
            'n_b': pair.get('n_b'),
        })

    def _best(groups):
        valid = [g for g in groups or [] if g.get('mean') is not None]
        if not valid:
            return None, None
        hi = max(valid, key=lambda g: g['mean'])
        lo = min(valid, key=lambda g: g['mean'])
        return hi['group'], lo['group']

    hi, lo = _best(match.get('groups'))
    return {
        'field': field,
        'by': by,
        'test_id': None if added_here else match.get('id'),
        'method': match.get('method'),
        'requested_method': match.get('requested_method'),
        'method_selection': match.get('method_selection'),
        'p_value': _round(match.get('p_value')),
        'effect_size': match.get('effect_size'),
        'effect_value': _round(match.get('effect_value')),
        'df': match.get('df') if match.get('df') is not None else match.get('df1'),
        'df2': match.get('df2'),
        'statistic': _round(match.get('t_statistic', match.get('f_statistic',
                                                               match.get('h_statistic')))),
        'pairwise': pairs,
        'pairwise_correction': 'holm' if pairs else None,
        'num_groups': len(match.get('groups') or []),
        'highest_mean_group': hi,
        'lowest_mean_group': lo,
        'significant_at_0_05': (match.get('p_value') is not None
                                 and match.get('p_value') < 0.05),
        'added_from_auto': added_here,
        'note': ('Omnibus test from tests.json when available; pairwise p-values are '
                 'Holm-adjusted across the pairs. Significance is a statement about this '
                 'sample and design, not proof of causation.'),
    }


def build_groups(rows, numeric, group, analysis_tests=None, units=None):
    """Build the group-level ledger for every numeric field under ``group``."""
    if not group:
        return {'group_field': None, 'descriptives': [], 'differences': [],
                'note': 'No group field in plan; group-level summaries not produced.'}
    units = units or {}
    descriptives = []
    differences = []
    for field in numeric:
        block = group_descriptives(rows, field, group)
        block['unit'] = units.get(field, '')
        descriptives.append(block)
        diff = group_differences(rows, field, group, analysis_tests)
        diff['unit'] = units.get(field, '')
        differences.append(diff)
    return {'group_field': group, 'descriptives': descriptives,
            'differences': differences}
