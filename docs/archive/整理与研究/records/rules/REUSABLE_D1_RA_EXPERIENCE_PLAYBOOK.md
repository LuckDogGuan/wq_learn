# WorldQuant BRAIN D1 RA 可复用筛选、提效与降 PC 经验手册（2026-12-18 续订）

本手册作为历史 RA 研究规则、工程踩坑与模板出处入口。当前综合知识以 [因子研究知识库](../../../../整理与研究/因子研究经验/README.md) 为主，现行运行规则以仓库 AGENTS、[运行配置](../../../../../goal/run_config.json) 及引擎实际代码为准。旧 [reusable_experience_rules.json](../../../../../wq_research_v2/config/reusable_experience_rules.json) 是既有程序配置，本轮资料归并未改变其代码或配置；若其中历史定义与当前 AGENTS 不一致，按现行规则研判。

## 1. 研究资料入口与证据口径

- 80% 优先王哥 Skill、Top100 顾问与管理员原创，20% 普通论坛按需补充；原帖归属与旧 5:5 模板来源治理见 [分方向与模板治理](../../04_分方向优化与模板.md)。
- [成败经验及反例库](../../../../整理与研究/因子研究经验/成败经验与反例库.md) 合并最新优化台账、广州父子对照、旧爬山的前后指标和本文件独有历史样本，再按 [地区/类别经验](../../../../整理与研究/因子研究经验/地区研究) 跟踪。历史 SC/PC 值、标签和某个 hard PASS 必须按当前终检与池状态重新复核。
- [算子知识库](../../../../整理与研究/因子研究经验/算子知识库/等级权限.md) 以实际账号 Gold 查询与项目约束判断权限。旧文档曾支持的其它算子、前置 rank 倾向及层序一律经 [真实换层对照](../../../../整理与研究/因子研究经验/严格换层对照专项.md) 验证。

## 2. 四阶段实验与交付

| 阶段 | 运行口径与观察 |
| --- | --- |
| 阶段 1–2 | D1、初始 SUBINDUSTRY/decay=0；阶段2+ MaxTrade ON。方向按经济假设选，CHN 需成本证据。初筛阈值可依地区×Universe×Category 漏斗动态调整，已观察弱样本保留并统一复筛。 |
| 阶段 3–4 | FULL、MaxTrade ON，固定字段和其余参数，每次优先只动一个可归因轴。目标针对真实失败项，Double-2 优先从 Sharpe、Returns、Turnover 拐点切入。 |
| 正式交付 | RA 0-FAIL、SC≤0.60、候选池正交<0.68、PC<0.70；合格同簇以 Margin 选代表，其余按 AGENTS 记录 SC_PASS 等状态。历史 0.60<SC<0.70 且 PC<0.70 的候选仅 SC60_BACKUP，新运行不放宽 SC。PPA 单独检查，历史 PC 的规则豁免不能替代当前 PC 门槛。 |
| 调度与提交 | 由当前 JobOS 方案和现行规则执行。GLB 单区 3×6；其余按当前槽限与批限。PC 独占，simulator 和 check/submit 互斥；正式提交仅按用户明确列 ID 的 JobOS submission-plan 授权方案。 |

旧版 POOL_B/POOL_A/POOL_S 固定初筛阈值与 8×4 宽筛是 2026-11/12 研究时的背景，不覆盖当前动态分组和 GLB 槽配置。具体实验、预检、重复模板和验收参见 [待验证实验清单](../../../../整理与研究/因子研究经验/待验证实验清单.md)。

## 3. 旧降换手、提效与降 PC 经验迁移

Fitness = Sharpe × sqrt(abs(Returns)/max(Turnover, 0.125))。换手降至12.5%后，换手分母保持不变，但仍会影响交易成本及 Margin。可分别测试设置层 decay/MaxTrade/truncation、中性化、时序平滑 ts_mean/ts_decay_linear、hump、合法目标换手算子（lambda_max≤1）、分布重塑或按条件给不同组平滑。若位于 [0,1] 排名后，ts_decay_linear 的 dense 参数需注意缺失规则，中心与门控条件必须分别验证。实际效应及反例统一记录于新 [成败库](../../../../整理与研究/因子研究经验/成败经验与反例库.md)。

旧 IMP-01 差流动性子池、IMP-02 正交/中性化降 PC、IMP-03 多轴失败与 IMP-04 跨地区数据覆盖均已迁移。原实验定位留存如下：

- IMP-01 EUR/model25：6XG8AOVP；宽池门控子池改善；未知字段不得照套 adv20>.40。
- IMP-02 组合前后中性/分组/第二腿例 RR53xm10、vRYqEALz、9qGvelwo、vRYqEZja；PC 曾 .946→.615，但多环节变化不能归因单一算子；当前资格待复核。
- IMP-03 S3-r2-USA-PSD (xAl6rxYw) 同时改3轴出现 S1.51→.77，原纠偏 S3-r3-USA-PSD-SINGLEAXIS。
- IMP-04 EUR/TOP2500/model238 (kq87w6vO) S1.50/PC.6349，USA 同集48条最高S.61。

