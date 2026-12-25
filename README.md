<div align="center">

# RS Paper Audit

### 遥感科研诚信核查与一站式论文追踪

**Research integrity checks & publication tracking for remote sensing**

[V0.3 全文核查](skills/rs-paper-audit/references/fulltext.md) · [快速开始](#快速开始) · [批量检索手册](skills/rs-paper-audit/references/library.md) · [核查清单](skills/rs-paper-audit/references/integrity.md) · [English](README.en.md)

</div>

从一篇论文、作者姓名与单位，或一批本地 PDF 开始。RS Paper Audit 帮助研究者、审稿人和编辑追踪关联成果，获取开放全文，核对遥感数据与实验结果，并把每条疑点定位到**原文页码、表格和可复算的数字**。

这是一个在本地运行的 AI Agent Skill。AI 阅读中英文论文并判断上下文，Python 执行检索、初筛和数值复算。**V0.3 按次运行**，不在后台持续监测作者。

## V0.3 全文与跨论文核查

单篇检查会生成数字索引，帮助逐对核对同一指标的不同表述、区间端点、面积收支和百分比分母。批量检查按论文对汇总参数序列、矩阵、相似图片及文本，提供可返回原文的页码和位置。[规则、输入示例与限制](skills/rs-paper-audit/references/fulltext.md)

## 从哪里开始

| 你手里有 | 让 Skill 做什么 | 你会得到 |
|---|---|---|
| 一篇论文的 DOI 或题名 | 指定一位署名作者，追踪其关联论文 | 作者候选、成果清单、开放全文和待补件列表 |
| 姓名与工作单位 | 比对公开署名、机构和作者 ID | 身份匹配结果。存在歧义时先列候选，暂停合并 |
| 一份 PDF 或整个文件夹 | 本地逐篇核查，跨论文筛查复用线索 | 原页证据、数值复算、待核事项及跨文档线索 |

## 一站式追踪流程

~~~mermaid
flowchart TD
    A[论文题名或 DOI] --> C[用 OpenAlex 核对作者身份]
    B[姓名与单位] --> C
    C --> D[按作者 ID 检索并去重]
    D --> E[获取开放 PDF 并核对题名或 DOI]
    D --> F[记录未取得全文的条目与原因]
    F -->|使用者补充| G[本地 PDF]
    E --> H[逐页索引与跨文档初筛]
    G --> H
    H --> I[AI 回查原页并提取可比数据]
    I --> J[脚本复算与人工复核]
    J --> K[逐篇证据报告与待补证清单]
~~~

OpenAlex 可能漏收、拆分或误合并作者成果。核查覆盖范围时，请区分检索记录数、可读全文数与已完成核查数。没有开放直链或下载失败的条目会进入补件流程，不能据此认定论文付费或研究存在问题。

## 能核查什么

| 检查方向 | 具体问题 | 证据边界 |
|---|---|---|
| 卫星与产品 | 数据集合、观测期、处理级别、原生波段分辨率是否相符？ | 覆盖部分 Sentinel-2、Landsat 5/7/8/9 的 GEE 产品。当地是否有可用影像还需查景 |
| 分类与验证 | 样本总数、混淆矩阵、OA、Kappa、PA、UA、F1、IoU 能否互相推出？ | 支持单次未加权计数和部分单类指标。区分舍入、截断与表头方向 |
| 回归与反演 | MAE、RMSE、偏差和 R² 是否满足数学约束？ | 有对应平方和时可重算标准 R²。取值合理不能证明模型有效 |
| 面积与变化 | 起末面积、净变化、变化率与转移矩阵边际是否一致？ | 先统一区域、时段、单位和掩膜 |
| 跨章节与跨论文 | 摘要和正文是否出现不同数字？多篇论文是否共用图片或长文本？ | 筛查相似图片、长文本块与数值序列，需排除底图、版本与合法引用 |
| 样本独立性 | 训练集和测试集是否共享地点、样本或影像？ | 需提供授权样本清单。共享场景不直接证明数据泄漏 |

**如何解读告警**　假设一张虚构的分类表含 200 个验证样本，对角线为 90 和 95，论文报告总体精度 96.0%。按未加权计数，正确分类 185 个，总体精度为 **92.5%**。复核时应先确认是否使用面积权重或跨折平均，再判断这 3.5 个百分点的差异需要怎样解释。[查看合成输入](skills/rs-paper-audit/references/example.json)

## 快速开始

解压项目包或克隆仓库。使用 Python 3.10 及以上版本，在项目根目录运行以下命令。

~~~sh
python -m pip install "pymupdf>=1.24" "requests>=2.32"
python skills/rs-paper-audit/scripts/audit.py skills/rs-paper-audit/references/example.json ../rs-output/demo
~~~

打开 `../rs-output/demo/report.md` 查看合成示例。只运行上述数值复算示例时，Python 标准库即可满足要求。

### 在 Codex 中使用

将 [skills/rs-paper-audit](skills/rs-paper-audit) 整个目录复制到 `~/.codex/skills/`，在新会话中任选一个入口。

> 用 $rs-paper-audit 从这篇论文的 DOI 出发，核对第一作者身份，检索关联成果。下载开放全文，列出需要我补充的论文，再逐篇核查。

> 用 $rs-paper-audit 检索【单位全称】的【姓名】。若有同名候选，先列出作者 ID、机构与 ORCID 供我确认。

> 用 $rs-paper-audit 核查我提交的 PDF。重点检查面积变化、分类精度和跨论文图片复用，列出页码、复算过程及其他可能解释。

### 从命令行建立核查队列

将占位符替换为真实输入。每次运行使用仓库外的独立空目录。

~~~sh
python skills/rs-paper-audit/scripts/library.py ../rs-output/by-paper --paper "Article title" --by "Author name"
python skills/rs-paper-audit/scripts/library.py ../rs-output/by-name --name "Full name" --institution "University name"
python skills/rs-paper-audit/scripts/library.py ../rs-output/local --pdf /path/to/papers
~~~

`library.py` 完成检索、索引和初筛。后续由 Agent 或审阅者核对原页，按照[字段协议](skills/rs-paper-audit/references/protocol.md)填写逐篇证据，并运行复算。详见[批量工作流与样本检查](skills/rs-paper-audit/references/library.md)。

| 想了解 | 打开 |
|---|---|
| 检索到了哪些论文，清单是否完整 | `library.csv`、`summary.json` |
| 哪些全文需要补充，原因是什么 | `manual.csv` |
| 哪些页面、图片或文本需要复查 | `review-queue.md`、`triage.json`、`leads.json` |
| 每篇的计算过程与解释 | `report.md`、`findings.json` 和 Agent 撰写的 `review.md` |

## 科研诚信与数据保护

- 对论文中的具体论断提出证据，不推断作者意图，不给个人打分。数值矛盾、方法风险、证据不足需要分开报告。
- 开放全文获取仅使用公开链接。受限论文由使用者通过合法渠道取得后补交。本地 PDF 模式不向 OpenAlex 上传原稿。审查保密稿件前，请确认所用 AI 环境符合保密要求。
- **真实论文、截图、作者清单及审查记录始终保存在 Git 仓库之外。** 提交 Issue 或贡献新规则时请使用可独立复现的合成数据。

## 后续计划

- 持续追踪新增论文、更正和撤稿公告，保留每次核查的版本差异。
- 探索局部图像复用与跨语言文本比对。
- 汇总多篇论文的核查进度、待补材料与复核结论。

[技能入口](skills/rs-paper-audit/SKILL.md) · [专业核查清单与依据](skills/rs-paper-audit/references/integrity.md) · [测试用例](tests) · [版本记录](https://github.com/han949/rs-paper-audit/releases)
