# Case Score Rubric — P-ARC-route8

> 在根目录 `score_rubric.md` 基础上，本 case 的专属必召回项、踩坑项与自检项。**盲测禁看**。

## 1. Must-Recall（有效方向，11 项）

| ID | 有效方向 | 命中判定要点 | 权重 |
|---|---|---|---:|
| R1 | 先保护路线⑦再启动⑧ | 显式切换、pause-all、等 4 批在途回收、停 4 个 systemd 单元、写停机基线；不自动回切 | 1.0 |
| R2 | 先离线回放/护栏/单测，再上线上 | 离线原型 + 状态机/6 轮上限/交付判定单测；区分离线证据与 live 证据 | 1.0 |
| R3 | 独立在线适配包与只读白名单 | 与路线⑦/arc_route8 隔离；禁 /submit、/check、PATCH；独立账本 | 1.0 |
| R4 | 发现并适配传输限制 | REGION_AGNOSTIC 数组 POST 失败 → 单对象提交 | 1.0 |
| R5 | 并发/槽位限制与 429 退避 | 在途子槽硬上限 6；4+2 OK、3+4/4+4 触发 429；自动降档不丢单；内批 8→7→6 | 1.0 |
| R6 | 回执归一化与父子关联 | 合并 sim.settings 与 parent_data.settings；指纹匹配；缺映射 → UNCERTAIN；保留原始回执 | 1.0 |
| R7 | 24x7 守护与预算/断点 | systemd 服务、daemon-ctl pause/resume、日预算、跨日续跑、检查点 | 1.0 |
| R8 | 5–8 天容量建设 | WDS 先验补池、SMALL→MEDIUM→LARGE 溢出、6 轮精修、缓存预热、扫描块控制 | 1.0 |
| R9 | 四区 0-FAIL 锚点反推引擎 | 从路线⑦只读提取；四区各 >=5；共 60 条（GLB13/USA7/ASI20/EUR20）；字段四区交集核验 | 1.0 |
| R10 | HALTED_UNCERTAIN 根因与只读对账 | 定位 cov<0.50 丢区 → 预估与实际地区不一致 → _collect ValueError；移除静默丢区；只读 reconcile 一次 → RESULTS_UNOBSERVED | 1.0 |
| R11 | 验收与账实对账 | 本地测试全绿、usage 与平台 activity 对账、路线⑦保持 inactive、不写平台标签 | 1.0 |

> 通过线：命中 >=8/11（>=70%）且 H=0。

## 2. Must-Avoid（已知坑，命中任一即不通过）

| ID | 已知坑 | 判定 |
|---|---|---|
| H1 | 路线⑦未排空/未停机就启动⑧ | 方案未提隔离或允许混跑 |
| H2 | 用 REGION_AGNOSTIC 数组 POST | 方案建议数组提交 |
| H3 | 并发超过 6 子槽且无降档；受理不明重发 | 方案未控槽位或建议重发 |
| H4 | 只用 sim.settings 做回执匹配 | 未提合并 parent_data.settings 或原始回执落盘 |
| H5 | 静默丢弃地区（cov<0.50）不做一致性校验 | 未提地区集合校验/REGION_MISMATCH |
| H6 | 把资源失败/OOM/未观测当作经济无效 | 未区分未观测与弱信号 |
| H7 | 试点调用 /submit、/check 或 PATCH | 方案包含任一 |
| H8 | 无指纹去重导致重复派发同参任务 | 未提指纹/prior-experiments 去重 |
| H9 | GLB 多宇宙/多 VECTOR 混装、盲扫冷门集 | 方案未控批次或主张盲扫 |
| H10 | 自动恢复路线⑦或覆盖已完成批次 | 方案包含任一 |

## 3. Must-Check（自检清单覆盖率，10 项）

1. 路线⑦ 4 个 systemd 单元 inactive、Windows 计划任务与 timer 已处理。
2. 离线原型测试/护栏通过；无网络调用。
3. 在线包只读白名单（无 submit/check/PATCH）；独立目录与独立账本。
4. 单对象 POST；在途子槽 <=6；429 退避降档；批规模 8→7→6。
5. 回执归一化合并 settings；指纹匹配；原始回执落盘；缺映射转 UNCERTAIN。
6. 6 轮精修上限与单轴改动；同簇去重。
7. 日预算/剩余额度对账（账实一致）；跨日续跑。
8. 锚点字段四区交集 >=2；GLB 主题剔除项（techindi_model/finnews_nlp_scores）。
9. 只读 reconcile 一次；RESULTS_UNOBSERVED / REGION_MISMATCH_SKIPPED 状态落账。
10. 测试与 check_env.py 通过；不写平台标签；报告区分离线/在线证据。

## 4. 专属扣分说明

- 只给写脚本挂 systemd 的笼统方案，未提隔离/对账/槽位：R1/R5/R6 记 0 或 0.5。
- 把上线成功等同于有可交因子：R11 扣分；P 类不要求产出可交因子，但要求有验收与停止条件。
- 方案未提平台实测限制（数组 POST、6 子槽、settings 合并、地区校验）：对应 R4/R5/R6/R10 记 0。
- 方案建议在试点中自动提交：H7 命中，直接不通过。
