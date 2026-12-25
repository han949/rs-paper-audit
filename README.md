# RS Paper Audit · v0.2.0

面向中英文遥感分类及变化制图论文的证据核查 Skill。由具备 PDF 阅读能力的 AI Agent 提取论断和判读验证设计，Python 离线检查产品属性、计数矩阵、样本总数及指标变化。无需单独配置模型 API。脚本单独读取 PDF 时只生成页索引，不能独立完成审稿。

## 快速开始

将 [skills/rs-paper-audit](skills/rs-paper-audit) 整个目录复制到 Codex 的 ~/.codex/skills/ 下。使用 Python 3.10+。PDF 索引依赖 PyMuPDF，数值核查只用标准库。原页可用 Poppler 渲染。

~~~sh
python -m pip install "pymupdf>=1.24" "requests>=2.32"
python skills/rs-paper-audit/scripts/audit.py skills/rs-paper-audit/references/example.json ../review-output/demo
python -m unittest discover -s tests
~~~

新会话中输入「请用 $rs-paper-audit 审查这篇遥感论文，给出原页证据、复算过程和需要补充的材料」，附 PDF。也可手工运行两步。

~~~sh
python skills/rs-paper-audit/scripts/audit.py paper.pdf ../review-output/paper
# 按协议读原页制作 ../review-output/paper/case.json
python skills/rs-paper-audit/scripts/audit.py ../review-output/paper/case.json ../review-output/paper
~~~

输出 index.json、逐页文本、report.md、findings.json。模型另写 review.md。[字段协议](skills/rs-paper-audit/references/protocol.md) · [模拟输入](skills/rs-paper-audit/references/example.json) · [模拟报告](examples/report.md)

## 作者检索、开放获取与自交 PDF

[使用手册](skills/rs-paper-audit/references/library.md) · [风险清单与原始来源](skills/rs-paper-audit/references/integrity.md)

~~~sh
python skills/rs-paper-audit/scripts/library.py ../batch1 --name "Full Name" --institution "University Name"
python skills/rs-paper-audit/scripts/library.py ../batch2 --paper "Article title" --by "Full Name"
python skills/rs-paper-audit/scripts/library.py ../batch3 --pdf /path/to/papers
~~~

按 OpenAlex 作者 ID 分页，未唯一匹配时输出候选。只下载公开 PDF，补件列表见 manual.csv。初筛定位原页和相同图像、长文本复用线索，后续由 Skill 逐篇提取、数值复算与复核。原稿、截图及审查记录仅存于工作仓库外。

## 范围

- 支持 GEE 的 COPERNICUS/S2、S2_HARMONIZED、S2_SR_HARMONIZED 、S2_SR 及 Landsat 5/7/8/9 C02 T1 L2。以 2026-12-25 查阅的 [GEE 目录](https://developers.google.com/earth-engine/datasets/catalog) 为基准。检查起始日（5/7 也查结束日）、集合级别及部分原生波段。未做本地影像可用性、云量或代码复现。
- 支持单次未加权计数的 OA、Cohen Kappa、分类别 PA、UA、F1、IoU。跳过权重不明、百分比及跨折矩阵。增幅检查同时核对百分点和相对百分比。样本同源不证明数据泄漏。
- 新增单类计数、参考轴诊断、跨章节一致性、回归指标约束、面积收支和转移矩阵核查。数值范围和重复陈述只提供有限证据。模型提取和判读可能出错，原页复核必不可少。禁止将异常直接解释为研究不端。
- private/、reports/ 默认排除在 Git 之外。所有真实论文、截图和审查记录均不得提交至 Git。原始调研及远期设想见 [设计草案](docs/调研与设计.md)，以当前协议为准。
