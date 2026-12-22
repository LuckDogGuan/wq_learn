# 二次启动与增量更新闭环 SOP

本文档固化 WorldQuant Brain 经验库的**可重复二次启动闭环**：只处理新增或发生实质变化的对话/文档，**绝不重复总结已归档条目**，仅在出现规则冲突时定向回查旧证据。

## 1. 一句话二次启动指令（复制到任意新会话即可）

> 按 `.agents/skills/worldquant-experience-reuse/references/incremental-refresh-sop.md` 执行一次增量经验更新闭环：只读 WorldQuant 平台，优先用 `dsh-flash`（`effort=high`）拆小包，先跑 Step 1 汇报本次新增的 `pending` / `delta_pending` / `conflict_reopen` 清单，再进入抽提与合入。

如需顺带补强地区研究（基于新增历史回测结果，自动排除 CHN），加一句：

> 同时更新 `docs/整理与研究/因子研究经验/地区研究/`（仅针对有新增回测证据的非 CHN 地区）。

如需开启 Batch 2 外部语料（如 `data/forum_kb/` 或 `docs/顾问课堂视频总结/`），单独指定目录即可。

---

## 2. 哪些必须永久保存进 Git vs 哪些保持临时

| 类别 | 路径 | 是否进 Git | 作用 |
|---|---|---|---|
| **双状态账本（真相源）** | `docs/整理与研究/因子研究经验/对话审计/对话总结账本.jsonl`、`文档总结账本.jsonl` | **必须入库** | 记录每条对话/文档的 `summary_status`、`content_sha256`、本地关联与冲突状态，决定下次谁硬跳过、谁进入增量队列 |
| **总览与分卷清单** | `docs/整理与研究/因子研究经验/对话审计/总结进度总览.md`、`清单/*.md` | **必须入库** | 人类可读看板，随时查看已总结/未总结/本地直连/冲突明细 |
| **通用规则与分类专题** | `.agents/skills/worldquant-experience-reuse/references/{rules.jsonl,source-index.jsonl,topics/*.md}` | **必须入库** | 跨项目通用优化逻辑主入口（按 7 大主题按需加载） |
| **作战 SOP 与地区研究** | `.agents/skills/wq-alpha-campaign/**`、`docs/整理与研究/因子研究经验/地区研究/**` | **必须入库** | 通用作战编排与各地区历史实证 |
| **闭环脚本与单测** | `scripts/analysis/{summary_ledger_lib,build_summary_ledgers,prepare_dsh_summary_batches,merge_summary_proposals,aggregate_region_backtest_evidence,render_experience_topics}.py`、`tests/test_summary_ledgers.py`、`tests/test_region_evidence_aggregator.py` | **必须入库** | 保证任何新会话一键复现，不依赖旧聊天上下文 |
| **切包摘要/DSH 临时输出** | `.scratch/dsh_summary_batches/`、`.scratch/dsh_extract_out/`、`.scratch/dsh_cwd/`、`.scratch/region_evidence/` | **不入库（已忽略）** | 每次增量更新重新生成，用完随时可删 |

---

## 3. 六步完整增量闭环

### Step 1 · 增量发现与硬跳过（纯本地只读，零模型消耗）
```powershell
python scripts/analysis/build_summary_ledgers.py
```
- 自动扫描最新 Codex / Antigravity Desktop / Antigravity CLI 与本地 `.md`：
  - 旧条目只要处于 `{summarized, covered_by_local_doc, duplicate_absorbed, screened_project_only, screened_no_signal, external_deferred}` 且指纹未变、无冲突 → **硬跳过**；
  - 新对话/新核心文档 → 自动标 `pending`；
  - 已总结对话继续聊长、指纹变化 → 自动标 `delta_pending`；
  - AGY CLI 自动巡航与探活 → 自动映射 `covered_by_local_doc` / `screened_no_signal`。
- 若 `pending + delta_pending + conflict_reopen == 0`，直接结束本次刷新，无需启动子代理。

### Step 2 · 脱敏切小包（含 Codex `.zst` 无侵入解压）
```powershell
uv run --with zstandard python scripts/analysis/prepare_dsh_summary_batches.py --conv-batch-size 12 --doc-batch-size 10 --tiers A,B,C
```
- 仅切取 `pending` / `delta_pending` / `conflict_reopen` 条目，自动脱敏并附带最新 `existing_rules_compact.json`，同时预建独立绝对路径 `.scratch/dsh_cwd/<batch_id>/`。

### Step 3 · `dsh-flash (effort=high)` 并行抽提（+ 可选地区回测补强）
- 先用 `dsh_worker_config` + `dsh_worker_probe` 确认 `hub_reachable: true`。
- 按小包并行派发 `dsh_spawn_worker(tier="flash", effort="high", cwd="C:\\Wq\\WorldQuant Brain\\.scratch\\dsh_cwd\\<batch_id>")`，输出 JSON 至 `.scratch/dsh_extract_out/<batch_id>.json`。
- 如需同步补强地区研究：先跑 `python scripts/analysis/aggregate_region_backtest_evidence.py`（自动排除 `CHN`），再仅对有新增证据的地区按 1 Worker = 1 Region 并行纯追加。

### Step 4 · 防泄漏过滤、冲突重开与主代理仲裁
```powershell
python scripts/analysis/merge_summary_proposals.py
```
- **项目专属防火墙**：自动拦截含广州服务器、JobOS、Route 6/7/8、本地路径、个人库存/席位等泄漏候选。
- **冲突触发回查**：仅当新候选标 `relation_to_existing: "conflicts"` 时，才对涉事历史对话/文档置 `conflict_reopen` 并回读原始 locator 仲裁，把双边适用边界写入 `rules.jsonl`。

### Step 5 · 合入 `.agents/skills`、重建专题页并回写双账本
1. 主代理将审核通过的原子通用规则合入 `references/rules.jsonl` 与 `references/source-index.jsonl`（如需补充通用 SOP，同步更新 `wq-alpha-campaign`）。
2. 重建 7 大分类专题页（防文档膨胀，保持与 `rules.jsonl` 零漂移）：
   ```powershell
   python scripts/analysis/render_experience_topics.py
   ```
3. 回写双账本并关闭已仲裁冲突、重绘看板：
   ```powershell
   python scripts/analysis/merge_summary_proposals.py --apply-ledger
   ```

### Step 6 · 全套自动化验证与提交收口
```powershell
python -m pytest tests/test_summary_ledgers.py tests/test_region_evidence_aggregator.py tests/test_experience_evidence_links.py tests/test_cnhkmcp_version.py tests/test_experience_incremental_scan.py tests/unit/test_check_md_links.py -v
python .agents/skills/worldquant-experience-reuse/scripts/validate_rules.py
python scripts/analysis/check_evidence_links.py --skill-md .agents/skills/worldquant-experience-reuse/SKILL.md --strict
python scripts/analysis/check_cnhkmcp_version.py
python scripts/analysis/check_md_links.py
python scripts/analysis/build_summary_ledgers.py --verify-only
```
- 若单次新增规则 ≥ 15 条，额外对 `docs/整理与研究/因子研究经验/基准案例/Q-cases/` 补跑一轮盲测回归确保不退化。
- 全部通过后，按语义分类 `git commit`（严禁夹带 `.scratch/` 或未授权外部修改）。
