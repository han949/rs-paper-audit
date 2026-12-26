<div align="center">

# RS Paper Audit

**遥感科研诚信核查与一站式论文追踪**

[安装 Skill](#快速开始) · [使用手册](docs/guide.md) · [English](README.en.md)

</div>

[![从论文、作者或本地 PDF 出发，追踪全文、交叉核查并回查原页证据](https://raw.githubusercontent.com/han949/rs-paper-audit/main/docs/tracking.jpg)](https://raw.githubusercontent.com/han949/rs-paper-audit/main/docs/workflow.png)

RS Paper Audit 是一款面向中英文遥感论文的 **Codex Skill**。你可以直接核查本地 PDF，也可以从题名、DOI 或作者信息出发，检索关联成果并获取开放全文。

核查报告按页对照**文中数值与复算结果**。有原始数据或补充表时，还能核对观测值与传感器记录是否相符，定位 Excel 中的随机函数，并列出需要补证的地方。

## 快速开始

把下面这段话发给 Codex，安装后在新会话中使用。也可[手动安装](docs/guide.md#手动安装)。

```text
请用 $skill-installer 安装以下 Skill。
https://github.com/han949/rs-paper-audit/tree/v0.4.0/skills/rs-paper-audit
使用 Python 3.10 或更高版本，补齐 PyMuPDF>=1.24 和 requests>=2.32。
如需核查 Excel 公式，再安装 openpyxl>=3.1。
```

## 常用指令

**单篇核查**

```text
$rs-paper-audit 核对这份 PDF 里的卫星产品与观测年份是否相符。
根据混淆矩阵复算分类精度，与摘要中的数值对照。
```

**数据来源核查**

```text
$rs-paper-audit 核对论文中的验证样本数能否得到所报精度。
检查补充表中的随机函数，区分抽样、模拟与论文声称的实测数据。
```

**作者追踪**

```text
$rs-paper-audit 检索【单位】的【姓名】发表的论文，遇到同名先让我确认。
逐篇核查开放全文，列出需要我补交的 PDF。
```

**跨论文比对**

```text
$rs-paper-audit 比对这个文件夹里研究不同地区或年份的论文。
找出相似的地图和数值序列，检查是否来自同一数据源。
```

作者追踪按需查询 OpenAlex，收录可能不全。数值差异、随机函数和图文相似都需要结合原始材料复核，不能单独认定科研不端。
