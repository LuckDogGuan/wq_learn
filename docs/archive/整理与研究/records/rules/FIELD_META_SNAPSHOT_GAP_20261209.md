# 字段元数据快照缺口（Field-Metadata Snapshot Gap）与 JobOS 冻结陷阱

> **2026-12-18 研究库整合说明**　以下保留 12-09 冻结与当时排查的证据。最新[数据目录审计](../../../../整理与研究/因子研究经验/数据目录/README.md)区分平台 dataset 完整目录、声明字段数、已分页字段 ID 以及历史字段快照。[实验预检复核](../../../../整理与研究/因子研究经验/算子知识库/实验预检复核.md)将逐实验字段与原坐标快照校对。审计目录只供研究引用，不能自动替代 JobOS 运行时的元数据子集；当前复盘只读广州因子资料并已停止扩大线上字段遍历。


> 记录时间：`2026-12-09 13:50 CST` · 触发事件：`S3-GLB-DLRFR-D2-20261209` 于 `02:09Z` 启动即 `FREEZE / Invalid JobOS batch specification`
> 影响范围：Route ⑦ / JobOS 的所有 Stage 3–4 `FULL` 作业（`_prepare_job_os_window` 校验链）

## 1. 现象

JobOS 准备窗口时对 spec 逐条做类别证据校验，失败即整作业冻结（0 执行）：

```
[JOB-OS] Freezing S3-GLB-DLRFR-D2-20261209:
  S3-GLB-DLRFR-D2-20261209-002.json: Missing category evidence for probability_label0_3quantile_60day_ohlcv_img_2
```

同期同类冻结（同一陷阱）：

| 作业 | 缺失字段 |
| --- | --- |
| `TOWER-S3-EUR-UNLIT-R1` | `mdl39_d1_val_mo_region_rank` |
| `TOWER-S3-GBR-UNLIT-R1` | `imb5_score` |
| `S3-GLB-DLRFR-D2-20261209` | `probability_label0_3quantile_60day_ohlcv_img_2` |

## 2. 事实核对（结论：**不是**臆造字段）

平台 `GET /data-fields`（`dl_riskfree_returns` 数据集）**确实存在**该字段：

```
probability_label0_3quantile_60day_ohlcv_img_2   cov= 0.9842  ac= 86  uc= 48
```

而广州 `data/job_os/metadata/GLB-TOPDIV3000.json` 快照中 `dl_riskfree_returns` **只有 12 个字段**，平台侧共 **20 个**（快照 `source` = `BRAIN /data-fields GLB/TOPDIV3000/D1 (2026-12-08 dateCreated-desc + theme=true 3x refreshed)`）。缺失的正是 `*_2` 后缀一族。

即：**快照是筛选后的子集，不是全量目录**；校验器把"不在快照里"直接当作"没有类别证据"。

## 3. 机制（代码路径）

`wq_research_v2/multiday_queue.py::validated_categories()`

```python
unknown = set(report.fields_used) - field_map.keys()
if unknown:
    raise ValueError(f"Missing category evidence for {', '.join(sorted(unknown))}")
```

- `field_map` 来自 `load_field_metadata(root, region, universe)` → `data/job_os/metadata/<REGION>[-<UNIVERSE>].json`
- `unknown` 非空 = 表达式里用了快照未收录的字段 → 抛错 → `_prepare_job_os_window` 返回 `None` → daemon `freeze_job(..., "Invalid JobOS batch specification")`

**报错文案有误导性**：它断言"缺少类别证据"，而真实原因是"字段不在本地快照内"。字段完全可以合法、平台可回测、覆盖率 98%。

## 4. 规避与修复

1. **切 spec 前必须先按"快照口径"自检**（本次已执行，12/12 通过）：
   ```bash
   # 在广州，用部署版原版校验链做只读预检
   PYTHONPATH=<release>/wq_research_v2/src python - <<'PY'
   from wq_research_v2.multiday_queue import load_field_metadata, validated_categories
   ...
   PY
   ```
   等价于 `_validate_normal_spec` + `ExprValidator` + `validated_categories` 三连，只读、不改库。
2. **需要新字段时先刷新快照**，再切 spec：`/data-fields` 按 `region` / `universe` / `delay=1` 对齐抓取，保留 `category` 与 `dataset` 两个必填字段（`normalize_field_meta` 只为二者齐全的行建索引）。
3. **不要**用"平台上存在"直接当作"可以入队"——必须先确认快照收录，否则作业会在启动瞬间冻死并浪费一个调度周期。
4. 建议把报错文案改为 `field not in metadata snapshot (refresh required)`，避免误判为字段造假。

## 5. 附带教训

- 冻结是**整作业级**的：一个 spec 一条坏字段，整个 `planned_items` 全部 0 执行（本次 0/8，重投 V2 才跑起来）。
- 因此"多 spec 作业"应当把新字段试水单独放一个小作业，避免一条坏字段拖垮整批算力。
- 本次 `dl_riskfree_returns` 双2 冲刺最终改用快照内 3 个 full-10Y 字段重投（`S3-GLB-DLRFR-D2-V2-20261209`，12 条），并已前插到 GLB 队首执行。
