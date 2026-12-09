> [!WARNING]
> **旧版提交链路已冻结停用，不再修复。** `legacy_core/Core/api/submission.py`、`submit_alphas.py` 与 `schedule_submit.py` 仅作历史留档；请改用下方新版 **`submit_alphas_v2.py`**（基于 `wq_research_v2`）。
>
> 旧版已知损坏点（冻结，不再修复）：
> - **D1/S1**：`/check` 硬编码 30 次 × 1 秒（约 45 秒即超时），`--poll-timeout` 未透传到 `/check` 阶段。
> - **D2**：响应携带 `Retry-After` 头时完全不解析响应体，吞掉已完成的 `PASS`/`FAIL`/`ERROR`。
> - **D3/D7/D8**：`SELF_CORRELATION=ERROR` 等检查项错误被误判为 `PENDING（check 未完成）`，且无退避重试。
> - **T1**：`schedule_submit.py:94` 位置参数错位导致 `confirmed_ids` 恒为 `None`，定时提交永久被拦。

# 新版手动提交入口（推荐：`submit_alphas_v2.py`）

入口脚本：[submit_alphas_v2.py](submit_alphas_v2.py)（基于 `wq_research_v2` 的 `BrainAuthSession`、`LocalSCEngine`、`classify_readonly_check_payload`）。

## 四阶段流程（每阶段输出实测值与耗时）

1. **Stage 0 · 元数据与金字塔核验**：校验 `delay=1`、未处于 `OS`，并强制检查 `MATCHES_PYRAMID.effective >= 1`（`<= 2` 类红线拦截，避免提交 0 积分因子）。
2. **Stage 1 · 本地 SC**：同步 `data/sc_cache_v2/os_pnl_cache.db` 并计算本地 OS 自相关，超限提前终止。
3. **Stage 2 · 远端 SC**：轮询 `GET /alphas/{id}/correlations/self`（遵守 `Retry-After` 与最小间隔，默认上限 `900s`）。
4. **Stage 3 · 远端 Check**：轮询 `GET /alphas/{id}/check`（**先解析 body 再看 `Retry-After`**，显式识别 `SELF_CORRELATION=ERROR` / `FAIL`，默认上限 `900s`）。
5. **Stage 4 · 提交**：仅非 `--check-only` 且前三阶段全通过时发送单次 `POST /alphas/{id}/submit` 并轮询 `GET /submit` + 复核 `stage=OS`（遇 429/5xx/超时绝不盲重发）。

> **重要纪律**：计算 PC、回测模拟与提交三者**严禁同时进行**；运行本脚本前请先暂停本地 PC 采集与远程广州回测服务。

```powershell
# 只读运行完整四阶预检（不发送 POST /submit，打印每阶段数值与耗时）
& "C:\Program Files\Python312\python.exe" "scripts/ops/提交因子/submit_alphas_v2.py" --check-only WjYxmdWd

# 完整校验并提交（人工手动运行）
& "C:\Program Files\Python312\python.exe" "scripts/ops/提交因子/submit_alphas_v2.py" WjYxmdWd d59KLNoK
```

---

# 旧版手动提交 Alpha 入口说明（已冻结，仅留档）

入口脚本：[submit_alphas.py](submit_alphas.py)，核心协议实现位于 [legacy_core/Core/api/submission.py](../../../legacy_core/Core/api/submission.py)。

## 提交流程（两阶段异步协议）

1. **前置只读状态检查**：查询 `GET /alphas/{id}`，若已处于 `OS / ACTIVE` 则跳过。
2. **提交前校验等待**：按 `Retry-After` 只读轮询 `GET /alphas/{id}/check`，全部 `PASS / WARNING` 后冷却 `1s`。
3. **单次提交触发**：仅发送 **1 次** `POST /alphas/{id}/submit`（遇 `429 / 5xx / 超时` 绝不盲重发，显式打印真实状态码或进入只读对账）。
4. **异步结果轮询**：收到 `HTTP 201 / 202` 或 `Retry-After` 后，按 `Retry-After` 有界只读轮询 `GET /alphas/{id}/submit`（默认最长 `180s`）：
   - `200`（无 `Retry-After`）：再通过 `GET /alphas/{id}` 双重确认 `stage=OS` 与 `dateSubmitted`；
   - `403`：完整打印平台拒绝的 `is.checks` 失败项（若仅 `ALREADY_SUBMITTED` 则直接判定已提交）；
   - `404`：先复查详情状态，未入库则明确报提交任务超时失效；
   - 超出轮询上限：输出 `PENDING` 并提示切勿立刻重跑，改用 `--check-only` 复核。

## 常用命令

```powershell
# 使用脚本内 ALPHA_IDS 检查并提交
python "scripts/ops/提交因子/submit_alphas.py"

# 命令行传入指定 Alpha ID（支持空格、逗号、分号分隔）
python "scripts/ops/提交因子/submit_alphas.py" e71w5Qrl

# 只读复核提交状态与 /check 结果（绝不发送 POST /submit）
python "scripts/ops/提交因子/submit_alphas.py" --check-only e71w5Qrl

# 自定义 GET /submit 最长等待秒数（如队列较慢时调大至 300 秒）
python "scripts/ops/提交因子/submit_alphas.py" --poll-timeout 300 e71w5Qrl
```
