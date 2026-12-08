# 路线 ⑦：全自动 AGY+JobOS 锻造学习闭环运行日志

> **日志标识**：`[TRACK:agy_os_autopilot_v1]`  
> **配置文件**：[agy_os_autopilot_config.json](agy_os_autopilot_config.json) · **工作流文档**：[AGY_OS_AUTOPILOT_WORKFLOW.md](AGY_OS_AUTOPILOT_WORKFLOW.md)

---

## 2026-12-08 · 路线 ⑦ 建档与闭环初始化

- `[TRACK:agy_os_autopilot_v1]` 基于 **路线 ①（`baseline_v1` + JobOS 后台服务）** 与 **路线 ④（`alphaforge_agy_dsh_v4` + 经验复用 + 论坛知识库）** 独立克隆融合建档，不破坏原有路线。
- 新增 Job-OS 多地区混跑开关（`wq_os_ctl.py set-mix on/off`），解决 `GLB` 慢区单跑阻塞 4,800 日额的问题。
- 接入 `agy.exe` 无头闭环外控（30% 上下文自动写交接文档 → 自动调用 `/learn` 归档学习提案 → 全新 0% 会话 `@HANDOFF` 续跑 → 统一输出 `TIMELINE.md`）。

---

## 2026-12-08 · Q4 策略与候选核查

- 路线 ⑦保留 36 小时模板轮动节拍，首要精修目标为滚存不同信号簇的每日可交候选。终检批次与正式过线库存以运行台账为准。
- ARC 作为单独试点，外层 1 槽，内批 6 或 8，先用 6。等待两端常规回测和检查排空后才开启。平台兼容性待验证。
- 计划收录官方社区资料与 VF 复盘引用，记录本日库存核查和次序。[Q4 执行计划](../整理与研究/workflow/Q4_2026_COMBINE_ATOM_RAA_EXECUTION_PLAN.md)
