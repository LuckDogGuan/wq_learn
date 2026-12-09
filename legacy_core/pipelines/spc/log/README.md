# SPC 运维日志目录说明

本目录仅保留 `maintain_spc.py` / `snapshot_spc.py` 的本地运行日志入口说明；全部 SPC 文档、API 核验记录、历次巡检与轻量快照已统一归档至：

- [docs/spc/README.md](../../../../docs/spc/README.md)
- [docs/spc/guides/SPC_SUBMISSIONS_API_REFERENCE.md](../../../../docs/spc/guides/SPC_SUBMISSIONS_API_REFERENCE.md)
- [docs/spc/updates/](../../../../docs/spc/updates/)

全量原始 API 分页快照统一写入本地 `data/spc_logs/<run_id>/`（已被 `.gitignore` 过滤，不提交大体积 JSON）。
