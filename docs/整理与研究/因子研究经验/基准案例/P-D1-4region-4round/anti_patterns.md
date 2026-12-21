# Anti-Patterns — P-D1-4region-4round

> **盲测禁看**。记录本会话中花了预算但无效、或会导致错误结论的方向与操作。

## 1. 筛选与证据类

| 反例 | 事实 | 结论 | 证据 |
|---|---|---|---|
| 把 QUICK 当终检 | 147 条仅 QUICK（n_checks=7）未跑 FULL | 必须 FULL 0-FAIL/0-BLOCK_WARN 才进入候选 | HANDOFF_20261216_140016 §2 |
| 沿用旧 SC/PC 标签 | 新 OS 入池会撞车；ake59101 因新 OS 从 0.472 升到 0.917 | 必须对齐最新 OS 池重算；SC 降不下来直接放弃 | HANDOFF_20261216_140016 §2 |
| 同族重复计数 | 邻近窗口/参数/重复执行只算一个证据家族；同族 corr 大于 0.60 只留 1 个 | 保留所有 locator 但不增加独立验证次数 | rules.jsonl#evidence-near-variants-one-family |
| 多轴同时改 | 一次更换 winsorize、group_zscore、分组轴、窗口，S 0.96→0.59 无法归因 | 固定字段/方向/设置后单轴对照 | INEFF-71; rule:workflow-change-interpretable-axis |
| 阻塞 Warning 伪 Useful | 3 条带阻塞 Warning 的伪 Useful（A1r1lzrd、0mNOmQw2、9q8NOpe2）被降 BLOCK_WARN | BLOCKING_WARNING_CHECKS 必须当 FAIL 处理 | HANDOFF_20261216_140016 §2 |

## 2. 策略与止损类

| 反例 | 事实 | 结论 | 证据 |
|---|---|---|---|
| 满 4 轮仍卡单一硬检继续投入 | ASI B-30 满 4 轮最优 2.46/1.10 仍卡 IS_LADDER_SHARPE=1.58 | 满 4 轮或连续两轮无改善即止损退库 | transcript step 873; INEFF-84 |
| 多集因子混拼 3-4 类 | LL82Y1EL 为 3 类、gJr5xGRe/pwWpnYKo/np6XlP13 为 4 类 | categories 大于 2 一票否决 | INEFF-87 |
| 高拥挤单集只调中性化/decay | GLB mdl110 PC=0.9875（ge70=1790）；USA IV SUBINDUSTRY PC=0.8764（ge70=770） | ge70 很大时直接止损或做严格 2 类正交融合 | INEFF-90 |
| GLB 多宇宙/多 VECTOR 混装 | Wave 1 GLB_B2 6/6 ERROR、Wave 6 12/12 OOM | GLB 每批不超过 4 条、单一 Universe、最多 1-2 个数据集 | INEFF-88 |
| 盲扫冷门集 | 约 80 条盲扫仅 4 条弱中信号，命中率低于 3% | 从高分/主题/已验种子出发 | INEFF-89; INEFF-95 |
| 低覆盖字段关 nanHandling | earnings_sent_matrix 50.6% 覆盖，关 nanHandling 后 RAM S=1.24-1.26 | 低覆盖字段严禁误改 OFF | INEFF-74 |
| 临界 EMEA 的 GLB 变体 | 6/6 双 2 但 LOW_GLB_EMEA_SHARPE 0.47-0.69 被拦 | GLB 精修必须核验 EMEA 子区 | INEFF-73; INEFF-76 |
| US_SHORT 重衰减 | d=3 S=2.13 → d=15-20 跌至 1.14-1.37 | 快衰减信号不能吸收 d 大于等于 10 的平滑 | INEFF-96 |
| 白天调 PC / 并发 PC | 13:00-15:59 CST 为跳过窗口；PC 需独占 1 槽 | PC 最后查、单槽独占、避开跳过窗口 | HANDOFF_20261216_140016 §3 |
