# 观测数据来源核查

先在方法和表注中确认作者声称的来源。把实测、模拟、插补、重采样、抽样编号和模型输出分开。检查的是数值是否满足论文声称的条件，以及哪些原始材料能解释差异。真实数据可以很随机，合成数据也可以保留所有被检验的关系。

## 只有论文

先运行 `python scripts/audit.py PAPER.pdf OUT`。按表格逐列核原页、脚注、样本范围和单位。`numbers.json` 的 `origin_candidates` 只定位可能的样本量、标准差、缩放因子、NDVI 和随机函数。禁止把全文数字拼成一列做首位、末位或均匀性检验。扫描表和图片需回查原图。

在 `OUT/case.json` 增加 `origin_checks`，再运行 `python scripts/audit.py OUT/case.json OUT`。以下为合成输入。

~~~json
{
  "title": "合成示例",
  "origin_checks": [
    {"kind":"accuracy","basis":"counts","metric":"OA %","n":37,"value":"93.40",
     "location":"p5 表2","evidence":"p3 同次验证，37 个有效样本等权","verified":true},
    {"kind":"mean","basis":"unweighted_discrete","metric":"每样地株数","n":3,
     "step":"1","offset":"0","value":"2.33","sd":"0.41","sd_kind":"sample",
     "location":"p6 表3","evidence":"p2 三块等权样地直接计数，样本标准差","verified":true}
  ]
}
~~~

- 每项保留 `location`、`metric`、`evidence`。数值用十进制字符串保留末尾零，样本数用正整数。原件和口径均确认才设 `verified=true`。不确定时用 `verified=false`，不要为通过检查猜测参数。近似值标 `approximate=true`，不可比标 `comparable=false`。
- **N01** 仅用于单次未加权正确数占比和等权离散观测均值。前者以百分数录入，PA/UA 要用对应类别的分母。后者要求每次测量为 `offset + step × 整数`。对印刷值两侧各放宽半个显示单位，含边界，求可行的整数计数或编码和。仅放宽到一个单位才相容时标末位待核。分辨力不足时不做阴性结论。均值的步长来自原始记录，不能从显示位数推断。勿套用于面积权重、折均值、F1、连续反演量或多阶段汇总。
- **N02** 对同组可行均值，可附样本标准差 `sample` 或总体标准差 `population`。逐个可行整数编码和 S，核对平方和 Q 能否满足 `Q = S²/n + 方差分母 × (SD/step)²`、Q 与 S 同奇偶且不小于最均匀分配时的平方和。只检验必要条件。候选和超过 5001 个时暂缓。不得混用标准误、置信区间或加权方差。

N01–04 还设有浮点导出复核区间。仅在加入单精度舍入余量后才可解释的偏差记为证据不足。按四次基本舍入估计相对余量 4/(2²⁴−4)，缩放时按乘积及偏移绝对值之和折算，反射率和指数按单位量级保护。这是保守筛查值，长处理链、格式转换或非标准计算须依据实际流水线复算。

## 有原始表或补充数据

按授权在仓库外使用单独的本地目录。下列对象也放进 `origin_checks`。

~~~json
[
  {"kind":"grid","basis":"native_readings","metric":"单像元反射率",
   "step":"0.0000275","offset":"-0.2","values":["0.3125725","0.3125760",null],
   "location":"补表 S1 B2:B4","evidence":"p3 与产品元数据确认由同一原生 DN 直接缩放，未重采样","verified":true},
  {"kind":"ndvi","basis":"same_pixel","metric":"NDVI",
   "rows":[["0.1000","0.4000","0.6000"],["0.1000","0.4000","0.2000"]],
   "location":"补表 S2 行2至3","evidence":"p4 同日期同像元，反射率计算后才舍入","verified":true}
]
~~~

- **N03** 逐项检查能否对应原始编码。按实际产品版本确认比例、偏移、填充值和数据类型。额外绝对容差 `tolerance` 只按已知导出误差设置，记入依据。先排除浮点存储误差、单位变换、饱和、插值、合成和区域平均。此项不查编码的有效范围。精度太低或缺测填 `null` 时单列证据不足。
- **N04** 每行按红光反射率、近红外反射率、NDVI 排列。按显示精度求两个波段区间四角的比值范围，分母区间含零或缺测时跳过。只核对同一像元同一处理阶段的公式。先还原缩放、偏移并剔除填充值，不能直接用未校正的 DN。区域平均 NDVI 与区域平均波段的比值通常不同。
- **N05** 仅在有独立匹配参照时，检查两列间原有的同向或反向关联是否减弱。例如一列被打乱后，直方图不变，配对关系可能丢失。核查前依据测量设计选定变量、方向、区组和对照。确认两侧传感器、覆盖范围、时相、观测误差、精度、抽样和质控相当。噪声增大、配准误差、错行、样地范围缩小也会减弱关联。未核实这些前提时保留问题，不给显著性判断。

### 从 CSV 选择列

