from collections import Counter
from html import escape
from xml.etree import ElementTree as ET


def fmt(v):
    return 'NA' if v is None else format(v, '.6g')


def pfmt(v):
    if v is None:
        return 'NA'
    if float(v) == 0.0:
        return '<1e-300'
    return fmt(v)


def cell(v):
    text = 'NA' if v is None else str(v)
    return escape(text).replace('|', '&#124;').replace('\n', ' ')


def label(s):
    if s['scope'] == 'all':
        return 'All'
    return 'Group: ' + ('(missing)' if s['group'] is None else str(s['group']))


def _canvas(path, width, height, title, subtitle):
    root = ET.Element('svg', xmlns='http://www.w3.org/2000/svg', width=str(width),
                      height=str(height), viewBox=f'0 0 {width} {height}',
                      style='font:14px sans-serif;fill:#152c38')
    def draw(tag, **attrs):
        return ET.SubElement(root, tag, {k.replace('_', '-'): str(v)
                                         for k, v in attrs.items()})
    draw('rect', width=width, height=height, fill='white')
    draw('text', x=16, y=25, font_weight='bold').text = title
    draw('text', x=16, y=49).text = subtitle
    return root, draw


def chart(path, records):
    """Distribution interval chart: full range, middle 50%, median, mean."""
    low = min(s['min'] for s in records if s['n'])
    high = max(s['max'] for s in records if s['n'])
    if low == high:
        low, high = low - 1, high + 1
    left = max(215, max(len(label(s)) for s in records) * 16 + 95)
    w, h = left + 690, 135 + 44 * len(records)
    def x(v):
        return left + (v - low) / (high - low) * 630
    s = records[0]
    root, draw = _canvas(path, w, h, s['field'] + '  ' + s['unit'],
                         'Range: min to max | Teal: Q1 to Q3 | Tick: median | Red: mean | Not a CI')
    for i in range(6):
        tick = low + (high - low) * i / 5
        draw('line', x1=x(tick), x2=x(tick), y1=85, y2=h - 22, stroke='#dae1e4')
        draw('text', x=x(tick), y=77, text_anchor='middle').text = fmt(tick)
    for i, s in enumerate(records):
        y = 110 + i * 44
        draw('text', x=16, y=y + 5).text = f"{label(s)}  n={s['n']}"
        if not s['n']:
            continue
        draw('line', x1=x(s['min']), x2=x(s['max']), y1=y, y2=y,
             stroke='#415666', stroke_width=2)
        draw('line', x1=x(s['q1']), x2=x(s['q3']), y1=y, y2=y,
             stroke='#41ac99', stroke_width=12)
        draw('line', x1=x(s['median']), x2=x(s['median']), y1=y - 11, y2=y + 11,
             stroke='#142331', stroke_width=3)
        draw('circle', id=s['id'], cx=x(s['mean']), cy=y, r=5,
             stroke='white', fill='#b32b21')
    ET.ElementTree(root).write(path, encoding='utf-8', xml_declaration=True)
    if len(ET.parse(path).findall('.//{*}circle')) != sum(bool(s['n']) for s in records):
        raise ValueError('SVG coverage mismatch')


