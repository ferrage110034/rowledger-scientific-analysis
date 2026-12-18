# RowLedger — 科研多步骤数据分析 Skill

> 面向「多步骤数据分析 Agent：科研数据分析：给出结果，也保留计算依据」赛题的 Agent Skill：
> 把原始科研数据推进到**可复核的报告与图件**，每个结论都能回到数据行与规则。

## 它解决什么真实问题

科研数据交给 Agent 的往往不是一道干净的编程题，而是一张原始表加一句需求：缺失值和重复记录怎么处理、
几个分组之间有没有差异、结果画成什么图、最后能不能给一份能放进组会材料的说明。这条链上任何一步口径
走偏，后面的数字和图形就整体失真——缺失值被当 0 算进均值、重复行重复计数、误差线不说清是 SD 还是
SEM、检验前提没校验、图形与表格数字不同源。

RowLedger 把这条链封装成可重复运行、可回算的流程：@import → 字段核对 → 清洗台账 → 组级描述 →
组间检验（Welch / Mann-Whitney，Holm 校正）→ 统计与回归 → 图表选型与双格式导出 → 数据字典 +
关键结论 + 逐图清单 → 契约化 `result.json` → `verify` 回算。

## 30 秒上手

```bash
# 一键：读 /input/case.json 的 output_contract，自动选列、出图、映射契约
python run_case.py --case /input/case.json --out /app/output

# 精细：先看字段，再写 plan，跑分析+组台账+出图+回算核对
python run.py inspect data.csv
python run.py run plan.json out_dir
python run.py verify out_dir

# 用自带合成示例体验完整流程
python run.py run example/plan_full.json demo-output
python run.py verify demo-output
```

## 核心能力

- **组级台账（groups.json）**：每字段每组 `n`/缺失/均值/SD/中位数/四分位数 + 该组每个值的原始行号；
  每个统计量的定义在 `definition` 里写明，由 `clean.csv` 重新计算，可回查。
- **组间比较有据**：总体检验（auto 选 Welch/ANOVA/Kruskal，依据 Shapiro/Levene 诊断；SciPy 缺失时
  如实说明回退）带稳定 `T` 编号；两两比较（Welch/Mann-Whitney，**Holm 校正**）给 `p_raw` 与
  `p_adjusted`；只有一组时**不产生检验**，不造 p 值。
- **报告可交回**：`report.md` 含数据字典、分组描述、组间比较、统计/相关/回归表、**关键结论（每条
  标注来源文件与作用域）**与复现说明，正文数字、表格、图注同源。
- **智能选型 + 诚实编码**：连续→直方图+ECDF；分组连续→箱线；双连续→散点+OLS；单类别→条形
  （不用饼图）；矩阵→热图；正态性→Q-Q。位置/长度编码数值，Okabe-Ito 色盲友好 + marker 形状双编码。
- **显著性有据**：箱线图两两显著性括号来自真实事后检验（Holm 校正），只有真实 p 值才画星号并记录
  检验名与阈值。
- **双格式导出**：每张图同时出**可编辑 SVG 矢量图**与 **300 dpi / 3.5 in PNG**，两后端渲染同一场景。
- **可复核**：`run.py verify` 从 `clean.csv` 重算统计、检验、组台账、重渲染全部矢量图并逐字节对照；
  `reconcile.py` 逐元素回算（单位/n/刻度/四分位数/星号/色标/OLS/ECDF/Q-Q 点）。
- **异常透明**：空表、无表头、中文列名、缺失值、重复记录、单组、样本不足、图件失败都写进
  `warnings`/`uncertainty`，`status` 如实降级，绝不静默丢行或造假。

## 目录

```
SKILL.md                  入口（YAML frontmatter + 使用说明）
README.md                 本文件
run.py                    命令行入口（inspect / run / verify / schema / profile）
run_case.py               一键契约入口（读 case.json → 出图 → 映射 output_contract）
groups.py                 组级描述统计 + 组间比较汇总（含行号回查）
figures.py                图表选型 + 8 类图场景 + 双后端构建 + manifest
figurelib.py              SVG/PNG 双后端绘图原语（调色板、刻度、色带）
viz.py                    分析结果 → 图件规格 → 批渲染 → figure_manifest / figures_report
reconcile.py              逐元素与源数据核对
analysis.py / inference.py  描述统计 / 相关 / 组间检验 / 两两事后检验（Holm）/ OLS
sources.py                只读、显式字段映射的数据导入
contract.py               从 case 读 output_contract，all_present 实算
report.py                 报告渲染（数据字典 / 分组比较 / 关键结论 / 复现说明）
example/                  自包含合成示例（measure.csv + plan）
resources/                plan 参考、方法边界、benchmark（朴素 vs RowLedger）
references/REFERENCES.md  图表选型/编码/标注/导出规范与常见误用
tests/                    39 项自测（统计 / 图件 / 组台账 / 回归）
```

## 依赖

- Python 3.10+（核心与 SVG 仅标准库）
- Pillow ≥9（PNG 300 dpi 后端；环境已预装）
- 可选 SciPy（仅检验前提诊断；缺失时如实降级记录）
- 无网络、无外部数据请求

## 边界

不负责实验设计、统计方法创新、论文写作或图像后期美化；不做交互/动画图、多面板拼图拼接。
若数据无法支撑某图型（全常量/样本过少/类别过多），该图记为 `failed` 并给原因，整体 `status`
降为 `partial`，绝不生成假图。详见 `resources/METHODS_AND_LIMITS.md`。

## 自测与对照

```bash
python -m unittest tests.test_core tests.test_figures tests.test_groups tests.test_regressions -v
python resources/benchmark.py
```

`resources/benchmark.py` 在同一数据上并排跑「朴素做法（NA 当 0、保留重复、饼图、无标注、72 dpi）」
与 RowLedger，把差异写入 `resources/benchmark_baseline.json`——这是本地可复现证据，不是平台分数。
