# RS Paper Audit 使用手册

[返回主页](../README.md) · [English](guide.en.md)

## 手动安装

1. [下载发布包](https://github.com/han949/rs-paper-audit/releases/download/v0.4.0/rs-paper-audit-v0.4.0.zip)并解压。把 `skills/rs-paper-audit` 整个文件夹复制到 `~/.codex/skills/`。如果设置了 `CODEX_HOME`，目标目录为 `$CODEX_HOME/skills/`。
2. 在 Codex 使用的 Python 3.10 或更高版本环境中安装依赖。

```sh
python -m pip install "pymupdf>=1.24" "requests>=2.32"
```

3. 如需核查 XLSX 公式，另运行 `python -m pip install "openpyxl>=3.1"`。
4. 新开一个 Codex 会话，附上有权使用的 PDF，输入 `$rs-paper-audit 核查这篇论文，注明原页和复算依据。`

## 选择核查范围

| 已有材料 | 如何交给 Skill |
|---|---|
| 一篇论文 | 附 PDF 或给出 DOI、准确题名。若要追踪该文作者的其他成果，指定一位署名作者。 |
| 姓名和单位 | 尽量使用论文上的署名与机构全称。同名时，用 ORCID、代表作或 OpenAlex 作者 ID 确认。 |
| 多篇论文 | 给出 PDF 所在文件夹，指明要对比的地区、年份或模型。本地 PDF 默认不联网检索。 |
| 训练集和验证集清单 | 提供获授权的样本编号、站点或坐标，以便检查重合。仅凭同一幅影像无法确认样本泄漏。 |
| 原始数据或补充表 | 提供有权使用的 CSV 或 XLSX，说明实测列、模拟列、单位、缩放方式及对应的论文表号。 |

追踪按次运行。OpenAlex 可能漏收或合并同名作者。只尝试下载公开的开放全文，失败的条目列入待补清单。取得授权 PDF 后，另建本地批次核查。不要把检索到的条目数当作已核查篇数。

## 阅读结果

**先看覆盖范围。** 批量检索时，`library.csv` 列出论文及状态，`summary.json` 中的 `listing_error` 非空表示检索未完成。`manual.csv` 列出需要补充或确认的文件。

**再看逐篇证据。** `review.md` 由 Agent 撰写，`report.md` 和 `findings.json` 保存计算结果。回到原页核实表头、单位、样本和权重。缺少可比数据时，该项仍未核实。

**最后看跨论文线索。** `links.md` 和 `links.json` 按论文对列出相似内容。结合图注、版本、引用和数据来源，排除重复展示和共用底图等合理解释。

| 核查对象 | 重点核对 |
|---|---|
| 卫星与数据产品 | 部分 Sentinel-2、Landsat 产品的观测期、处理级别和原生分辨率。具体区域是否有影像仍需查景。 |
| 分类与反演 | 从未加权计数矩阵复算 OA、Kappa、PA、UA、F1、IoU，或核对同一测试集的 RMSE、MAE、偏差与 R²。 |
| 面积与变化 | 比对起末面积、增减量、占比分母和转移矩阵边际。先统一研究范围、时间和掩膜。 |
| 全文与跨论文 | 对照摘要、正文和图表中的指标、区间端点，查找相似图文、参数序列和相同或转置的计数矩阵。 |

[核查范围与证据边界](../skills/rs-paper-audit/references/integrity.md) · [全文与跨论文规则](../skills/rs-paper-audit/references/fulltext.md)

## 数据来源核查

| 可用材料 | 能核实什么 | 先确认什么 |
|---|---|---|
| 论文中的样本量和统计量 | 单次精度能否对应整数正确数，离散观测的均值和标准差能否同时成立 | 实际有效样本数、等权计数、原始测量步长与舍入方式。不能把名义划分比例直接当作实得分母。 |
| 原始观测 CSV | 编码步长与缩放、同像元红光和近红外能否得到所报 NDVI | 日期、像元、处理阶段与缺测编码。重采样和区域平均会改变对应关系。 |
| 独立配对对照 | 预先指定的变量关联是否异常减弱 | 对照的传感器、噪声、时相及空间尺度是否可比。 |
| 保留公式的 XLSX | 定位直接调用 `RAND`、`RANDBETWEEN`、`RANDARRAY` 的单元格 | 核对公式是否作用于实测列。抽样、模拟和不确定性估计也常使用随机数。 |

附上材料并指出要核查的列。Skill 按[来源核查规则](../skills/rs-paper-audit/references/origins.md)记录假设、原页、计算结果与所缺证据。检查 XLSX 时只读公式，结果见 `formulas.md` 和 `formulas.json`。转为纯数值的单元格不保留公式来源。

统计线索无法确定数据的生成方式。若显示精度太低或缺少可比材料，应保留为未核实。合成数据也可能满足全部已检验条件。

## 命令行与复算

在解压后的项目根目录运行。按需选择一条命令，替换示例中的题名、作者、单位或文件路径。每批使用仓库外的新目录。

```sh
python skills/rs-paper-audit/scripts/library.py ../rs-output/by-paper --paper "Article title" --by "Author name"
python skills/rs-paper-audit/scripts/library.py ../rs-output/by-name --name "Full name" --institution "University name"
python skills/rs-paper-audit/scripts/library.py ../rs-output/local --pdf /path/to/papers
```

`library.py` 建立初筛队列。打开 `review-queue.md`，由 Agent 或审阅者根据每篇的 `triage.json` 和 `numbers.json` 回查原页，按[字段约定](../skills/rs-paper-audit/references/protocol.md)填写 `case.json`。然后按[批量操作说明](../skills/rs-paper-audit/references/library.md)运行 `screen.py` 并复核。仅完成索引的论文仍待核查。

### 用合成数据验证计算

```sh
python skills/rs-paper-audit/scripts/audit.py skills/rs-paper-audit/references/example.json ../rs-output/demo
```

打开 `../rs-output/demo/report.md`。[合成输入](../skills/rs-paper-audit/references/example.json)中，按未加权计数复算的总体精度为 185/200 = 92.5%，原报 96.0%。核实差异时要先确认是否使用了面积权重或跨折平均。

## 保护材料

真实论文、截图、作者清单和核查记录都应保存在 Git 仓库之外。审查保密材料前，确认所用 AI 环境符合保密要求。提交问题或贡献规则时只使用可复现的合成数据。
