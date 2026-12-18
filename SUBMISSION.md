# 提交说明：RowLedger 科研多步骤数据分析 Skill

## 好任务

科研人员交给 Agent 的往往不是一道干净的编程题，而是一张原始表加一句需求：缺失值和重复记录怎么处理、
几个分组之间有没有差异、结果画成什么图、最后能不能给一份能放进组会材料的说明。这条链上任何一步口径
走偏，后面的数字和图形就整体失真——把缺失值当 0 算进均值、重复行重复计数、误差线不说清是 SD 还是
SEM、检验前提没校验、图形与表格数字不同源、换一份同结构数据就跑不动。本题要求做一个可被 Agent 调用的
Skill，在组织方固定的 3 个科研案例上把原始表推进到可交回的报告，并保留可复核的计算依据，而不是只给出
一个结论和一张截图。做好这道题，意味着把“导入、清洗、分析、可视化、报告”五段真正在同一环境里串通，
让每个数字都能回到数据行与规则。

## 好作品

### Skill 名称与入口

`SKILL.md` 是入口，名称为 `rowledger-scientific-analysis`。命令入口为 `run.py`，一键契约入口为
`run_case.py`，核心库：

- `groups.py`：**组级台账**——每字段每组的 `n`/缺失/均值/SD/中位数/四分位数与每个值的原始行号，
  以及组间比较汇总（总体检验 + Holm 两两 p 值 + 最高/最低均值组 + 方法选择依据）；只有一个有效组时
  不产生检验；
- `analysis.py` / `inference.py`：描述统计、相关、组间检验（auto 依据 Shapiro/Levene 选择
  Welch/ANOVA/Kruskal）、两两事后检验（Welch / Mann-Whitney，Holm 校正）、OLS 回归；
- `figures.py` / `figurelib.py` / `viz.py`：图表选型规则 + 8 类图场景 + SVG/300 dpi PNG 双后端 +
  逐图 manifest（轴标题+单位、刻度、图例、误差线定义、色标范围、图注、数据来源）；
- `reconcile.py`：逐元素核对——把每张图声明的视觉元素由 `clean.csv` 重算并与 manifest 比较；
- `report.py`：报告渲染——**数据字典**（字段/原始列/单位/类型/非空 n/唯一值/最小最大）、分组描述与
  组间比较表、**关键结论（每条标注来源文件与作用域）**、复现与核对说明；
- `sources.py`：只读、显式字段映射的数据导入（CSV/TSV/JSON/JSONL/只读 SQLite）；
- `contract.py`：从 `/input/case.json` 读 `output_contract` 并把 `result.json` 映射到契约，
  `all_present` 实算；
- `report.py`：除数据字典/分组比较/关键结论外，`result.json` 还以题面点名的三块暴露结果：
  `analysis_result`（统计/检验/组台账/模型/报告/图件数）、`quality_evidence`（质量检查/逐元素核对/
  产物哈希/复现命令/软件版本）、`anomaly_notes`（缺失/排除/重复/检验失败/图件失败/警告/镜像差异），
  另加 `data_dictionary` 字段块；契约写这些名字时可直接解析，而非报缺失。

### 关键流程与设计

1. **先读真实输入**：`run.py inspect` 给字段/类型/缺失/基数；图型、坐标范围、分组层级都由真实数据决定，
   不凭领域标签补造。
2. **分组识别稳健**：case 的 `group`/`group_field`/`group_by` 优先；没有指定时，低基数非数值列与
   低基数整数列都按分组处理（修复了“中文列名 + 小样本”数据把分组列当数值列、导致分组统计为空的缺陷）。
3. **组级台账可回查**：每组带 `rows`（原始行号）与 `definition`（每个统计量的定义与公式来源），
   检验带稳定 `T` 编号，`result.json.groups`、`groups.json` 与报告三处同源。
4. **统计有据**：auto 方法依据 Shapiro/Levene 诊断选择；SciPy 缺失时如实说明回退为 Welch/ANOVA；
   两两比较用 Holm 校正并同时给 `p_raw`/`p_adjusted`；单组不造检验。
5. **图表诚实**：连续→直方图+ECDF；分组连续→箱线；双连续→散点+OLS；单类别→条形（不用饼图）；
   矩阵→热图；正态性→Q-Q。位置/长度编码数值，Okabe-Ito 色盲友好 + marker 形状双编码；显著性括号
   只来自真实两两检验。
