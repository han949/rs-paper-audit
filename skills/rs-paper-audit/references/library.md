# 作者与本地论文批量操作

Python 3.10+。安装 pymupdf>=1.24 和 requests>=2.32。使用技能目录下 scripts/library.py。所有批次使用仓库外的空路径。脚本不接收登录凭据，不向检索平台上传本地稿件。公开接口有配额限制，按需在本机设置 OPENALEX_API_KEY，勿写入代码或清单。

~~~sh
python scripts/library.py OUT1 --paper "10.xxxx/xxxx" --by "目标作者的姓名"
python scripts/library.py OUT2 --paper "完整公开题名" --by A123456
python scripts/library.py OUT3 --name "作者姓名" --institution "机构全称"
python scripts/library.py OUT4 --author A123456
python scripts/library.py OUT5 --paper "10.xxxx/xxxx" --single
python scripts/library.py OUT6 --pdf paper1.pdf paper2.pdf /path/to/pdfs
~~~

- 有种子 PDF 时默认本地审查。用户明确要求扩展作者时，在本地核对题名和 DOI，仅用已公开标识检索。中文姓名、机构英文署名和更名需在论文首页或 ORCID 验证，不要按拼音猜人。
- --paper 支持 DOI、W 编号或精确题名。多作者需要 --by 指定公开署名或 A 编号。省略 --by 且多位作者时仅输出 candidates.json。题名不唯一输出 paper_candidates.json。--single 只处理该篇。
- 姓名与单位在 OpenAlex 匹配。候选冲突时先看 candidates.json，用单位历史、种子文献、ORCID 和合作作者消歧。仍有歧义时请用户指定 A 编号，禁止把候选记录合并。--author 按所给 OpenAlex 作者标识分页，默认遍历到末页，不做题名学科过滤。--metadata-only 仅清点，--limit N 限本次作者列表返回数（另保留种子论文）。summary.json 的 listing_error 非空意味着清单不完整，finished 表示流程结束。平台索引可能漏收、拆分或误合并，检查作者身份，不声称覆盖本人全部成果。
- library.csv 为清单，manual.csv 为需补件或核实的条目，queue.json 包含本地文件与指纹。按 DOI 或作品 ID 去重，PDF 按 SHA256 识别重复。只尝试公开 HTTPS 的 OA PDF 链接，每份最大 80 MiB。403、限流、落地页、版本不符和没有开放记录都不能推断必须付费。请通过用户合法取得的 PDF 另建 --pdf 批次；不可规避访问控制。未入库的本地文件以文件名标识，不自动关联作者。
- 按 [全文与跨论文协议](fulltext.md) 复核 links.md 和 links.json。初筛生成 review-queue.md、leads.json 和逐篇 triage.json。先检查全文与条目是否对应，再读候选页。对每个已索引条目执行 SKILL.md 的单篇流程，在其 folder 中写 case.json，顶层 sha256 必须等于 queue.json 记录；运行 python scripts/screen.py OUT 后复核报告并逐篇写 review.md。未生成 case 的条目保持待核查。用独立统计列出记录数、可读全文、需补件、真正完成核查数，列出未完成原因。
- 如有经授权的本地样本清单，运行 python scripts/samples.py samples.csv samples-result.json。UTF-8 CSV 的 split 为 train/test/validation，可选 sample_id、site_id、tile_id、scene_id、image_hash、lat、lon、label_source。坐标须为同基准经纬度。共享 ID 前先确认按全库唯一编码。只输出交集数量。
