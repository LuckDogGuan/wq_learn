# 路线② ASI D1 Power Pool 免额试跑

## 12:00 上海时间硬截止

- 本轮采用 `multi_region_matrix_v2` 的回测执行组件和 `ppa_d1_standalone` 筛选口径。范围固定为 ASI / MINVOL1M / D1、FULL、maxTrade ON，队列类型为 `UNUSED_ALPHA0`。
- 2026-12-03 上海时间 **11:52 关闭新派发，12:00 停止广州任务**。广州 systemd 一次性停止计时器已处于 waiting，服务设有绝对截止对应的运行上限，自动重启关闭，内存上限 512 MiB。
- 广州服务为 `worldquant-asi-ppa-alpha0-20261203.service`，结果写入独立的 `/root/worldquont/data/asi_isolated_ledger.db`。原 EUR 队列已暂停。广州通过原生 OpenSSH 与 SCP 部署。
- 队列共 56 条，其中首批 4 条通过 BRAIN MCP 发出，广州从第 2 批接续 52 条。每批最多 4 条，ASI 单槽。如果广州累计 24 条完成后仍无 PPA 硬筛通过，提前收口。

## 免额字段和母版

只使用当日 BRAIN API 在相同坐标确认 `alphaCount=0` 的 16 个 `multifactor_return_pred` 字段。字段覆盖率 95.35%–95.73%，日期覆盖率 62.60%。所有候选均为单数据集、2 个经济字段和最多 6 次计入 PPA 的算子调用。

母版是已在同坐标跑过 FULL 的 `gJrv222v`、`xAlMZZZJ`、`2rGPkvXY` 和 `E5m3926J`，原始 Sharpe 为 1.46–2.25，日本子市场检验通过。母版均有稳健性短板。本轮保留原表达式结构及回测设置，每条只替换一个字段。56 条均通过 AST、免额纯度和广州主台账指纹去重。

## 首批结果

BRAIN 多回测 `1u543C9gr56kc5LRjvKsrlL` 返回 4 条 FULL 结果，PPA 硬筛通过 0 条。4 条均未通过稳健子池收益检查，其中 2 条同时未通过日本子市场检查。Sharpe 最高为 `qM5VWMY2` 的 1.76，Margin 约 15.97 bp。广州第 2 批已收到 HTTP 201 并返回进度地址。

PPA 硬筛使用 Sharpe ≥ 1.0、换手 1%–70%、子池和日本稳健性。主题匹配及 PPAC 以实测为准，待确认的结果仍为待判。

批次清单、首批检查和路线覆盖分别保存于 [manifest.json](../../../../data/exports/asi_d1_alpha0_ppa_20261203/manifest.json)、[pilot.json](../../../../data/exports/asi_d1_alpha0_ppa_20261203/pilot.json) 和 [route2_run.json](../../../../data/exports/asi_d1_alpha0_ppa_20261203/route2_run.json)。

独立复核由 DSH `dsh-opencode-go/deepseek-v4.1-flash` 完成。母版核验 `hub-38-mx6vl1kt`，163,956 输入和 39,207 输出 token。队列与 PPA 口径核验 `hub-39-mx6vl1mc`，146,955 输入和 25,097 输出 token。两任务只读。
## 10:04 首轮收口与失败归因

广州服务于 10:04:45 正常退出。首批 4 条加广州 24 条共完成 28 FULL，技术错误、缺结果和 PPA 硬筛通过均为 0。原清单剩余 28 条未发。28 条均未通过稳健子池收益，19 条同时未过稳健子池 Sharpe，15 条未过日本子检，9 条仅差稳健收益。

固定 `short_term_regime2_60d_single_quantile_pred`、替换分析师分支的 14 条里，13 条通过日本子检，9 条通过稳健子池 Sharpe。替换 Regime 一侧的 14 条两项均未通过。该对照只支持当前 `multifactor_return_pred` 模板族内的排队优先级。28 条的主题和 PPAC 均为 PENDING。最高 Sharpe 为 `3qGJXRMz` 的 2.49，两项稳健检验均失败。

