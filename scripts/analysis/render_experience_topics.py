#!/usr/bin/env python3
"""Deterministically render categorized topic reference guides from rules.jsonl.

Keeps `.agents/skills/worldquant-experience-reuse/references/topics/` 100% in sync
with `rules.jsonl` after every incremental refresh without bloating SKILL.md.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
REF_DIR = REPO_ROOT / ".agents" / "skills" / "worldquant-experience-reuse" / "references"
DEFAULT_RULES_JSONL = REF_DIR / "rules.jsonl"
DEFAULT_TOPICS_DIR = REF_DIR / "topics"

TOPIC_BUCKETS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("operators-and-layers.md", "算子语义、量纲与换层", ("operator", "syntax", "layer", "transform", "expression", "skeleton")),
    ("neutralization-and-risk.md", "中性化、分组与风险模型", ("neutralization", "risk", "group", "style")),
    ("correlation-pc-sc.md", "相关性（PC / SC / PPAC）降相关与止损", ("correlation", "pc", "sc", "crowding", "novelty")),
    ("fitness-margin-tvr.md", "Fitness、Margin、Turnover、Decay 与截断", ("fitness", "turnover", "decay", "margin", "truncation", "parameter", "settings")),
    ("robustness-and-universe.md", "稳健性（2Y / 阶梯 / 子区 / 集中度 / 跨池迁移）", ("robustness", "universe", "subuniverse", "region", "ladder", "atom", "combo", "superalpha")),
    ("data-vector-missing.md", "数据质量、VECTOR、缺失回填与时效", ("data", "field", "dataset", "vector", "missing", "coverage")),
    ("methodology-and-platform.md", "研究方法论、对照纪律与平台语义", ("workflow", "platform", "process", "submission", "check", "methodology", "gate")),
)

SCENARIOS: dict[str, str] = {
    "operators-and-layers.md": "换层(SW)、量纲/除零、rank/tail/winsorize/quantile/group_* 语义、算子权限",
    "neutralization-and-risk.md": "中性化粒度选择、风险中性留存、细分组集中度陷阱、残差隔离、GLB/EUR 冲突仲裁",
    "correlation-pc-sc.md": "PC/SC 超标救援、有效/无效降相关杠杆、日频 .diff() 交集计算、饱和止损",
    "fitness-margin-tvr.md": "Fitness 12.5% 换手拐点、Margin 提升、hump vs target_tvr、Decay 粗网格与 truncation",
    "robustness-and-universe.md": "Sub-universe/2Y/IS Ladder/ASI 三项独立稳健检查、跨池迁移、ATOM 与组合精简",
    "data-vector-missing.md": "VECTOR 归约、稀疏字段轻预处理、回填与时效算子、防未来函数与 AST 字段解析",
    "methodology-and-platform.md": "单轴 A/B、阳性对照、硬门槛门禁、作用域停用、QUICK/FULL 一致性、未观测/429 处理",
}


def assign_topic(rule_obj: dict[str, Any]) -> str:
    cat = str(rule_obj.get("category") or "").lower()
    rid = str(rule_obj.get("id") or "").lower()
    text = f"{cat} {rid}"
    for fname, _title, kws in TOPIC_BUCKETS:
        if any(kw in text for kw in kws):
            return fname
    return "methodology-and-platform.md"


def render_topics(
    rules_path: Path = DEFAULT_RULES_JSONL,
    topics_dir: Path = DEFAULT_TOPICS_DIR,
    today: str | None = None,
) -> dict[str, int]:
    stamp = today or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    rules = [json.loads(line) for line in rules_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    topics_dir.mkdir(parents=True, exist_ok=True)

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rules:
        grouped[assign_topic(r)].append(r)

    index_lines = [
        "# WorldQuant 通用优化经验分类专题索引",
        "",
        f"- 同步时间：`{stamp}`｜权威机器可读源：[rules.jsonl](../rules.jsonl)（共 **{len(rules)}** 条原子规则）",
        "- **按需加载原则**：遇到具体问题时只打开对应专题文件，避免一次把全部规则塞入上下文；涉及争议或需溯源时再按 `rule_id` 回查 `rules.jsonl` 与 [source-index.jsonl](../source-index.jsonl)。",
        "- **纯度边界**：全部专题仅沉淀跨项目通用的 WorldQuant Alpha 研究与优化逻辑；服务器、调度、库存等项目专属内容保留在各自原档，不进入本目录。",
        "",
        "| 专题文件 | 覆盖主题 | 规则数 | 典型适用场景 |",
        "|---|---|---:|---|",
    ]

    counts: dict[str, int] = {}
    for fname, title, _kws in TOPIC_BUCKETS:
        rs = grouped[fname]
        counts[fname] = len(rs)
        index_lines.append(f"| [{fname}]({fname}) | {title} | {len(rs)} | {SCENARIOS[fname]} |")
        lines = [
            f"# {title}",
            "",
            f"> 所属索引：[分类专题总览](README.md)｜权威源：[rules.jsonl](../rules.jsonl)｜收录规则：**{len(rs)}** 条（更新：`{stamp}`）",
            "",
        ]
        for r in rs:
            sc = r.get("scope") or {}
            scope_bits = [f"{k}={','.join(map(str, v))}" for k, v in sc.items() if isinstance(v, list) and v]
            scope_str = "；".join(scope_bits) if scope_bits else "通用/未限坐标"
            lines += [
                f"## `{r['id']}`",
                f"- **等级与状态**：`{r['generality']}` · `{r['basis']}` · 置信度 `{r['confidence']}` · 状态 `{r['status']}` · 适用范围：{scope_str}",
                f"- **核心规则**：{r['rule']}",
                f"- **复用指引**：{r['reuse_instruction']}",
            ]
            if r.get("counterexamples"):
                lines.append(f"- **反例与代价**：{r['counterexamples']}")
            lines.append("")
        (topics_dir / fname).write_text("\n".join(lines), encoding="utf-8")

    (topics_dir / "README.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")
    return counts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Render categorized topic guides from rules.jsonl.")
    ap.add_argument("--rules", type=Path, default=DEFAULT_RULES_JSONL)
    ap.add_argument("--topics-dir", type=Path, default=DEFAULT_TOPICS_DIR)
    args = ap.parse_args(argv)
    counts = render_topics(args.rules, args.topics_dir)
    print(json.dumps({"total_rules": sum(counts.values()), "topics": counts}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
