# D1 实时数据目录审计

2026-12-18（UTC）已完成平台 dataset 分页目录，字段实查按用户后续要求停止进一步平台拉取，后续研究专注广州服务器数据库内的因子和结果。本目录是本轮已经获取的数据分母与现场样本，便于和数据库中的字段覆盖对照。

## 证据范围

- 平台数据坐标由 cnhkmcp get_platform_setting_options 验证，共 29 个 D1 EQUITY 坐标，含 ALL/LARGE、ALL/MEDIUM、ALL/SMALL 3 个合成坐标。dataset 和 field 目录通过仓库 BrainAuthSession 的 GET /data-sets、/data-fields 读取。无模拟、提交、PC/check 或线上配置写。
- 29 个坐标的 dataset 全量分页均达到接口 count，共 5,383 个坐标 × dataset。17 个实时 category，逐 dataset 返回的 fieldCount 加总为 1,055,997，此数包含同 dataset/field 在不同地区和 Universe 的重复计数。它是目录声明数，只有逐页字段核验过的集合才有直接字段 ID 清单。
- EUR/TOP1200 已读取 103 个 dataset 的字段，101 个成功完整分页、1,813 个坐标 × dataset × field 唯一条目，此 101 个 dataset 的字段接口声明 count 均与 dataset 目录 fieldCount 一致。另两个 dataset 因 429 未完成，其他未分页 dataset 均为 NOT_RUN。
- 共 133 条分页任务回执，包含 3 次最终 HTTP 429，其中 GLB/MINVOL1M dataset 首轮未完成而续查达到138/138；EUR/TOP1200 的 other546、sentiment7 字段未重试。每页上限 50。服务返回 count + results，不提供 next，故按实际条目数和 offset 验收。
- 逐 dataset 完整枚举全部坐标的字段至少需要约 24,500 次 GET。用户已指定查看广州数据库因素即可，现场读取于该阶段停止。未枚举字段不可凭 dataset 声明或名称推断具体 field ID、类型或实测状态。

## 坐标总览

| Region | Universe | Dataset（完整） | 目录声明 fieldCount | Category | 字段已完整核对 Dataset | 分页字段数 |
|---|---|---:|---:|---:|---:|---:|
| ALL | LARGE | 139 | 30,300 | 14 | 0 | 0 |
| ALL | MEDIUM | 139 | 30,300 | 14 | 0 | 0 |
| ALL | SMALL | 139 | 30,300 | 14 | 0 | 0 |
| AMR | TOP600 | 203 | 23,096 | 16 | 0 | 0 |
| ASI | MINVOL10M | 158 | 23,512 | 16 | 0 | 0 |
| ASI | MINVOL1M | 158 | 23,512 | 16 | 0 | 0 |
| ASI | TOP500 | 158 | 23,512 | 16 | 0 | 0 |
| CHN | TOP2000U | 75 | 17,013 | 12 | 0 | 0 |
| DEU | TOP500 | 172 | 20,012 | 16 | 0 | 0 |
| EUR | TOP1200 | 173 | 35,225 | 14 | 101 | 1,813 |
| EUR | TOP2500 | 173 | 35,225 | 14 | 0 | 0 |
| EUR | TOP400 | 173 | 35,225 | 14 | 0 | 0 |
| EUR | TOP800 | 173 | 35,225 | 14 | 0 | 0 |
| EUR | TOPCS1600 | 173 | 35,225 | 14 | 0 | 0 |
| GBR | TOP700 | 177 | 18,295 | 16 | 0 | 0 |
| GLB | MINVOL10M | 138 | 26,179 | 13 | 0 | 0 |
| GLB | MINVOL1M | 138 | 26,179 | 13 | 0 | 0 |
| GLB | TOP3000 | 138 | 26,179 | 13 | 0 | 0 |
| GLB | TOPDIV3000 | 138 | 26,179 | 13 | 0 | 0 |
| HKG | TOP500 | 203 | 21,966 | 15 | 0 | 0 |
| HKG | TOP800 | 203 | 21,966 | 15 | 0 | 0 |
| IND | TOP500 | 141 | 12,505 | 15 | 0 | 0 |
| KOR | TOP600 | 185 | 24,468 | 15 | 0 | 0 |
| USA | TOP1000 | 286 | 75,926 | 16 | 0 | 0 |
| USA | TOP200 | 286 | 75,926 | 16 | 0 | 0 |
| USA | TOP2000 | 286 | 75,926 | 16 | 0 | 0 |
| USA | TOP3000 | 286 | 75,926 | 16 | 0 | 0 |
| USA | TOP500 | 286 | 75,926 | 16 | 0 | 0 |
| USA | TOPSP500 | 286 | 74,769 | 16 | 0 | 0 |

## 17 个平台类别

analyst, broker, earnings, fundamental, imbalance, insiders, institutions, macro, model, news, option, other, pv, risk, sentiment, shortinterest, socialmedia. 类别 ID 来自平台 metadata，dataset ID 前缀和 field 名称不能准确判定类别。各坐标的真实类别集合不同。

## 本地证据文件

- [D1 实时坐标](D1实时坐标.json) 保存实时 Region、Universe、Neut 选项。
- [数据集完整目录](数据集完整目录.csv) 每个坐标 × dataset 一行，保留 data category、coverage 和 fieldCount。
- [逐坐标分类目录](逐坐标分类目录.csv) 对 Region × Universe × Category 聚合，标注字段声明数及分页证据。
- [已分页字段](已分页字段.csv) 仅已实际获得的字段 ID 及类型/coverage，不包含范围外推。
- [分页回执](分页回执.jsonl) 保留时刻、count、实际唯一行数、页数及失败原因。
- 旧目录补充来源 `data/job_os/metadata/*.json` 为 12 月 4 日至 7 日回填或重点集合的快照，各文件 source 字段标明范围。用于旧实验定位，不能替代本轮平台声明总量。

## 如何与广州因子库结合

数据库命中应通过 region/universe/delay/dataset/field 五维精确合并到平台目录。分子用已识别字段和 dataset 的实际已完成回测，字段集合在当前目录中未被直接枚举时，以已知 dataset 声明数作为参考分母并标注不可核对交集，不能直接判“当前仍可用”。阶段计数严格区分发单、完成、可观测、胜出、通过终检。

## 后续需要重新全目录审计时

本轮已按最新范围停止线上遍历，以下是可复用的只读工具入口。如未来再次授权目录读取，先将该目录的 D1实时坐标.json 复制为输出目录 options.json，再运行 `python scripts/analysis/factor_catalog_audit.py --output .scratch/factor_research_audit_20261218/catalog --workers 2 --datasets-only`。后续字段审计可在同一目录使用 `--jobs-file <JSON文件>`（数组元素为 [region,universe,dataset]），或省略 --datasets-only 全量续跑。脚本仅通过 GET 分页，依 `progress.jsonl` 跳过完整任务；部分重复行下游按坐标/dataset/field 主键去重。优先使用用户授权的重点清单及低并发。