`A1LENmww` 的稳健收益为 4.77%，门槛为 5.41%，差 0.64 个百分点。稳健 Sharpe 1.62/1.55，日本 1.18/1.00。根据 [官方 ASI/D1 Workshop 03](https://support.worldquantbrain.com/hc/en-us/community/posts/45233242695703) 的单项修复建议，优先测试截断 0.05 与 0.04。以稳健收益绝对值和保留比例共同判断改善，保留日本检验与稳健 Sharpe。之后按 [王哥稳定性参考](<C:/Users/31186/.gemini/config/skills/worldquant-brain-cyber-game-king/references/distilled_profiles/01-writings.md>) 分开测试中性化和 Decay。历史通关式 `akR2rQr9` 含 `pv1/adv20`，本坐标 API 当前返回 `alphaCount=68324`，不进入免额候选。

## 10:54 连续筛选恢复

用户要求取消无通过早停。广州续跑保留 ASI / MINVOL1M / D1 / FULL、`UNUSED_ALPHA0`、ASI 单槽和 12:00 硬停。9 个单项失败母版及其 4 个经济字段已复核，字段当日仍为 `alphaCount=0`。共 87 条通过 AST、免额验证和两个台账查重。每条保留原表达式，仅改截断、中性化、Decay 中一项。每个平台并批上限 8 条，首批 8 条于 10:54:12 获平台 HTTP 201。广州 `resume.log` 与独立台账持续记录结果。11:52 结束新派发，12:00 由原定时器停止任务。

## 10:59 按字段早停与备用队列

保留早停并按字段执行。每个字段累计 24 条新的 FULL，仍无 PPA 硬筛通过，且其最佳稳健收益缺口较已知母版无改善时，停止该字段的剩余试验，接续下一已核验的免额字段。整个任务继续推进到 11:52 停发和 12:00 硬停。

SCP 部署 `resume_v2.py` 与 `resume_v2.json`。广州核验 92 条待发候选及备用字段，并从原进度地址接管已发的 8 条。新服务为 `worldquant-asi-ppa-alpha0-20261203-v2.service`，唯一停止计时器已切换至 `worldquant-asi-ppa-alpha0-20261203-v2-stop.timer`，触发时刻仍为上海时间 12:00。继续使用独立台账。

本轮用户提供的国家市值门控含 `pv1/cap`，BRAIN 字段 API 在同坐标返回 `alphaCount=91000`。此表达式未进入免额清单。

独立复核由 DSH `dsh-opencode-go/deepseek-v4.1-flash` 完成。结果聚合 `hub-43-mx6yg7mf`，62,432 输入和 31,622 输出 token。王哥与管理员资料核验 `hub-42-mx6yg7j2`，130,873 输入和 18,423 输出 token。两任务均为只读。

截至 11:03:34，续跑首批 8 条全部完成，叠加首轮共 36 条 FULL，PPA 硬筛通过 0 条。续跑首批均仅在稳健收益失守，缩紧截断至 0.05 或 0.04 后，稳健收益、Sharpe 和 Margin 与对应母版相同。平台回读 `Jj3rWqXn` 确认截断已生效为 0.04 的设置值，稳健收益仍是 4.77% / 5.41%。下一批 `RESUME-B-01` 已于 11:02:55 获 HTTP 201，8 条在途。

## Category / Pyramid 核验

按 BRAIN 原始 `MATCHES_PYRAMID` 判定。官方术语表列出的 `country`、`exchange`、`currency`、`market`、`sector`、`industry`、`subindustry` 不新增 Pyramid Category。`ts_backfill` 和 `group_backfill` 的 Genius 豁免适用于算子统计。官方单数据集文档另明确 `inst_pnl` 和 `convert` 隐式使用 `pv1`。

平台回读 `vRY0Wdva` 命中 `ASI/D1/MODEL`。同一模型骨架加 `rank(cap)` 门控的 `ZYXknqwj` 命中 `ASI/D1/MODEL` 和 `ASI/D1/PV`。把 `cap` 放在 `densify(bucket(rank(cap), ...))` 分组里的 `rK0gRjWa`，也命中 `USA/D1/MODEL` 和 `USA/D1/PV`。

[官方术语表](https://support.worldquantbrain.com/hc/en-us/articles/4902349883927-Click-here-for-a-list-of-terms-and-their-definitions) · [BRAIN 单数据集规则](https://platform.worldquantbrain.com/learn/documentation/consultant-information/single-dataset-alphas)

## 11:14 截止改为 12:50

按用户最新指令，上海时间 **12:42 关闭新派发，12:50 硬停**。广州仅保留 `worldquant-asi-ppa-alpha0-20261203-1250-stop.timer`，已核验下一次触发为 12:50。新服务续查在途的 `RESUME-B-02` 8 条，103 条通过预检的候选继续按字段筛选，单字段早停条件维持 24 条 FULL 后核验。

## 13:13 收口复核

时间均为上海时间。本次坐标为 ASI / MINVOL1M / D1 / FULL，独立台账全部使用 `UNUSED_ALPHA0`。汇总包含首批 BRAIN MCP 回执 4 条和广州独立台账 142 条。广州 142 个独立指纹，合计获得 130 个不同的 Alpha ID。

| 阶段 | 已发 | FULL 完成 | 未观测 | PPA 硬筛通过 |
| --- | ---: | ---: | ---: | ---: |
| 首轮，MCP 首批与广州 02–07 | 28 | 28 | 0 | 0 |
| 续跑接管前已送平台，RESUME-01、B-01、B-02 | 24 | 16 | 8 | 0 |
| 12:50 配置启动后新增，C-01–C-13 | 94 | 86 | 8 | 0 |
| 合计 | **146** | **130** | **16** | **0** |

- 最后一批在 12:12:30 发出，最后一个结果于 12:18:31 完成，服务随即正常退出。12:50 停止计时器按时触发，目标临时服务已退出并卸载，停止命令因此返回 `NOTINSTALLED`。13:13 检查时 ASI 运行服务、在途和排队均为 0。
- 12:50 配置预检候选 103 条，实际新发 94 条。续跑期间 `analyst_60d_single_quantile_pred` 累计 24 条 FULL，PPA 硬筛 0 通过，最佳稳健收益缺口仍为门槛的 13.93%，触发单字段早停。C-09 起继续其他字段。按原计划与当前指纹重新验收，9 条未发候选均属于该早停字段。
- `RESUME-B-02` 和 `RESUME-C-01` 各 8 条停滞在进度 35% 达 360 秒，分别对账一次，均记录为 `RESULTS_UNOBSERVED`。C-01 日志另有平台取消确认。广州 22 次 `POST /simulations` 均返回 HTTP 201，响应额度头均为 5000/5000。未观测任务保留原指纹。
- 130 个结果全部达到 Sharpe ≥ 1.0 和换手 1%–70%。稳健子池收益失败 130 条、稳健 Sharpe 失败 33 条、日本子检失败 18 条，失败项可重叠。96 条只差稳健收益。130 条的 ASI 主题匹配与 PPAC 初始回执均为 `PENDING`，新增 `PPA_Useful` 为 0。

### 单变量与近线候选

对 C 阶段参数变体逐条与对应母版比较原始检查值。24 条仅改截断的试验，稳健收益和门槛差均无变化。33 条仅改 Decay 的试验，24 条稳健收益提高、7 条门槛差缩小，两项同时改善为 0。16 条仅改中性化的试验，5 条两项同时改善。本节比较针对本次母版与参数范围。

| Alpha | 对应母版 | 稳健收益实际值 / 门槛 | 差距 | 稳健 Sharpe 实际值 / 门槛 | 日本 Sharpe |
| --- | --- | ---: | ---: | ---: | ---: |
| `YPlY3Aow` | `2rGPkvXY` | 4.52% / 4.91% | 0.39 个百分点 | 1.48 / 1.41 | 1.10 |
| `wpNWkvY1` | `xAlMZZZJ` | 5.16% / 5.68% | 0.52 个百分点 | 1.71 / 1.64 | 1.36 |

两条候选均经平台回读，只把母版中的分析师字段替换为 `analyst_signal_120d_quantile5`。各自的稳健收益缺口由 0.75、0.86 个百分点缩小到 0.39、0.52 个百分点。同期稳健收益实际值由 4.82%、5.21% 降至 4.52%、5.16%，需同时保留差距和绝对值判断。

核对依据为广州 `asi_isolated_ledger.db`、`resume_1250.log`、systemd journal、首批 `pilot.json` 及上述 Alpha 的实时详情。

另派两项 DSH 只读交叉核验，模型为 `dsh-opencode-go/deepseek-v4.1-flash`。截至 13:20，派发与停机核对 `hub-45-mx73ow7w` 仍在运行，已观测 90,389 输入与 14,194 输出 token。筛选漏斗核对 `hub-44-mx73ow40` 仍在运行，已观测 45,873 输入与 12,580 输出 token。以上正文依据主线程直接核验的原始记录。

## 2026-12-04 上午复跑突破与华子哥插件（WebDataScope）多数据集轮动升级

- **11:11–12:51 CST 上午免额成果**：独立台账 `/root/worldquont/data/asi_isolated_ledger.db` 新增 `59` 条 `COMPLETED_FULL`（零常规日额消耗），并在 `multifactor_return_pred` 上获得**首条 ASI `0-FAIL` 突破因子 `9qGe075d`**（`SLOW_AND_FAST`, `decay=5`, `maxTrade=ON`, `Sh=2.09`, `Fit=1.08`, `TO=11.84%`, `Margin=5.61bp`, `ROBUST_UNIVERSE_RETURNS 3.08%/2.99% PASS`, `ROBUST_UNIVERSE_SHARPE 1.90/1.88 PASS`, `LOW_ASI_JPN_SHARPE 1.05/1.00 PASS`, 本地 `105-OS ASI RA SC = 0.4429 < 0.65 PASS`），待下一次无回测错峰窗口单线程（`max_slots=1`）补拉 PC 并自动 `PATCH`。
- **弱集淘汰**：`predictive_starmine` 实测 `16 COMPLETED_FULL` 最高 `Sh=0.61` 且伴随 `48` 条超时未观测，永久移出路线②轮动池。
- **华子哥插件（`WebDataScope-1.0.6`）+ 实时 API `alphaCount==0` 多数据集轮动升级**（脚本：[asi_route2_resume_20261204.py](../../../../wq_research_v2/scripts/asi_route2_resume_20261204.py)，单测：[test_asi_route2_resume_20261204.py](../../../../wq_research_v2/tests/test_asi_route2_resume_20261204.py) `6/6 PASS`，全量扫描：[asi_route2_wds_alpha0_fullscan_20261204.json](../../../../data/asi_route2_wds_alpha0_fullscan_20261204.json)）：
  - 基于 `wds_adapter.compute_region_d1_gaps("ASI")` 四差距（Blue Ocean / Sweet Spot / Sharpe Gap / 非垄断中性化）+ `FieldScreener` 黑名单（拦截 `JX79797` 全局黑名单及 `JX14975` ASI 近 2 年缺失黑名单如 `other36`）+ 实时 `/data-fields?alphaCount=0` 核验，将原 5 个数据集扩充并升级为 **14 个高质量 `ASI / MINVOL1M / D1` `alphaCount==0` 数据集轮动池**（12 个 `cov>=0.75` 主力 + 2 个 `cov>=0.50` 备选）：
    1. `multifactor_return_pred`（`model`, `cov=0.95`, 已出 `9qGe075d` `0-FAIL`）
    2. `other496`（`other`, **WDS Blue Ocean `BO=1, pr=0.000`**, `15 MATRIX a0`, WDS 推荐中性化 `FAST / REVERSION_AND_MOMENTUM / STATISTICAL`）
    3. `analyst_revision_horizons`（`model`, `valueScore=5`, `48 MATRIX a0`）
    4. `multi_source_model`（`model`, `valueScore=4`, `cov=0.95`, 低拥挤 `7 MATRIX a0`）
    5. `mmp_nlp_sentiment`（`other`, **ASI Theme 推荐**, `valueScore=4`, `14 MATRIX a0`）
    6. `global_seasonal_model`（`model`, 管理员新集, `cov=1.00`, `50 MATRIX a0`）
    7. `other455`（`other`, `valueScore=4`, `cov=0.81`, `3 MATRIX a0`）
    8. `pattern_scores`（`pv`, `cov=1.00`, `50 MATRIX a0`）
    9. `continuation_score`（`pv`, `cov=1.00`, `50 MATRIX a0`）
    10. `chart_cnn_alpha`（`model`, `cov=0.95`, `43 MATRIX a0`）
    11. `ai_equity_alpha`（`model`, `valueScore=4`, `cov=0.98`, `50 VECTOR a0`，严格 `vec_avg` 防伪 VECTOR）
    12. `intraday_pv_feats`（`pv`, `cov=0.97`, `49 MATRIX a0`）
    13. 备选：`fundamental89`（`fundamental`, **WDS Sweet-Spot `sh=0.53 (+0.05)`**, WDS 中性化 `SUBINDUSTRY / FAST / COUNTRY`）与 `ai_news_scores`（`other`, **ASI Theme**, 优先纯 ASI D1 `*_2` 字段）
  - **严格 Round-Robin 轮动 + 自动单集早停**：每轮每个数据集只跑 1 个字段（8 条 `FULL`）即切下一个数据集，跨 `model / other / pv / fundamental` 持续轮转；单集在独立台账累计 `>= 24` 条 `COMPLETED_FULL` 且 `0` 条 `>=1.25` 且 `max(Sharpe) < 0.90` 时自动跳过并切下一集。
  - **其余规则保持不变**：严格 `D1-Only / ASI / MINVOL1M / FULL / maxTrade=ON / UNUSED_ALPHA0 / ASI <= 3 槽 / 12:51 CST 硬停 / 永不调用 /submit`，仅在满额休眠窗免额运行。
