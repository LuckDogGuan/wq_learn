# PC 获取影响因素说明

> 日期：2026-12-04 ｜ 结论基于广州生产环境实测 + 本地官方脚本（`scripts/tools/poll_prod_final.py`）+ WQ API 文档（`docs/official_guides/WQAPI_HUALABTECH_REFERENCE.md`）核对。
> 接口路径已核对无误：`GET /alphas/{alphaId}/correlations/prod`，响应 `{schema, records, min, max}`，PC 值取 `max`。

## 一句话结论

**PC 空体（HTTP 200 空体）的最常见原因是「回测占满了与 PC 共享的 worker 池」，不是接口写错、也不是因子未提交。**

> [!IMPORTANT]
> **三者互斥铁律（2026-12-04 写入持久化记忆）**：
> 1. **计算 PC、回测模拟、因子提交三者严禁同时进行**；
> 2. **专心获取 PC 前，必须核查并暂停本地及远程广州服务器的全部回测/筛选/其他 WorldQuant 任务**（确认 `systemctl` 与 `ps` 下 0 个任务在跑）；
> 3. **默认单条串行（`max_slots=1`）且「非提交不无端 `/check`」**：无特殊要求时默认 **1 个 PC 接 1 个 PC 串行获取**；**除非是为了正式 `submit` 或紧急排障，没有必要条件下严禁无端调用 `GET /alphas/{id}/check`**（`pc_batch_harvester` 默认 `max_slots=1`、`check_fallback_interval_sec=0`、`verify_check_on_pass=false`），只专心查 `/correlations/prod`；完整的「本地 SC → 远端 SC → Check → Submit」流水线统一在复刻的新版 `scripts/ops/提交因子/submit_alphas_v2.py` 中执行。

---

## 影响因素清单

### 1. worker 池共享（主因，最重要）

- PC 相关性计算与**回测模拟共享同一个平台 worker 池**。
- 回测批次持续运行时，PC 计算永远排队 `PENDING`，`/correlations/prod` 一直返回 `200 空体`。
- 官方脚本原话：*"correlation compute shares the sim worker pool; polling DURING a batch keeps PROD_CORRELATION=PENDING forever"*。
- **判断法**：回测停止后 PC 立刻恢复（实测：EUR runner 额度耗尽停提交 → 约 1 小时内 PC 从空体变成有值）。
- **对策**：错峰拉 PC，选在回测休眠期 / 额度耗尽后 / 纽约换日前。

### 2. 异步计算延迟（约 5 分钟）

- `/correlations/prod` 是**异步计算**，回测完成后最多约 5 分钟才出结果。
- 首次请求触发计算，常先返回 `200 空体` 或 `202/pending`，反复请求直到出现 `max`。
- **对策**：按 `Retry-After` 退避重试（`15/30/60/120/180s` 或 header 值），最多等 5 分钟，不要硬拉。

### 3. alpha 时效性

- **老 alpha 拿不到有效 PC**：如 2025 年提交的 `ACTIVE` alpha，`prodCorr=0.0`（数据已过期/下线清零）。
- **最近回测的因子才能拿到 PC**（含 `UNSUBMITTED` 未提交的，实测也能拿到 0.73~0.99）。
- **对策**：验证 PC 服务时，用「最近回测完成」的因子，不要用陈年老 alpha。

### 4. 限流 429

- 触发限流时 PC 获取被推迟，响应带 `Retry-After` 头。
- **对策**：优先读取 `Retry-After` 作为重试间隔，而非固定退避。

### 5. PC 值判读（越低越好）

- PC = **生产相关性**，衡量与平台已上线生产池的相关程度，**越低越好**。
- `< 0.70` 通常是通过标准；`接近 1.0` 表示与生产池高度重复（如 `O06Jalg1=0.992` → FAIL）。
- `[0.70, 0.78]` 且碰撞稀疏时，可考虑 1–3 轮 PC 优化；`> 0.78` 或 ≥0.80 碰撞多则建议放弃。

### 6. PC 的两个获取源（互为补充）

| 来源 | 路径 | 取数 |
| --- | --- | --- |
| 相关性端点 | `GET /alphas/{id}/correlations/prod` | `max` 字段 |
| 检查结果 | `GET /alphas/{id}/check` | `is.checks[]` 中 `name=PROD_CORRELATION` 的 `value` / `result` |

两者取先出值者；端点空体时可回退看 `check` 里的 `PROD_CORRELATION`。

---

## 速查表

| 现象 | 原因 | 对策 |
| --- | --- | --- |
| `200 空体`、`check` 无 PROD_CORRELATION | worker 池被回测占满（主因） | 等回测停/错峰拉 |
| `200 空体` 刚回测完 | 异步计算未完成 | Retry-After 退避，等 ≤5 分钟 |
| 老 alpha `prodCorr=0.0` | 数据过期/下线 | 换最近回测的因子 |
| `429` | 限流 | 读 Retry-After 再试 |
| PC 有值但 ≥0.7 | 与生产池重复 | 优化或放弃，勿硬提 |