此处表内含 adv20、returns 或不同字段的模板均须验证实际数据类别、域和签名。先保障≤2类别再进入新实验。

## 4. 历史标准模板出处表（表达式仅示意）

| 模板 ID | 归属与作者 | 精确表达式骨架 | 经济含义与适用场景 |
| --- | --- | --- | --- |
| `RA-ADM-01/02` | `ADMIN_ORIGINAL` (`WL13229`) | `(reverse) group_zscore(ts_mean({x}, 22), subindustry)` | 22 日月度平滑细分行业标准分，低换手保 Margin，适合基本面/慢模型 |
| `RA-ADM-03/04` | `ADMIN_ORIGINAL` (`WL13229`) | `(reverse) group_rank(ts_decay_linear({x}, 10), subindustry)` | 10 日线性衰减前置（规避 `dense=false` 拉偏），适合中频量价/持仓 |
| `RA-TOP-01/02` | `TOP100_2026Q4` (`SZ83096 #47`) | `(reverse) group_rank(ts_zscore(ts_mean({x}, 5), 66), subindustry)` | 5 日去噪 + 66 日时序 Z 值冲击，`USA/price_signal_dl` `Sh=1.51/2Y=2.89` 冠军骨架 |
| `RA-TOP-03/04` | `TOP100_2026Q4` (`LD22811 #13`) | `(reverse) group_zscore({x}, industry)` | 1 算子原汁行业标准分，`EUR/model25` `Sh=3.16–3.33` 冠军骨架 |
| `S3PC-DUAL-ACC-CI` | `TOP100 + ADMIN` (`ZS59763 + WL13229`) | `if_else(rank(adv20)>{cut}, group_zscore(min(rank(A), rank(B)), group_cartesian_product(country, industry)), 0)` | 降 PC + 救 Sub-Uni 联合冠军（`RR53xm10 PC=0.6599`, `vRYqEZja PC=0.6688`） |
| `S3PC-SP2-CI` | `TOP100_2026Q4` (`SZ83096 #47`) | `if_else(rank(adv20)>{cut}, signed_power(group_zscore(A, group_cartesian_product(country, industry)), 2), 0)` | 非线性分布重塑压 PC 冠军（`vRYqEALz Sh=2.24, PC=0.6218`, `pwWX2xNb PC=0.6806`） |
| `S3PC-VNEUT-CI` | `ADMIN + TOP100` (`WL13229 + ZS59763`) | `if_else(rank(adv20)>{cut}, vector_neut(group_zscore(A, group_cartesian_product(country, industry)), rank(B)), 0)` | 剔除拥挤/动量暴露压 PC 冠军（`9qGvelwo PC=0.6146`, `gJrA5OlJ Sh=2.21, PC=0.6433`） |

---

## 5. 历史工程故障证据与现行入口

以下为旧版本工程复盘，保留数据、缺陷来源和代码定位，作为排障线索而非当前调度指令。

1. 当时账号日上限记录 5,000、旧 Alpha0 活动曾有免额，4,500/天是历史目标；当前额度、免费活动及可开工作池应实时读取，不沿用旧数值。历史波次屏障、多线程同毫秒抢发、拉取子结果未释放槽位、旧目标3,000四因素使吞吐曾约1,300/天。后续流水线采用滚动补槽、POST错峰、任务完成及时释放、独立拉取；记录曾有 USA140s/EUR177s 的延迟，吞吐约450–650 FULL/h。现在只通过实际时段测量估算。
2. 旧版 ledger_store.py 的 INSERT OR REPLACE 覆盖 COMPLETED_FULL 问题已通过不可变状态保护修复。旧任务重启、去重与 reconciliation 保留 COMPLETED_FULL/RESULTS_UNOBSERVED；当前 transient 对账最多一次只读，严禁盲目重发。
3. 600秒 EUR 批量 STATISTICAL/FAST/SLOW_AND_FAST 停滞、GLB 大组双腿及回归等资源问题为特定期间的历史观察，不能一概认定某个中性化或算子经济无效。按当前资源控制、批次状态与结果观察分析。旧 poll timeout、撤销僵尸的实现和重试参数在 auth_session.py / sim_runner.py 的当前代码中复核，勿直接照抄历史 240s/900s 或多重发参数。
4. 旧 Audit #2 发现并发 PC 短轮询加剧饥饿与 /check 429，改串行按 Retry-After 后当批11/11返回结果。现行 PC 独占 max_slots=1，先排空本地和广州模拟再运行，空200进入 PENDING_PC_COMPUTING，执行时窗遵 AGENTS。
5. 旧 Audit #3 中 EUR 2 并发 VECTOR 曾见约58% ERROR/停滞；USA MATRIX 完成88–100%。当时调整地区配额 EUR:1、USA:3 并修复空体边界错误；当前不是固定旧配额。技术结果未观测与因子失败分帐。
6. 旧 Audit #4 机构基本面/盈利预测与冷集对照具体 Alpha、收益和反例已转入 [成败经验与反例库](../../../../整理与研究/因子研究经验/成败经验与反例库.md#从旧经验手册与六方向治理补入的独有历史线索)，相关性、动态字段及优惠状态由当前平台证据更新。