def scatter_chart(path, rows, x_field, y_field, group=None, trend=False):
    data = [r for r in rows if r[x_field] is not None and r[y_field] is not None]
    if not data:
        raise ValueError('Scatter chart has no complete pairs')
    xs, ys = [r[x_field] for r in data], [r[y_field] for r in data]
    xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
    if xmin == xmax:
        xmin, xmax = xmin - 1, xmax + 1
    if ymin == ymax:
        ymin, ymax = ymin - 1, ymax + 1
    w, h, left, right, top, bottom = 780, 490, 78, 170 if group else 30, 65, 62
    root, draw = _canvas(path, w, h, f'{y_field} vs {x_field}',
                         f'n={len(data)} complete pairs' + (' | OLS trend shown' if trend else ''))
    def sx(v):
        return left + (v - xmin) / (xmax - xmin) * (w - left - right)
    def sy(v):
        return top + (ymax - v) / (ymax - ymin) * (h - top - bottom)
    for i in range(6):
        tx = xmin + (xmax - xmin) * i / 5
        ty = ymin + (ymax - ymin) * i / 5
        draw('line', x1=sx(tx), x2=sx(tx), y1=top, y2=h - bottom, stroke='#e1e6e9')
        draw('line', x1=left, x2=w - right, y1=sy(ty), y2=sy(ty), stroke='#e1e6e9')
        draw('text', x=sx(tx), y=h - bottom + 22, text_anchor='middle').text = fmt(tx)
        draw('text', x=left - 9, y=sy(ty) + 5, text_anchor='end').text = fmt(ty)
    draw('line', x1=left, x2=w - right, y1=h - bottom, y2=h - bottom, stroke='#334958')
    draw('line', x1=left, x2=left, y1=top, y2=h - bottom, stroke='#334958')
    draw('text', x=left + (w - left - right) / 2, y=h - 17, text_anchor='middle').text = x_field
    draw('text', x=16, y=top + (h - top - bottom) / 2, transform=f'rotate(-90 16 {top + (h - top - bottom) / 2})', text_anchor='middle').text = y_field
    palette = ['#1f78b4', '#33a02c', '#e31a1c', '#ff7f00', '#6a3d9a', '#b15928', '#a6cee3', '#b2df8a']
    groups = sorted({('(missing)' if r[group] is None else str(r[group])) for r in data}) if group else []
    colors = {g: palette[i % len(palette)] for i, g in enumerate(groups)}
    for r in data:
        color = colors['(missing)' if r[group] is None else str(r[group])] if group else '#1f78b4'
        draw('circle', cx=sx(r[x_field]), cy=sy(r[y_field]), r=4,
             fill=color, fill_opacity='0.75', stroke='none')
    if group:
        for i, g in enumerate(groups):
            yy = top + 8 + i * 22
            draw('rect', x=w - right + 16, y=yy, width=11, height=11, fill=colors[g])
            draw('text', x=w - right + 32, y=yy + 11).text = g[:16]
    if trend:
        from inference import run_ols
        try:
            model = run_ols([{**r, '_row': i} for i, r in enumerate(data)],
                            {'y': y_field, 'predictors': [x_field]}, [x_field, y_field])
            b0, b1 = model['coefficients'][0]['estimate'], model['coefficients'][1]['estimate']
            draw('line', x1=sx(xmin), y1=sy(b0 + b1 * xmin),
                 x2=sx(xmax), y2=sy(b0 + b1 * xmax), stroke='#b32b21', stroke_width=2)
            draw('text', x=w - right - 6, y=top + 15, text_anchor='end',
                 fill='#b32b21').text = f'y = {fmt(b0)} + {fmt(b1)} x; R2={fmt(model["r_squared"])}'
        except (ValueError, KeyError):
            draw('text', x=w - right - 6, y=top + 15, text_anchor='end',
                 fill='#b32b21').text = 'Trend unavailable (collinear or too few rows)'
    ET.ElementTree(root).write(path, encoding='utf-8', xml_declaration=True)


def bar_chart(path, summary):
    levels = summary['levels']
    w, h = 800, max(150, 110 + 32 * len(levels))
    root, draw = _canvas(path, w, h, 'Frequency: ' + summary['field'],
                         f'n={summary["n"]} | distinct={summary["distinct"]} | missing level shown as (missing)')
    left, right, top, bottom = 190, 25, 68, 35
    highest = max([v['count'] for v in levels] or [1])
    for i, level in enumerate(levels):
        y = top + i * 32
        width = (w - left - right) * level['count'] / highest if highest else 0
        draw('text', x=left - 8, y=y + 17, text_anchor='end').text = level['value'][:22]
        draw('rect', x=left, y=y + 4, width=width, height=21, fill='#41ac99')
        draw('text', x=left + width + 5, y=y + 19).text = str(level['count'])
    draw('line', x1=left, x2=left, y1=top - 5, y2=h - bottom, stroke='#334958')
    ET.ElementTree(root).write(path, encoding='utf-8', xml_declaration=True)


