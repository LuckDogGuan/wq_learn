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