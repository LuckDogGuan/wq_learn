# 地区独立作战档案：`GLB / TOP3000 / D1`（全球多国市场 · 2→3 准达标速赢）

> **2026-12-18 合并入口**　当前按 Region × Universe × Category 的实测覆盖、候选和待验证研究见 [新版 GLB 地区知识库](../因子研究经验/地区研究/GLB/README.md)。下文为历史研究档案和当时实验/策略记录；当前倍率、准入、门槛、槽位和队列以最新配置及实际证据核验。


## 1. 全球多国市场特征与 BRAIN 平台规则
- **市场微观结构**：横跨美/欧/亚多国多币种大盘，`COUNTRY` 与 `REVERSION_AND_MOMENTUM` 中性化对消除跨国宏观 beta 至关重要；选池优先 `TOP3000`（拥挤度显著低于 `TOPDIV3000`）。
- **平台规则与并发约束**：执行非 CHN 常规 D1 门槛（`Sh>1.58, Fit>1.0, 2Y>1.58`, 经验 `Margin ≥ 9bp`）；**GLB 每次模拟占 2 个并发槽**，须独立调度避免挤占单槽区域。
- **金字塔现状**：`GLB/D1/fundamental`（2/3）与 `GLB/D1/analyst`（2/3）各差 1 条即点亮 `1.4×` 达标塔（账号现有 17 条 GLB OS，其中 15 条为 PPA）。

## 2. 备战字段与策略预案
- **核心清洗字段卡**：[FLD-P1-2to3-QuickWin.md](../records/fields/FLD-P1-2to3-QuickWin.md)（`analyst10`、`analyst15` [65 个 `.bin` T1]、`fundamental23`、`fundamental44`）与 Stage-0 蓝海 `model239`、`sentiment26`。
- **状态**：已纳入高 Base 多市场轮巡。
- **2026-11-25 17:45（30 分钟巡检 #1 · `analyst10` 有信号但出现 300s 轮询超时观测）**：
  - `GLB / TOP3000 / analyst10`（Wave #1 `2×8` 耗时 `304.7s`）：完成 `8` 条、另 `8` 条落 `RESULTS_UNOBSERVED`（GLB 3000 多国大池单批 `FULL` 接近 300s 轮询上限，后续需把 GLB 轮询上限放宽至 `600s` 并只对账不重发）。
  - 已完成 8 条中即出现 `MPgOZYZ8`（`anl10_entfy1_pred_surps_v1_6484`, `Sh=-0.80` → 正向约 `+0.80`）与 `1YGePNKW`（`Sh=+0.69, TO=9.1%`），验证 `analyst10` 存在真实盈利意外正向信号，值得继续推进 `2→3` 冲塔。

- **2026-11-25 20:16（1 小时定时检查 #2 · 接入 WDS 三大高产矿脉 `model239` + `sentiment26` + `analyst15`）**：
  - `GLB / analyst10` 与 `fundamental44` 完成 `35` 条（最高 `+0.80` / `+0.78`）。现补入 WDS 实证最高社区 Sharpe 矿脉：**`model239`**（融券拥挤度，`cov=92–98%`, `aCnt=1–4`, WDS `COUNTRY Sh=1.117`）、**`sentiment26`**（`cov=100%`, `sentiment 1.3×`, `0 OS`）与 **`analyst15`**（`cov=97–98%`, 冲 `2→3` 达标塔），与 `v4` 1 算子/对称模板联跑。
