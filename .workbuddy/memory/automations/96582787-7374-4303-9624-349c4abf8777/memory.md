# PC 接口恢复探测 — 执行历史

## 2026-12-04 05:05 CST（首次执行）

SSH 广州服务器连通，BrainAuthSession 认证成功（AUTH_OK: True）。对三个 alpha 各拉取一次 `GET /alphas/{id}/correlations/prod`：

| Alpha ID | HTTP 状态 | 响应体长度 | 判定 |
|---|---|---|---|
| O06Jalg1 | 200 | 0（空体） | PC 未计算完成/已过期 |
| d59KLNoK | 200 | 0（空体） | PC 未计算完成/已过期 |
| WjYxmdNP | 200 | 0（空体） | PC 未计算完成/已过期 |

**结论**：接口本身可正常返回 HTTP 200（认证/网络链路正常），但三个因子均返回空体，PC 尚未计算完成或已过期，**PC 数据获取未恢复正常**。

依据：`pc_poller.py` 约定 `HTTP 200 empty body -> PENDING_PC_COMPUTING`，严禁视为 PC=0 或通过。
