# GLB TOPDIV3000 主题首批与日额度补派复验

## 主题首批

- [V] BRAIN 公告窗口为纽约日 2026-12-07 至 2027-01-03，坐标为 `GLB / TOPDIV3000 / D1`。合格常规 Alpha 为 2×，合格 RAA Child 或满足低使用率字段条件的单数据集 Alpha 为 3×。`techindi_model` 排除。 [BRAIN 公告](https://platform.worldquantbrain.com/messages/announcements)
- [V] 12 月 6 日通过 BRAIN `GET /data-fields` 核验四个基线字段。同坐标的专用元数据与常规 `GLB / TOP3000` 快照分开。每字段 4 条 QUICK，先比较水平与变化的正反方向。

| 顺序 | 数据集 | 字段 | 标的覆盖 | 日期覆盖 |
|---|---|---|---:|---:|
| 1 | model140 | `mdl140_qes_sinc_neut` | 95.33% | 95.07% |
| 2 | model140 | `mdl140_qes_sinc_comp` | 95.88% | 95.07% |
| 3 | other635 | `headline_sentiment_score` | 82.49% | 100% |
| 4 | model170 | `price_position_within_annual_range` | 100% | 89.98% |

- [V] 广州 4 份批次规格已预备到 `data/job_os/campaigns/GLB-TOPDIV-THEME-20261207/`。唯一主题激活定时器 `worldquant-glb-topdiv-theme-20261207.timer` 已启用，下次为 12 月 7 日 13:00:30 上海时间。激活器在窗口内将 `GLB-TOPDIV-THEME-20261207-BASE` 以优先级 `1` 入 JobOS。该优先级可跨地区排在普通工作之前，既有在途先收口。普通地区轮动仍走原顺序。
- [C] 激活器按官方 `theme=true` 筛选上述三个数据集。每个数据集最多挑一个有经济含义、达到覆盖门槛的字段。已在基线中的字段共用其原任务。额外字段以同等优先级补入单数据集批次，最多 12 条。筛选为空或临时接口失败时由 systemd 间隔 5 分钟、最多 4 次尝试，包括首次。既有基线入队具备幂等性。
- [U] 上线前主题筛选回读为 0，主题回测尚待开窗。运行后用 Alpha 的 `MATCHES_THEMES` 核对实得倍率，合格者沿现有通道晋级 FULL 与日结终检，记录各字段的回收、失败检查和首次有效候选。

## 2026-12-07 开窗回读与排序偏差

- [V] 沪时 13:00:30 激活，基线 13:00:31 以 `priority=1` 入队，13:05:55 开始，13:17:21 收口。16 条中 12 条完成 QUICK，最高 Sharpe 0.32。另 4 条在进度 0.35 超时，按技术未观测保留。没有晋级 FULL，3× 作业未建。普通 GBR 从 13:00:04 开始派发，主题收口后继续。
- [V] 激活器只查询 `model140`、`other635`、`model170`。沪时 13:45 后只读复查，前两集 Theme 字段各 0 条，第三集 2 条且标的覆盖约 44%。同一 GLB 主题查询去掉数据集限制后，API 返回 `count=10000`，可见命中当期主题标记且覆盖达门槛的字段，包括 `analyst_consensus` 的 `actual_dividend_value_fxadj_annual12_3`。候选仍须核对字段和完整 Alpha 的最终倍率。
- [V] 广州部署版按 `priority=1 → 轮动批次 → 地区` 选择常规工作。自动补库按预设 Region/Universe 枚举，缺少基于活动和字段实读倍率的合并排序。主题首批插队可用，首批耗尽后普通队列按旧逻辑接续。现行规范已统一为 [所有路线默认最终倍率优先](../../workflow/D1_THEME_PRIORITY_CALENDAR.md#候选怎么排)。
- [V] 本地 5 项定向测试复核了现有派发和本期激活器的行为。两条 DSH 只读核查因供应方额度返回 429，由主代理直接核对仓库、实盘台账和官方字段 API。

## 4,800 日额度

- [V] 纽约日 12 月 5 日官方活动 4,784，平台余额 304，广州本地发单 4,920。第一次基线是官方 4,680、本地 4,800，补派 120 次后旧逻辑把这 120 次永久扣在首个快照，导致后续可派为 0。历史日已经结账。
- [V] 同一纽约日、在途收口、官方活动递增时更新补派基线。数值不变、回退或缺失时保留旧预留，平台余额继续保留至少 200。以广州只读台账的 4,920 条实际发单在内存回放，可派从 0 恢复为 16。继续保留未知指纹和已有平台收口门禁。
- [V] 12 月 6 日 16:02:41 上海时间，在本地在途为 0 且共享 worker 锁空闲时部署到 `/root/worldquont/releases/jobos_glb_theme_20261206_Rv5Rd8Lt`。启动时保留 21 批既有平台终态未知标记。常规任务恢复后平台两次返回 HTTP 201，服务重启计数 0。回退配置在新版目录 `previous_50_jobos.conf`。
- [V] 本地全量 241 项测试通过，8 个涉及的 Python 文件通过 AST 检查。实时 4,800 达标记录待纽约日实际收口。

实现入口见 [主题激活器](../../../../scripts/ops/activate_glb_topdiv_theme.py) 和 [JobOS 日结规则](../../workflow/JOB_OS_RA_YIELD_AND_DAILY_CLOSE_PLAN.md)。本轮 DSH 只读回执为 `hub-87-mxbjkmr7`（28,834 输入／19,224 输出 token）和 `hub-88-mxbjkmys`（16,978 输入／4,805 输出 token），均由 `dsh-opencode-go / deepseek-v4.1-flash` 完成。主代理以生产 SQLite、官方 API 和回归用例复核。