在 `plan.json` 中填写与 case 相同的元数据，在对应项中用 `columns` 替代 `values`、`rows` 或 `blocks`。按顺序给 N03 一列，N04 三列，N05 五列。表头须唯一，空值保留为空单元格。将无效编码转为空前保留原表和转换依据。只读选定列，不执行表内表达式。已存在的 case 不会被覆盖。

~~~sh
python scripts/origins.py OUT/plan.json measurements.csv OUT/case.json
python scripts/audit.py OUT/case.json OUT
~~~

N05 的五列依次为配对区组编号、待核 X、待核 Y、对照 X、对照 Y。下面是填写结构，实际核查须替换依据。没有 CSV 时可直接填 `blocks` 数组，每项含非空唯一 `id`、`target` 和 `control`，后两项均为成对十进制字符串构成的二维数组。

~~~json
{
  "kind":"association","basis":"matched_blocks","metric":"激光雷达高度与地面树高",
  "location":"补表 S3 与独立对照表","evidence":"同季同尺度，区组按独立样区匹配，抽样方案见附录",
  "direction":"positive","reference":"独立质控样区及匹配记录",
  "quality":{"target":"待核组仪器检定与误差记录","control":"对照组仪器检定与误差记录","matched":true},
  "verified":true,"prespecified":true,"independent":true,"exchangeable":true,
  "columns":["block","test_x","test_y","ref_x","ref_y"]
}
~~~

核查区组间独立性和零假设下每对区组的待核与对照标签可交换性。不能将相邻像元当成独立区组。各区组两侧同样本量，各至少 8 对完整观测。遇常量、重复整块、缺值或条件不符暂缓。计算每侧 Spearman 秩相关，方向用 `positive` 或 `negative`。剔除并列后至少 8 个区组，对预设方向下关联减弱的区组数做单侧精确符号检验，最多处理 10000 对区组。Bonferroni 校正后 p ≤ 0.01 提示复核。样本下限和阈值是保守的工程选择，未经真实遥感造假基准校准。

单篇默认校正该 case 的全部 N05 项。批量在所有 case 补全后重跑 `screen.py`，至少校正同批全部 N05 项。若跨批或另有预设比较，顶层 `association_tests` 填完整检验总数。事后搜索变量或挑选结果不能据此报告显著性。检查 `findings.json` 中每对区组的系数和效应幅度。p 值不表示数据造假的概率。

### 补充表中的直接公式

**N06** 使用 `python scripts/audit.py TABLE.xlsx OUT/table1`，每份表单独一个输出目录。此步骤需 `openpyxl>=3.1`。只读扫描公式中的 RAND、RANDBETWEEN 和 RANDARRAY 调用，按工作表和列汇总至 `formulas.md` 与 `formulas.json`。原表不另存、不计算。核对未解析数量，隐藏工作表也要复查。未覆盖宏、外部程序、间接引用或已粘贴为数值的结果。

先查单元格是否确实被用于论文声称的原始实测列，是否处在未生效的条件分支，以及数据表是否为公开脱敏示例。抽样、蒙特卡洛模拟、数据增强、交叉验证和不确定性估计常用随机函数。单列函数名或一次统计检验都不足以判定数据来源。

## 交付与依据

在 `review.md` 分开报告能复算的矛盾、统计线索、直接公式、无法验证项和合理解释。写明原页或表格单元格、检验前提、适用数量、缺测数量、可复算数字和最小补证材料。优先索取未经处理的观测记录、场景 ID、导出参数或公式引用关系。缺材料不算通过。符合分布、量化和相关结构的合成数据可能完全无法区分。不得凭分布推断使用了哪种随机数生成器、揣测作者意图或生成个人风险分数。

- [GRIM 原理与适用范围](https://doi.org/10.1177/1948550616673876) 与 [离散均值和标准差的约束](https://cran.stat.sfu.ca/web/packages/scrutiny/vignettes/grimmer.html)。
- USGS 的 [Landsat 二级产品缩放说明](https://www.usgs.gov/faqs/how-do-i-use-a-scale-factor-landsat-level-2-science-products) 和 [NDVI 定义](https://www.usgs.gov/landsat-missions/landsat-normalized-difference-vegetation-index)。
- [IEEE 浮点表示与舍入](https://docs.oracle.com/cd/E19957-01/806-3568/ncg_math.html)。
- NIST 的 [秩相关](https://itl.nist.gov/div898/software/dataplot/refman2/ch2/rankcorr.pdf)、[符号检验](https://www.itl.nist.gov/div898/software/dataplot/refman1/auxillar/signtest.htm) 和 [多重比较校正](https://www.itl.nist.gov/div898/handbook/prc/section4/prc473.htm)。
- [数据编造统计检测的对照研究，预印本](https://research.tilburguniversity.edu/en/publications/detection-of-data-fabrication-using-statistical-tools/) 与 [Excel 随机数组函数](https://support.microsoft.com/en-us/excel/functions/randarray-function)。