6. **双格式导出**：每图同时出可编辑 SVG 与 300 dpi / 3.5 in PNG；两后端渲染同一场景，逐元素一致。
7. **可复核**：`run.py verify` 从 `clean.csv` 重算统计、检验、组台账、重渲染全部矢量图并逐字节对照；
   `reconcile.py` 逐元素回算；`result.json` 保留 `case_id`、`status`、`groups`、`statistics`、`tests`、
   `correlations`、`figures`、`report`、`sources`、`uncertainty`、`artifacts` 与契约字段。

### 适用条件与边界

适合把结构化表格（CSV/TSV/JSON/JSONL）和只读 SQLite 数据做成可复核的分析报告与图件，含缺失/异常/
重复的清洗口径记录。不负责实验设计、统计方法创新、论文写作或图像后期美化；不做动画/交互图；导出字体
缺失时会回退并如实记录。详细限制见 `resources/METHODS_AND_LIMITS.md`。

## 好效果

### 本地验证（真实运行，非平台得分）

本机 Python 3.12.14、Pillow 12.3.0 环境，对三个真实数据形态实跑完整流程：

- **Iris**（150 行、4 数值列 + 1 分组列、无表头）：`status=success`，18 张图（SVG+300 dpi PNG），
  `groups.descriptives` 4 字段、`groups.differences` 4 个检验（ANOVA，p<1e-30，效应量 eta² 0.39–0.94），
  每字段 3 个 Holm 两两 p 值；`run.py verify` 逐字节通过（66 个产物重算一致，18 张 PNG 存在非空）。
- **Wine**（178 行、13 数值列、无表头）：`status=success`，45 张图、`groups.descriptives` 13；
  契约中注入一个原包没有的 `nonstandard_field_x`，`all_present=false` 且 `missing` 恰好只有该字段
  ——证明契约字段是真读 `case.json` 算出来的，不是写死的。
- **中文列名 + 缺失 + 重复**（7 行、3 分组、1 个 NA、2 条重复）：`status=success`，
  分组客观统计恢复（`group_field=批次`、2 个字段的组台账），重复组被 `quality.json` 检出并给
  首条灵敏度 n，缺失不计入均值；期间修复了条形图 `label` 键的 bug 与中文小样本分组列误判。
- **真实 SQLite**（多表 `lab.db`，`sample` 分组）：`status=success`，按显式只读查询读测量表，
  2 字段组台账、ANOVA + 3 组两两比较正常；查询失败/空表由 `sources.database` 显式报错。
- **1030 行 Concrete 式数据**（11 个龄期分组、含 OLS 回归）：约 **1.8 秒**跑完，14 张图、
  组台账 3 字段、11 组两两比较 55 对、OLS R²≈0.785；`run.py verify` 逐字节通过。远低于 900 秒预算。
- **映射式 output_contract**（题面点名的“分析结果/质量与复现证据/异常说明”三块）：8/8 字段全覆盖
  （`all_present=true`），未知字段仍如实记为缺失（不虚构）。
- **自测 41/41 通过**（统计 / 图件 / 组台账 / 回归）；**对照基线** `resources/benchmark.py` 产出
  `benchmark_baseline.json`，并排记录朴素做法与 RowLedger 在同一数据上的差异（含组台账与检验 id）。
- **本地评测器**（朱先生威能3 的 local-eval-skill，agent-6aefb2fd）：**PASS，0 FAIL / 0 WARN，
  可测 56/56**（含运行期 R1–R8）；S1–S10、C1/C2、D1–D4、E1–E5、P1–P4 全 PASS。

### 与基础 Agent 的差异

基础 Agent 通常直接写一段临时脚本：把 NA 当 0 或直接丢行、重复行重复计数、只给均值不给每组 n 与检验、
图注/单位/误差线定义缺失、导出分辨率不足、换一份同结构数据就报错，结论无法追溯到行。本 Skill 把
“真实输入→清洗台账→组级描述→组间检验→统计/回归→选型与编码→双格式导出→数据字典与关键结论→契约
映射→verify 回算”封装成可复跑链，用 `groups.json`/`figure_manifest.json`/`report.md`/`verify`
提供端到端可核验性。是否带来平台意义上的质量/效率增益，需由组织方在固定案例与白板上做“加载 vs
不加载”的公平对照；本提交不宣称已取得平台分数或增益。

### 已知限制

- PNG 后端依赖 Pillow；无 Pillow 时仍可用 SVG 矢量后端，并在结果中记录降级。
- 组间检验为前提诊断后的自动选择，独立性与抽样设计仍需结合实验设计核实。
- 图型为常见科研图（分布/比较/相关/趋势/构成/正态性）；复杂布局需在 plan 中分图或用补充脚本。
- 逐图核对是数值/文本/结构级检查，不能替代人工对统计口径、分母与图形语义的最终判断。
