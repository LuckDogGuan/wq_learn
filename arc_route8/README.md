# 路线⑧ · ARC 离线回放

仅处理本地 JSON，使用 Python 3.11+ 和仓库已有环境。在仓库根目录运行。没有在线模式，不调用 BRAIN，不控制任何服务。输入中的余额、停止状态与平台结果均为外部提供的回放证据，不能证明现场已排空。

## 首次运行

```powershell
python -m arc_route8 example_01 arc_route8/example.json
python -m arc_route8 example_01
python -m pytest arc_route8/tests wq_research_v2/tests/test_arc_route8_guardrails.py -q
```

[example.json](example.json) 使用合成字段、模拟 ID 和虚构的指标。预期一批 8 个父本、16 个子本，批次 COMPLETED_FULL，下一批 READY。报告内的 ARC_DELIVERABLE 只表示输入证据达到离线规则，不是平台终检或提交回执。使用新的实验名可从头重放；已完成实验重复导入相同批次会被拒绝。

数据库固定为 `arc_route8/runtime/<实验名>.sqlite3`，不接受外部数据库路径。实验名只含字母、数字、下划线、连字符，长度 1–64。不同名称的账本彼此独立，没有跨实验或跨主机的生产互斥能力。不要将凭据或未脱敏的原始网络响应放进事件文件。

## 分步回放

一次输入一个 JSON 数组，事件按顺序逐条提交到 SQLite。中断后先省略文件参数查状态，只提供尚未处理的事件。错误不会撤销之前已完成的批次。输入为离线归一化记录，不能直接粘贴平台原始响应。

| 事件 | 必要信息及结果 |
|---|---|
| prepare | snapshot 指定 mode=offline、handoff 交接快照、day_budget、remaining、capacity、glb_basis、excluded 指纹、fields 和 candidates。按交集预占，记录 INTENT。查看 pending 获取指纹 |
| accepted | batch 与非空 location 表示有受理证据。不能据此释放外槽 |
| progress / query_429 / stall | batch 指定当前批号。按输入更新有效进度、只记录限流或标记一次待降档。stall 是已确认卡顿的回放，不自动推断超时 |
| capacity_rejected | 仅当 INTENT 且 confirmed_unaccepted=true。解除预占，下一批降一档；第 6 档再遇阻进入 HALTED |
| complete | ACCEPTED 批号和全量 receipts。按指纹匹配、验证父本与表达式、地区、股票池、子本 ID 和反向关联。允许乱序。缺映射转 UNCERTAIN |
| uncertain / reconcile | 受理不明先停止。reconcile 只允许一次，以同批全量 receipts 补证；若仍缺失，记 RESULTS_UNOBSERVED 并阻断后续批次。没有真正的网络重试 |

- 连续回测在仅有地区集合不一致时，按原受理位置和终态父本 ID 进行一次只读复核。若复核后完整子本 ID 集合仍与预估地区不同，记录 `REGION_MISMATCH_SKIPPED`、实际地区及实际消耗，封存该 seed，其余父本正常结算。未知受理、非终态、缺失 ID 或其他校验错误继续阻断批次。

- 字段元数据逐项提供 dataset、category、regions。glb_basis 只接受 active_theme 或 user_request 作为含 GLB 的回放依据。excluded 应包含外部排重指纹。固定内批 8 → 7 → 6，未选中行不写入父本表，下次仍需传入待选清单。档位、在途和已用指纹由本实验保存。
- day_budget 为本实验纽约日内子本上限，remaining 为当前余额快照，capacity 为本次可容纳的子本数。分别比较，已完成消耗不从平台余额重复扣除。失败回执提供 status、simulation、fingerprint 和实际 charged；不能确认实际消耗时留待核实。
- 父本 final 是已有的独立终检结论，PASS 时 included 列明随父本入池的子 ID。子本 other 汇总其余前置硬检查，不包含 PC 和主题匹配。ladder 和 subpool 使用平台检查结果。sc、pc、pool_corr 和 route7_corr 为已有数值证据，缺失留空，禁止用零填充。外部证据的来源、日期、同区可比性需另核。
- 六轮上限依靠稳定 seed。跨表达式修改保留相同 seed，历史版本分别保存。精修比较在 [refinement.py](refinement.py) 中单独验证，当前不会自动产生新表达式或替换冠军。
- [实施清单](../docs/整理与研究/workflow/D1_ARC_ROUTE8_IMPLEMENTATION_CHECKLIST.md) 中的服务隔离、平台配额、真实回执和现场回切仍需单独验收。
