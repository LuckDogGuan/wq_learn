# AQP202612 筛选与平台回执

2026-12-07 11:22（北京时间），三条 USA D1 已提交 Alpha 的 `AQP202612` 标签和英文假设说明均已通过 BRAIN REST API 写入并回读。活动详情返回 `ACCEPTED`、`submissions=false`。活动于北京时间 2027-01-01 12:59:59 截止。[活动详情](https://api.worldquantbrain.com/competitions/AQP202612) · [比赛协议](https://api.worldquantbrain.com/competitions/AQP202612/agreement)

## 筛选

- `GET /users/self/alphas` 用 `stage=OS`、`settings.region=USA` 和 `settings.delay=1` 返回全部 31 条，均命中 `MATCHES_COMPETITION` 的 `AQP202612` 候选提示。按仓库门槛筛选已提交 Alpha 的留存指标，要求零 `FAIL`、`SC < 0.65`、`PC < 0.70` 和已记录的正相关性值，并排除永久禁用算子。16 条 Challenge 历史 Alpha 的 `prodCorrelation=0` 缺少可用 PC 证据。5 条通过初筛并进入等权组合比较。
- 拉取 `/recordsets/pnl`，将累计 PnL 差分为日 PnL、按各 Alpha 的 `bookSize` 归一，再在 2,494 个共同交易日等权合成。最终三条的 2014–2023 IS Sharpe 为 **2.928**，2022–2023 为 **2.433**，2023 为 **1.323**。三条日 PnL 的平均两两相关为 **0.375**，最大为 **0.582**。平台本次返回的候选 PnL 截止 2023-12-29，正式 AQP OS 得分待平台发布。
- 初筛组合中，含 `O0rqZ3aY` 和 `e71w5Qrl` 的最高 IS 组合为 `3.125`。平台在尝试追加 12 月标签时返回 `400`，指出单个 Alpha 只能有一个 AQP 标签，上一期结束后说明会锁定。回读确认失败请求未改写 `O0rqZ3aY`。剔除已绑定往期 AQP 的 Alpha 后，以下三条全部通过平台校验。后续月份应在组合排序前排除已绑定往期 AQP 的 Alpha。

## 写入与回读

| Alpha ID | 单条 IS Sharpe | SC | PC | Margin（bp） | 英文说明字符数 | PATCH / GET 验证 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `A10Ygvdl` | 2.28 | 0.6062 | 0.6212 | 12.39 | 858 | `200`，已绑定 |
| `3q936AEN` | 2.36 | 0.5481 | 0.6068 | 22.13 | 814 | `200`，已绑定 |
| `omYMxop5` | 2.03 | 0.2670 | 0.6762 | 4.94 | 754 | `200`，已绑定 |

三次 `PATCH /alphas/{id}` 均保留已有标签、表达式及别名。逐条 `GET /alphas/{id}` 确认 `competitions` 包含 `AQP202612`，并核对英文说明全文。按 `tag=AQP202612` 查询回读 **恰好 3 条**。11 月仍为 `e71w5Qrl`、`O0rqZ3aY`、`ZYoW7wMZ` 三条。写入当时的 12 月榜单字段为空。回测与正式 Alpha 提交调用均为 0。

2026-12-07 13:43（北京时间）复核榜单。全部 516 个账号先按已标记 Alpha 数分组，依次为 `3`、`2`、`1`、`4` 及以上各档，同档按用户 ID 升序。标满 3 条的 371 个账号中，`JG81923` 排第 136，前后为 `JD22421`、`JG98631`。现有接口只返回榜单名次、用户 ID、Alpha 数和学校及国家信息，未返回 OS Sharpe 或总分。[12 月榜单 API](https://api.worldquantbrain.com/competitions/AQP202612/boards/leader)

本机原始证据保存在 `data/aqp202612/`，包括筛选前库存 `inventory.json`、逐条 PnL、组合比较 `ranking.json`、写入前快照和最终 `readback.json`。
