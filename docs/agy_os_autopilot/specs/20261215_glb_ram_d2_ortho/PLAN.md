# S3-GLB-RAM-D2-ORTHO-20261215 · GLB/TOPDIV3000 RAM 降 PC + 双2 + 正交新簇 3×6 FULL 精修计划

- **Job ID**: `S3-GLB-RAM-D2-ORTHO-20261215`
- **地区 / 宇宙 / 延迟**: `GLB / TOPDIV3000 / D1`（活跃 `GLB/TOPDIV3000` 2x–3x Theme + 2.0× 双塔）
- **规模与优先级**: `3 × 6 = 18 FULL`（对齐 GLB 固定 3×6 单波次容量，零 `ts_regression` 防 600s 停滞，零 `ts_decay_linear` 防资源超限 OOM），`priority=1`，`handoff=NEXT_BATCH`，全 `maxTrade="ON"`，每条严格 `<= 2` 类。

## 一、实证依据（基于 2026-12-14/15 广州实测回收）

1. **`EFF-68` (`REVERSION_AND_MOMENTUM` 降 PC 破冰实证)**：
   - 昨日入队 `S3-GLB-FND44-PCRESCUE-20261214-001-004` 产出正式 **`READY`** 因子 **`XgVA7bQz`**（`Sh=2.29, Fit=1.70, TO=11.05%, Mgn=12.41bp, SC=0.4329, PC=0.6655 < 0.70, ge070=0, 0-FAIL`, `tags=['RA_CAT_FUNDAMENTAL','RA_CAT_OTHER','RA_READY','Useful']`）。
   - 与同表达式 `COUNTRY d=10` 基线 `kqvvbedO`（`Sh=2.04, Fit=1.63, PC=0.7400`）单轴对照：**`COUNTRY -> REVERSION_AND_MOMENTUM` 单招砍 PC `-0.0745`、提 Sharpe `+0.25`、提 Fitness `+0.07`**，且 0-FAIL 过 EMEA/AMER/APAC/Ladder。
   - 机制：对 `fundamental44 × dl_riskfree_returns`，`RAM` 中性化剔除 `20day` 支路拥挤的动量/反转暴露，同时保留基本面应计质量 Alpha。
2. **`MPdvX6br` (`model + other` 第二独立簇已过 PC 线)**：
   - `S3-PICK15B-GLB-20261214-001` 实证 `QPORj0n5 (d=2)` → `MPdvX6br (d=3)` 呈单调改善：`SC 0.577→0.543`、`PC 0.6978→0.6821 (ge070=0)`、`Fit 1.80→1.82`、`Mgn 10.50→11.12bp`、`TO 21.76%→20.18%`。当前仅差 `TO <= 18%` 择优线与 `Fit > 2.00` 双2线，从未测 `d=5/10` 与 `RAM`。
3. **排雷与禁区规避**：
   - 实证 `S3-TIGER04-DECAY-20261214-001` 与 `S3-SUBTRACT-TIGER-RETRY-20261214-001` 在 GLB FULL 批量下因 `ts_regression(..., 66)` 全数命中 `Poll stalled at progress=0.35 for 600s`；本批完全避开 `ts_regression`。
   - 实证 `S3-GLB-FND44-PCRESCUE-20261214-002`（含 `ts_decay_linear`）触发 `took too much resource`；本批完全避开 `ts_decay_linear`。
   - 实证 `S3-GLB-ORTHO-RESCUE` 已验证 `RAM` 对 `analyst_monthquarter_120d_5bucket_prob_label_3` 易压低 EMEA (`0.81`)，故该类组合维持 `COUNTRY d=5` 迁移 `MPdvX6br` 的 `ts_mean(5)+winsorize(3)+group_neutralize(country)` 低 PC 骨架。

## 二、3×6 规格设计