def data_dictionary(rows, cfg, source_meta=None):
    """A field dictionary every reader can check the columns against."""
    units = cfg.get('units', {}) or {}
    numeric = list(cfg.get('numeric', []))
    categorical = list(cfg.get('categorical', []))
    text = ['', '## 数据字典', '',
            f"数据来源：`{escape(str((source_meta or {}).get('path', cfg.get('source', {}).get('path', 'NA'))))}`"
            f"，{len(rows)} 行。数值列按列排除缺失；分类列使用原始值。", '',
            '|字段（分析名）|原始列|单位|类型|非空 n|唯一值|最小值|最大值|',
            '|---|---|---|---|---:|---:|---:|---:|']
    for name, source_col in (cfg.get('map') or {}).items():
        values = [r.get(name) for r in rows]
        nonblank = [v for v in values if v is not None and str(v).strip() != '']
        distinct = len({str(v) for v in nonblank})
        if name in numeric:
            nums = [float(v) for v in nonblank if isinstance(v, (int, float))]
            lo = fmt(min(nums)) if nums else 'NA'
            hi = fmt(max(nums)) if nums else 'NA'
            kind = '数值'
        elif name in categorical:
            lo = hi = '—'
            kind = '分类'
        else:
            lo = hi = 'NA'
            kind = '其他'
        text.append('|' + '|'.join([cell(name), cell(source_col), cell(units.get(name, '')),
                                     kind, str(len(nonblank)), str(distinct),
                                     cell(lo), cell(hi)]) + '|')
    return text


