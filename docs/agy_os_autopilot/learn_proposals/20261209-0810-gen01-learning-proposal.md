# Learning Proposal · Route ⑦ Gen 1 (`2026-12-09`)

## 1. 分类与目标文件

- **类型**：Workspace 研究规范更新（Update Existing，不膨胀 `AGENTS.md` 以避开 `test_repo_guardrails.py` 篇幅检查）
- **建议更新目标**：[D1_RESEARCH_MEMORY.md](file:///C:/Wq/WorldQuant Brain/docs/memory/D1_RESEARCH_MEMORY.md)（当前仅 25 行，为 `goal/START_HERE.md` 指定的储备复筛与二次优化必读入口）
- **审批前状态**：未修改任何规则或配置文件，待审阅确认后执行。

## 2. 本代提炼的最具复用价值规律（附实证）

### 核心规律：非 CHN 负号概率标签字段须按 `|Sharpe|` 复筛并定向 `reverse(...)` 晋级 + Stage 3 降 PC 前置实时直方图排雷

1. **盲筛漏杀双2 负号字段（`EFF-57`）**：
   - **现象**：广州 `GLB/TOPDIV3000` 活跃主题盲筛中，单数据集 ATOM `dl_riskfree_returns` 命中 `29/52 (55.8%) |Sharpe| >= 1.25`，其中 `MPd56P66`（`-2.12/-2.07, TO 12.3%, Mgn -19.3bp`）、`MPd5d0vo`（`-2.13/-2.04`）、`qMOm5aj2`（`-2.03/-1.85, Mgn -22.2bp`）全部达到双2 量级，却因原生负号被仅看正向 `sharpe >= 1.25` 的自动晋级漏筛（`FULL = 0`）。
   - **根因**：`probability_label0_*` 表示「落入底分位收益」的预测概率，经济方向天然与未来收益负相关；在非 `CHN/TOP2000U`（无高融券双负陷阱）市场，这类明确反向语义字段经 `reverse(...)` 即可无损转为高信噪比单集 ATOM 双2 候选。
   - **配套模板证据**：同批实测证实，低滞后平滑（`ts_decay_linear(5/10)` / `ts_mean(5/10)` + `winsorize(3)` + `sector`/`country`）在 `GLB` 上命中率达 `15.5%–21.5%`（`REG-GLB-03` 14/65、`SPC-IMP-06` 12/63），是长窗 `ts_zscore(66/126)`（1.5%–1.8%）的 10 倍。

2. **存量 `SC_PASS` 投入 Stage 3 降 PC 前必须先读最新实时 PC 直方图（`INEFF-58`）**：
   - **现象**：利用广州 `PAUSED` 排空窗单槽串行核查 4 条历史 `SC_PASS` 候选时，`USA/TOP3000/model31` 3 条历史 PC `0.705–0.806` 的单集 ATOM 实盘已飙升至 **`0.8488–0.9875`**（出现 `[0.9, 1.0]` 桶或 `ge070=53`，命中 `PC_ABANDON_CROWDED_OR_FAR`），而 `EUR/TOP1200` 两类混合 `WjYxmdNP` 实盘 **`PC = 0.7303`** 且 `ge070 = 2, ge080 = 0`（标准 `PC_RESCUE_NEAR_SPARSE`）。
   - **价值**：一次排空窗 47 秒只读核验即可彻底阻断对过拥挤旧簇的无效 Stage 3 算力消耗，同时锁定稀疏碰撞母体与低 `alphaCount` 双胎字段（如 `probability_label0_3quantile_60day_ohlcv_img_2`, `ac=86`）。

## 3. 建议精确改动（Diff）

在 [D1_RESEARCH_MEMORY.md](file:///C:/Wq/WorldQuant Brain/docs/memory/D1_RESEARCH_MEMORY.md#L17-L25) 的 `## 分组优化的起点` 表格末尾追加两行（+2 行，极简高密度）：

```diff
 | Fundamental / Analyst 更新慢或有效样本不足 | 检查字段含义、报告或修正周期、覆盖及历史长度 | 对照更新周期选择窗口，或替换同一经济假设下的字段和数据集，保留原口径作基线 |
+| 非 CHN 概率/底分位标签字段呈强负夏普（如 `probability_label0_*`） | 核对字段经济方向（排除 `CHN/TOP2000U` 双负借券陷阱）与低 `alphaCount` 双胎 | 按 `|Sharpe|` 复筛并用 `reverse(...)` + 低滞后平滑（`ts_decay_linear(5/10)`/`winsorize(3)` + `sector`/`country`）晋级 FULL |
+| 存量 `SC_PASS` 准备投入 Stage 3 降 PC | 在回测排空窗单槽串行（`max_slots=1`，零 `/check`）读最新实时 PC 直方图 | 仅对 `PC∈[0.70,0.78]` 且 `ge070<=10`、`ge080<=2` 的稀疏碰撞簇精修；出现 `[0.9,1.0]` 或 `ge070>10` 立即止损归档 |
```