### `-001`（6 FULL · `MPdvX6br` 单轴压 TVR<=18% + 冲双2 + 压 PC<0.65）
| 序号 | 模板 ID | 母本 | 单轴改动 | 设置 |
|---|---|---|---|---|
| 000 | `GLB_MPDV_CTY_D5` | `MPdvX6br` | `decay: 3 -> 5` | `COUNTRY, d=5, tr=0.06` |
| 001 | `GLB_MPDV_CTY_D10` | `MPdvX6br` | `decay: 3 -> 10`（沿 `0.125` 拐点冲双2） | `COUNTRY, d=10, tr=0.06` |
| 002 | `GLB_MPDV_RAM_D3` | `MPdvX6br` | `neut: COUNTRY -> RAM`（`EFF-68`） | `RAM, d=3, tr=0.06` |
| 003 | `GLB_MPDV_RAM_D5` | `MPdvX6br` | `RAM + d=5` | `RAM, d=5, tr=0.06` |
| 004 | `GLB_MPDV_RAM_D10` | `MPdvX6br` | `RAM + d=10` | `RAM, d=10, tr=0.06` |
| 005 | `GLB_MPDV_DUAL_MAX_CTY_D5` | `MPdvX6br` | 对偶极值 `reverse(min(rank(reverse(A)),...))` | `COUNTRY, d=5, tr=0.06` |

### `-002`（6 FULL · `EFF-68` `RAM` 降 PC 迁移至双2 `npm57d9d` 及 `1YO8RAoQ`/`O0RXGlad`）
| 序号 | 模板 ID | 母本 | 单轴改动 | 设置 |
|---|---|---|---|---|
| 000 | `GLB_NPM57_BARE_RAM_D10` | `npm57d9d`（双2 `2.42/2.14/21.77bp`） | `EFF-65` 剥离 `group_zscore` 对偶极值 + `RAM d=10`（避开 PICK18 未观测指纹） | `RAM, d=10, tr=0.06` |
| 001 | `GLB_NPM57_RAM_D10_TR08` | `npm57d9d` | `RAM d=10 + tr=0.08`（抬收益分子冲双2 + 避开未观测 `tr=0.06` 指纹） | `RAM, d=10, tr=0.08` |
| 002 | `GLB_1YO8_RAM_D5` | `1YO8RAoQ`（`PC=0.7458, ge070=7`） | `neut: COUNTRY -> RAM` 降 PC 至 `<0.70` | `RAM, d=5, tr=0.06` |
| 003 | `GLB_1YO8_RAM_D10` | `1YO8RAoQ` | `RAM + d=10`（沿 `0.125` 拐点提 Fit/Mgn） | `RAM, d=10, tr=0.06` |
| 004 | `GLB_O0RX_RAM_D10` | `O0RXGlad`（`fnd44_score, PC=0.7837`） | `neut: COUNTRY -> RAM` | `RAM, d=10, tr=0.06` |
| 005 | `GLB_O0RX_BARE_RAM_D10` | `O0RXGlad` | `EFF-65` 剥离 `group_zscore` + `RAM d=10` | `RAM, d=10, tr=0.06` |

### `-003`（6 FULL · 低拥挤正交新字段簇迁移至 `XgVA7bQz` / `MPdvX6br` 胜出骨架）
| 序号 | 模板 ID | 母本 | 单轴改动 | 设置 |
|---|---|---|---|---|
| 000 | `GLB_XGVA_FND44WC_RAM_D10` | `XgVA7bQz` | 换低拥挤 `fnd44_working_capital_accruals (ac=51)` | `RAM, d=10, tr=0.06` |
| 001 | `GLB_XGVA_FND44MSCORE_RAM_D10` | `XgVA7bQz` | 换低拥挤 `fnd44_mscore (ac=102)` | `RAM, d=10, tr=0.06` |
| 002 | `GLB_XGVA_FND44YOON_RAM_D10` | `XgVA7bQz` | 换低拥挤 `fnd44_yoon_wc_accruals (ac=123)` | `RAM, d=10, tr=0.06` |
| 003 | `GLB_MPDV_ANL120_PROB20_CTY_D5` | `MPdvX6br` | `MPdvX6br` 低PC骨架迁移至 `anl120d (ac=2) × prob1_20d` | `COUNTRY, d=5, tr=0.06` |
| 004 | `GLB_MPDV_ANL120_Q2B20_CTY_D5` | `N1LdOdrg` | `MPdvX6br` 低PC骨架迁移至 `anl120d (ac=2) × q2b_20d` | `COUNTRY, d=5, tr=0.06` |
| 005 | `GLB_MPDV_PVMQ_60D_CTY_D5` | `e7NMQ7wE` | `MPdvX6br` 低PC/EMEA过线骨架迁移至 `pv_mq × rev(60d)` | `COUNTRY, d=5, tr=0.06` |
