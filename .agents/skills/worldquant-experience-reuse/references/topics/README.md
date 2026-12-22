# WorldQuant 通用优化经验分类专题索引

- 同步时间：`2026-12-22`｜权威机器可读源：[rules.jsonl](../rules.jsonl)（共 **90** 条原子规则）
- **按需加载原则**：遇到具体问题时只打开对应专题文件，避免一次把全部规则塞入上下文；涉及争议或需溯源时再按 `rule_id` 回查 `rules.jsonl` 与 [source-index.jsonl](../source-index.jsonl)。
- **纯度边界**：全部专题仅沉淀跨项目通用的 WorldQuant Alpha 研究与优化逻辑；服务器、调度、库存等项目专属内容保留在各自原档，不进入本目录。

| 专题文件 | 覆盖主题 | 规则数 | 典型适用场景 |
|---|---|---:|---|
| [operators-and-layers.md](operators-and-layers.md) | 算子语义、量纲与换层 | 15 | 换层(SW)、量纲/除零、rank/tail/winsorize/quantile/group_* 语义、算子权限 |
| [neutralization-and-risk.md](neutralization-and-risk.md) | 中性化、分组与风险模型 | 10 | 中性化粒度选择、风险中性留存、细分组集中度陷阱、残差隔离、GLB/EUR 冲突仲裁 |
| [correlation-pc-sc.md](correlation-pc-sc.md) | 相关性（PC / SC / PPAC）降相关与止损 | 25 | PC/SC 超标救援、有效/无效降相关杠杆、日频 .diff() 交集计算、饱和止损 |
| [fitness-margin-tvr.md](fitness-margin-tvr.md) | Fitness、Margin、Turnover、Decay 与截断 | 12 | Fitness 12.5% 换手拐点、Margin 提升、hump vs target_tvr、Decay 粗网格与 truncation |
| [robustness-and-universe.md](robustness-and-universe.md) | 稳健性（2Y / 阶梯 / 子区 / 集中度 / 跨池迁移） | 8 | Sub-universe/2Y/IS Ladder/ASI 三项独立稳健检查、跨池迁移、ATOM 与组合精简 |
| [data-vector-missing.md](data-vector-missing.md) | 数据质量、VECTOR、缺失回填与时效 | 3 | VECTOR 归约、稀疏字段轻预处理、回填与时效算子、防未来函数与 AST 字段解析 |
| [methodology-and-platform.md](methodology-and-platform.md) | 研究方法论、对照纪律与平台语义 | 17 | 单轴 A/B、阳性对照、硬门槛门禁、作用域停用、QUICK/FULL 一致性、未观测/429 处理 |