def group_descriptives_block(groups):
    """Per-group descriptive table + group-comparison summary, if any group exists."""
    if not groups or not groups.get('descriptives'):
        return []
    text = ['', '## 分组描述统计与组间比较', '',
            f"分组字段：`{groups.get('group_field')}`。每组 n / 缺失 / 均值 / SD / 中位数 / 四分位数"
            f"都由 clean.csv 重新计算；行号见 groups.json。", '',
            '|字段|组|n|缺失|均值|SD|中位数|Q1|Q3|最小值|最大值|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for block in groups['descriptives']:
        for g in block['groups']:
            text.append('|' + '|'.join([
                cell(block['field']), cell(g['label']), str(g['n']), str(g['missing']),
                fmt(g['mean']), fmt(g['sd']), fmt(g['median']), fmt(g['q1']),
                fmt(g['q3']), fmt(g['min']), fmt(g['max'])]) + '|')
        o = block['overall']
        text.append('|' + '|'.join([
            cell(block['field']), 'All', str(o['n']), str(o['missing']),
            fmt(o['mean']), fmt(o['sd']), fmt(o['median']), fmt(o['q1']),
            fmt(o['q3']), fmt(o['min']), fmt(o['max'])]) + '|')
    if groups.get('differences'):
        text += ['', '|字段|检验|统计量|df|p|效应量|效应值|最高组|最低组|显著(p<0.05)|',
                 '|---|---|---:|---|---:|---|---:|---|---|---|']
        for d in groups['differences']:
            text.append('|' + '|'.join([
                cell(d['field']), cell(d.get('method') or 'NA'),
                fmt(d.get('statistic')), cell(d.get('df')), pfmt(d.get('p_value')),
                cell(d.get('effect_size') or 'NA'), fmt(d.get('effect_value')),
                cell(d.get('highest_mean_group') or 'NA'),
                cell(d.get('lowest_mean_group') or 'NA'),
                'yes' if d.get('significant_at_0_05') else 'no']) + '|')
            pairs = d.get('pairwise') or []
            if pairs:
                for pair in pairs[:10]:
                    text.append(
                        f"> {d['field']}：{pair['a']} vs {pair['b']}，"
                        f"{pair.get('method')} p={pfmt(pair.get('p_adjusted'))}（Holm 校正）；"
                        f"未校正 p={pfmt(pair.get('p_raw'))}。")
        text.append('')
    return text


def _fmt_stat_value(value, unit=''):
    return fmt(value) + (('/ ' + unit) if unit else '')


def key_findings(summaries, groups, tests, models, correlations, categorical,
                 units=None):
    """Plain-language findings where every number names its source artifact."""
    units = units or {}
    lines = []

    def add(line):
        if line not in lines:
            lines.append(line)

    by_field = {}
    for s in summaries or []:
        by_field.setdefault(s['field'], []).append(s)
    for field, records in by_field.items():
        overall = next((r for r in records if r['scope'] == 'all'), None)
        if not overall or not overall.get('n'):
            continue
        line = (f"{field}：n={overall['n']}，均值 {_fmt_stat_value(overall.get('mean'), units.get(field, ''))}，"
                f"SD {fmt(overall.get('sd'))}，中位数 {fmt(overall.get('median'))}"
                f"（stats.json，scope=all）。")
        add(line)
        group_records = [r for r in records if r['scope'] == 'group']
        if len(group_records) >= 2:
            hi = max(group_records, key=lambda r: r['mean'] if r['mean'] is not None else float('-inf'))
            lo = min(group_records, key=lambda r: r['mean'] if r['mean'] is not None else float('inf'))
            if hi.get('mean') is not None and lo.get('mean') is not None:
                add(f"{field}：分组均值最高 {hi['group']}（{fmt(hi['mean'])}），"
                    f"最低 {lo['group']}（{fmt(lo['mean'])}），"
                    f"差 {fmt(hi['mean'] - lo['mean'])}（stats.json，scope=group）。")
    for test in tests or []:
        stat = test.get('t_statistic', test.get('f_statistic', test.get('h_statistic')))
        add(f"组间检验（tests.json）：{test.get('id')}，字段 {test.get('field')}，分组 "
            f"{test.get('by')}，方法 {test.get('method')}，统计量 {fmt(stat)}，"
            f"p={pfmt(test.get('p_value'))}，效应量 {test.get('effect_size')}="
            f"{fmt(test.get('effect_value'))}"
            + ('，选择依据：' + str(test['method_selection']) if test.get('method_selection') else '')
            + '。')
    for pair in (groups or {}).get('differences', []):
        for p in (pair.get('pairwise') or [])[:6]:
            add(f"两两比较（tests.json / groups.json）：{pair['field']}，{p['a']} vs {p['b']}，"
                f"{p.get('method')} p={pfmt(p.get('p_adjusted'))}（Holm 校正），"
                f"未校正 p={pfmt(p.get('p_raw'))}。")
        if pair.get('highest_mean_group') and pair.get('lowest_mean_group'):
            add(f"分组趋势（groups.json）：{pair['field']} 最高均值组 "
                f"{pair['highest_mean_group']}，最低组 {pair['lowest_mean_group']}。")
    for pair in (correlations or [])[:12]:
        if pair.get('pearson_r') is not None:
            add(f"相关（correlations.json）：{pair['x']} 与 {pair['y']}，n={pair['n']}，"
                f"Pearson r={fmt(pair.get('pearson_r'))}（p={pfmt(pair.get('pearson_p'))}），"
                f"95% CI {cell(pair.get('pearson_ci95'))}。")
        elif pair.get('reason'):
            add(f"相关不可估计（correlations.json）：{pair['x']} 与 {pair['y']}：{pair['reason']}。")
    for c in categorical or []:
        levels = c.get('levels') or []
        if len(levels) >= 2:
            top = levels[0]
            add(f"分类构成（categorical.json）：{c['field']} 共 {c['distinct']} 类、n={c['n']}，"
                f"最多的一类是 {top['value']}（{top['count']} 行）。")
    for model in models or []:
        if model.get('r_squared') is not None:
            add(f"回归（models.json）：{model.get('id')}，{model.get('outcome')} ~ "
                f"{' + '.join(model.get('predictors', []))}，n={model.get('n_complete')}，"
                f"R²={fmt(model.get('r_squared'))}，调整 R²={fmt(model.get('adjusted_r_squared'))}，"
                f"RMSE={fmt(model.get('rmse'))}，F p={pfmt(model.get('f_p_value'))}。")
    return lines


def _correlations_for_report(correlations, cfg):
    rows = list(correlations or [])
    requested = cfg.get('report_correlations')
    if isinstance(requested, list):
        wanted = {tuple(x) for x in requested if isinstance(x, list) and len(x) == 2}
        return [p for p in rows if (p['x'], p['y']) in wanted or (p['y'], p['x']) in wanted], ''
    if requested == 'all':
        return rows, ''
    if len(rows) <= 15:
        return rows, ''
    ranked = sorted(rows, key=lambda p: abs(p['pearson_r'] or 0), reverse=True)[:10]
    return ranked, '仅展示 |r| 最大的 10 对；完整相关矩阵见 correlations.json。'


def render(out, cfg, info, summaries, warnings, categorical=None,
           tests=None, models=None, correlations=None, rows=None, case_id=None,
           groups=None, source_meta=None):
    categorical = categorical or []
    tests = tests or []
    models = models or []
    correlations = correlations or []
    rows = rows or []
    groups = groups or {}
    case_id = case_id or cfg.get('case_id', 'case')
    reasons = Counter(k for d in info['excluded'].values() for k in d)
    text = [f'# {case_id} · 数据分析报告', '',
            f"状态：**{cfg.get('_status', 'computed')}**。输入 {info['n_input']} 行，"
            f"必填检查后 {info['n_eligible']} 行，分析表 {info['n_clean']} 行。",
            '数值按列排除缺失；SD 为样本标准差；NA 表示不可估；四分位数为线性插值。',
            '图中细线为全距，青色为中间 50%，竖线为中位数，红点为均值；它们不表示推断精度。',
            '编号对应 stats.json / tests.json / models.json，可通过原始行号回查。',
            '未证明独立性、随机化或因果关系；需结合实验设计核实缺失机制、批次和重复测量。', '']
    if reasons:
        text.append('排除记录：' + '，'.join(f'{k}={v}' for k, v in sorted(reasons.items())) + '。')
    text.append(f"重复检查：映射字段重复组 {len(info.get('duplicates_all', []))} 个；"
                f"仅保留首条后的敏感性 n={info.get('n_first_only', 'NA')}。")
    if warnings:
        text += ['', '## 警告与不确定性', '']
        text += ['- ' + w for w in warnings]
    text += data_dictionary(rows, cfg, source_meta)
    for i, col in enumerate(cfg['numeric'], 1):
        ss = [s for s in summaries if s['field'] == col]
        if not ss:
            continue
        text += ['', '## ' + escape(col) + ' ' + escape(ss[0]['unit']), '',
                 '|ID|组|n|缺失|均值|SD|min|Q1|中位|Q3|max|偏度|异常数|',
                 '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for s in ss:
            data = [s['id'], cell(label(s))]
            data += [fmt(s[k]) for k in ('n', 'missing', 'mean', 'sd', 'min', 'q1',
                                         'median', 'q3', 'max', 'skewness')]
            text.append('|' + '|'.join(data + [str(len(s['flagged_rows']))]) + '|')
        # The distribution figure for this column is produced by the figure engine
        # (fig_NN_hist_*.{svg,png}); see figure_manifest.json. Do not plot a second,
        # differently-styled copy here.
    if categorical:
        text += ['', '## 分类频数', '']
        for summary in categorical:
            text += [f"### {escape(summary['field'])} (n={summary['n']}, distinct={summary['distinct']})", '',
                     '|值|频数|行号|', '|---|---:|---|']
            listed = summary['levels'][:30]
            for level in listed:
                row_text = ','.join(str(x) for x in level['rows'][:20])
                if len(level['rows']) > 20:
                    row_text += ',…'
                text.append(f"|{cell(level['value'])}|{level['count']}|{row_text}|")
            if len(summary['levels']) > 30:
                text.append(f'仅列出前 30 类；全部 {summary["distinct"]} 类见 categorical.json。')
            text += ['']
    if correlations:
        selected, note = _correlations_for_report(correlations, cfg)
        if selected:
            text += ['', '## 相关', '']
            if note:
                text.append(note)
            text += ['|x|y|n|Pearson r|p|95% CI|Spearman r|p|',
                     '|---|---|---:|---:|---:|---|---:|---:|']
            for p in selected:
                text.append('|' + '|'.join([cell(p['x']), cell(p['y']), str(p['n']),
                                             fmt(p['pearson_r']), pfmt(p['pearson_p']),
                                             cell(p['pearson_ci95']), fmt(p['spearman_r']),
                                             pfmt(p['spearman_p'])]) + '|')
    text += group_descriptives_block(groups)
    if tests:
        text += ['', '## 组间检验', '',
                 '|ID|字段|分组|方法|统计量|df|p|效应量|效应值|',
                 '|---|---|---|---|---:|---|---:|---|---:|']
        for t in tests:
            stat = t.get('t_statistic', t.get('f_statistic', t.get('h_statistic')))
            df_value = t.get('df')
            if df_value is None and t.get('df1') is not None and t.get('df2') is not None:
                df_value = f"{fmt(t['df1'])} , {fmt(t['df2'])}"
            else:
                df_value = fmt(df_value if df_value is not None else t.get('df2'))
            text.append('|' + '|'.join([t['id'], cell(t['field']), cell(t['by']),
                                         cell(t['method']), fmt(stat), cell(df_value),
                                         pfmt(t.get('p_value')), cell(t.get('effect_size')),
                                         fmt(t.get('effect_value'))]) + '|')
            extra = []
            if t.get('mean_difference') is not None:
                extra.append(f"均值差 {fmt(t['mean_difference'])}，95% CI {cell(t.get('mean_difference_ci95'))}")
            if t.get('method_selection'):
                extra.append('选择依据：' + t['method_selection'])
            if extra:
                text.append('> ' + t['id'] + '：' + '；'.join(extra) + '。')
    if models:
        text += ['', '## 回归', '']
        for m in models:
            text += [f"### {m['id']}：{escape(m['outcome'])} ~ " +
                     escape(' + '.join(m['predictors'] + m.get('categorical', []))), '',
                     f"完整行 n={m['n_complete']}；排除 {m['n_excluded']} 行；"
                     f"R²={fmt(m['r_squared'])}；调整 R²={fmt(m['adjusted_r_squared'])}；"
                     f"RMSE={fmt(m['rmse'])}；F({m['df_model']},{m['df_residual']})="
                     f"{fmt(m['f_statistic'])}，p={pfmt(m['f_p_value'])}。",
                     '', '|项|估计|SE|t|p|95% CI|', '|---|---:|---:|---:|---:|---|']
            for c in m['coefficients']:
                text.append('|' + '|'.join([cell(c['term']), fmt(c['estimate']),
                                             fmt(c['std_error']), fmt(c['t_statistic']),
                                             pfmt(c['p_value']), cell(c['ci95'])]) + '|')
            text += ['', '> ' + m['note']]
    for i, spec in enumerate(cfg.get('charts', []), 1):
        # All figures are produced by viz/figures as fig_NN_*.svg + fig_NN_*.png and
        # recorded in figure_manifest.json. Drawing a second, differently-styled set
        # here would ship two contradicting versions of the same chart, so this
        # report only cross-references the manifest instead of re-plotting.
        continue
    if cfg.get('charts'):
        text += ['', '## 图件', '',
                 '本案例的全部图件由 figure engine 生成，逐图清单（类型、轴标题+单位、刻度、'
                 '图例、误差线、色标、图注、导出尺寸）见 `figure_manifest.json`，'
                 '带内嵌预览的报告见 `figures_report.md`。']
    findings = key_findings(summaries, groups, tests, models, correlations,
                            categorical, (cfg.get('units') or {}))
    if findings:
        text += ['', '## 关键结论（数字来源标注）', '']
        text += ['- ' + line for line in findings]
    text += ['', '## 复现与核对', '',
             '在输出目录运行 `python run.py verify .` 可重新核对清洗表、统计、检验、模型、图表与报告哈希。',
             '`raw.json` 保存导入行，`changes.json` 保存字段规范化和缺失记录，`quality.json` 保存筛选与重复敏感性。',
             '`stats.json`（ID 前缀 S）、`tests.json`（T）、`models.json`（M）、`groups.json` 的每条记录'
             '都带行号或统计量，可按本报告中的引用回查。',
             '若本报告缺少正式任务要求的字段，应在不改变数值的前提下按契约扩展 result.json 与报告。']
    (out / 'report.md').write_text('\n'.join(text) + '\n', encoding='utf-8')
