"""Purely local layer-order and smoothing-scope comparisons, separate from old ideas."""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "wq_research_v2" / "src"))
from wq_research_v2.expr_validator import (
    BinOpNode, CallNode, ExprValidator, IdentNode, LiteralNode, UnaryOpNode, _Parser, tokenize,
)

OUTPUT = ROOT / "docs" / "整理与研究" / "因子研究经验"
from factor_ledger_audit import analyze_expression

validator = ExprValidator()
ideas = json.loads((OUTPUT / "新骨架研究卡.json").read_text("utf-8"))
with (OUTPUT / "全局覆盖" / "全历史表达式骨架.csv").open(encoding="utf-8-sig") as f:
    historical = {row["skeleton"]: int(row["guangzhou_observed"]) for row in csv.DictReader(f)}


def parse(expression):
    return _Parser(tokenize(expression)).parse()


def signature(node):
    if isinstance(node, CallNode):
        return (node.name, tuple(signature(child) for child in node.args),
                tuple((key, signature(value)) for key, value in sorted(node.kwargs.items())))
    if isinstance(node, IdentNode):
        return ("field", node.name)
    if isinstance(node, LiteralNode):
        return ("literal", repr(node.value))
    if isinstance(node, BinOpNode):
        return ("binary", node.op, signature(node.left), signature(node.right))
    if isinstance(node, UnaryOpNode):
        return ("unary", node.op, signature(node.operand))
    raise TypeError(type(node))


def adjacent_swaps(node):
    """Swap two calls along the first signal-argument chain, preserving other argument values."""
    if isinstance(node, CallNode):
        if node.args and isinstance(node.args[0], CallNode) and node.args[0].args:
            inner = node.args[0]
            new_inner = CallNode(node.name, [inner.args[0], *node.args[1:]], dict(node.kwargs))
            yield CallNode(inner.name, [new_inner, *inner.args[1:]], dict(inner.kwargs))
        for index, child in enumerate(node.args):
            for swapped in adjacent_swaps(child):
                yield CallNode(node.name, [*node.args[:index], swapped, *node.args[index+1:]], dict(node.kwargs))


def is_swap(left, right):
    target = signature(parse(right))
    return any(signature(swapped) == target for swapped in adjacent_swaps(parse(left)))


existing_rows = []
seen = {}
for card in ideas:
    candidate, alternative, baseline = card["variants"]
    strict = (candidate["settings"] == alternative["settings"] and
              is_swap(candidate["expression"], alternative["expression"]))
    existing_rows.append({
        "idea_id": card["id"], "comparison_kind": "ADJACENT_SIGNAL_SWAP" if strict else "MECHANISM_OR_MULTINODE",
        "candidate": candidate["expression"], "alternative": alternative["expression"],
        "settings_match": candidate["settings"] == alternative["settings"],
        "same_operator_set": candidate["operators"] == alternative["operators"],
        "baseline": baseline["expression"],
    })
    for variant in card["variants"]:
        seen.setdefault(variant["payload_fingerprint"], f"{card['id']}:{variant['arm']}")

new_groups = [
    ("SWAP-01", "USA", "TS ↔ CS：个股历史 IV 标准分还是当日 IV 分位的历史位置",
     "ADJACENT_SIGNAL_SWAP", [
         ("A", "ts_zscore(rank(opt3_volcallitm),66)"),
         ("B", "rank(ts_zscore(opt3_volcallitm,66))"),
     ], "单调排名后历史位置与历史异常后截面排名的计量不同。检查日度有效观测和次年方向。"),
    ("SWAP-02", "USA", "TS ↔ CS：个股相对历史分位与横截面标准差",
     "ADJACENT_SIGNAL_SWAP", [
         ("A", "ts_rank(zscore(headline_sentiment_average),22)"),
         ("B", "zscore(ts_rank(headline_sentiment_average,22))"),
     ], "截面标准分先做可能受每日活跃新闻数改变影响。比较中心、权重集中及同族相关。"),
    ("SWAP-03", "EUR", "TS ↔ Group：行业内异常程度的历史排名",
     "ADJACENT_SIGNAL_SWAP", [
         ("A", "ts_rank(group_zscore(aggregate_equity_value_institutions,industry),66)"),
         ("B", "group_zscore(ts_rank(aggregate_equity_value_institutions,66),industry)"),
     ], "持有值更新低频，应保留披露时点、ties、历史覆盖和同组样本。"),
    ("SWAP-04", "ASI", "Winsorize ↔ Group：先限制原值极端还是限制组内标准分极端",
     "ADJACENT_SIGNAL_SWAP", [
         ("A", "group_zscore(winsorize(security_holding_usd_value,std=3),industry)"),
         ("B", "winsorize(group_zscore(security_holding_usd_value,industry),std=3)"),
     ], "绝对持仓值与组内标准分的裁剪范围不同，监控组均值、极端股占比。"),
    ("SWAP-05", "ASI", "Signed power ↔ Group：压缩右偏持仓后组中性还是先减组中枢后压缩",
     "ADJACENT_SIGNAL_SWAP", [
         ("A", "group_neutralize(signed_power(security_holding_usd_value,0.5),industry)"),
         ("B", "signed_power(group_neutralize(security_holding_usd_value,industry),0.5)"),
     ], "幂变换在减均值前后不同，后者可能重新引入组暴露。比较残余行业暴露、集中度。"),
    ("SWAP-06", "GBR", "TS Backfill ↔ Group：历史补值是在原值空间还是同行相对空间",
     "ADJACENT_SIGNAL_SWAP", [
         ("A", "group_zscore(ts_backfill(vec_avg(rsk60_offer),21),industry)"),
         ("B", "ts_backfill(group_zscore(vec_avg(rsk60_offer),industry),21)"),
     ], "后者转移的是历史相对位置而非历史原始成本；单值向量亦可比较均值，需报告借券成本与标的覆盖。"),
    ("SWAP-07", "EUR", "Group Backfill ↔ TS Delta：先补齐行业数据还是补齐未知个股变动",
     "ADJACENT_SIGNAL_SWAP", [
         ("A", "ts_delta(group_backfill(directional_indicator_2,industry,21),22)"),
         ("B", "group_backfill(ts_delta(directional_indicator_2,22),industry,21)"),
     ], "同一行业缺失补值与跨期差分次序不同。检查发布日、NaN比例和是否把缺失掩盖为零。"),
    ("SWAP-08", "USA", "Pasteurize ↔ 平滑：先处理 universe 外值还是先平滑再处理",
     "ADJACENT_SIGNAL_SWAP", [
         ("A", "ts_mean(pasteurize(headline_sentiment_average),10)"),
         ("B", "pasteurize(ts_mean(headline_sentiment_average,10))"),
     ], "设置 pasteurization=ON 将可能使两臂等价；报告等价结果。若官方有效设置允许另作 OFF 对照，须独立验证且不算本对照。"),
    ("SWAP-09", "USA", "Winsorize ↔ TS：每日处理异常还是仅处理平滑后极端",
     "ADJACENT_SIGNAL_SWAP", [
         ("A", "ts_mean(winsorize(headline_sentiment_average,std=3),10)"),
         ("B", "winsorize(ts_mean(headline_sentiment_average,10),std=3)"),
     ], "识别短期尖刺传播与长期异常值的区别。尺度、窗口、裁剪标准完全固定。"),
    ("SWAP-10", "USA", "线性衰减 ↔ CS Rank：dense=true 同核对照",
     "ADJACENT_SIGNAL_SWAP", [
         ("A", "ts_decay_linear(rank(opt3_volcallitm),10,dense=true)"),
         ("B", "rank(ts_decay_linear(opt3_volcallitm,10,dense=true))"),
     ], "应用同样 dense 设置并保持10日窗，防止缺失值处理混进层序效应。"),
    ("SWAP-11", "USA", "目标换手位置与算子效应 2×2 实验（补 IDEA-44）",
     "TWO_BY_TWO_POSITION_AND_OPERATOR", [
         ("hump_after", "ts_target_tvr_hump(group_rank(headline_sentiment_average,industry),lambda_min=0,lambda_max=1,target_tvr=0.1)"),
         ("hump_before", "group_rank(ts_target_tvr_hump(headline_sentiment_average,lambda_min=0,lambda_max=1,target_tvr=0.1),industry)"),
         ("decay_after", "ts_target_tvr_decay(group_rank(headline_sentiment_average,industry),lambda_min=0,lambda_max=1,target_tvr=0.1)"),
         ("decay_before", "group_rank(ts_target_tvr_decay(headline_sentiment_average,lambda_min=0,lambda_max=1,target_tvr=0.1),industry)"),
     ], "比较两个固定算子各自前后置，再比较同位置 Hump/Decay 两算子。首尾两旧臂复用。"),
    ("SWAP-12", "EUR", "组合前后同一平滑核：A腿、B腿、双腿与融合后",
     "BRANCH_SCOPE_FOUR_ARMS", [
         ("A_only", "min(ts_mean(rank(scl12_sentiment),10),rank(scl12_buzz))"),
         ("B_only", "min(rank(scl12_sentiment),ts_mean(rank(scl12_buzz),10))"),
         ("A_and_B", "min(ts_mean(rank(scl12_sentiment),10),ts_mean(rank(scl12_buzz),10))"),
         ("post_mix", "ts_mean(min(rank(scl12_sentiment),rank(scl12_buzz)),10)"),
     ], "字段、各腿rank、min组合、同一10日均值保持不变。平滑操作在一腿/双腿/合成后作用域不同，双腿臂计算次数变化是实验轴组成，单独记录而不冒充同多重集换层。"),
    ("SWAP-13", "USA", "条件门控与时间平滑作用域",
     "BRANCH_SCOPE_GATE", [
         ("daily_gate", "ts_mean(if_else(greater(rank(headline_news_count_normalized),0.6),headline_sentiment_average,0),10)"),
         ("current_gate", "if_else(greater(rank(headline_news_count_normalized),0.6),ts_mean(headline_sentiment_average,10),0)"),
     ], "门槛、字段、窗口和中心相同，一臂逐历史日门控后平滑，一臂仅今日条件约束历史情绪。记录门控覆盖与实际NaN传播。"),
    ("SWAP-14", "ASI", "Tail ↔ Group Rank：原始0–1评分与组内0–1分位的中部抑制",
     "ADJACENT_SIGNAL_SWAP", [
         ("A", "tail(group_rank(imb5_score,industry),lower=0.35,upper=0.65,newval=0.5)"),
         ("B", "group_rank(tail(imb5_score,lower=0.35,upper=0.65,newval=0.5),industry)"),
     ], "两个输入范围均为0–1但统计含义不同，需核实际平台字段尺度、ties、平仓率及集中度。"),
]

settings_by_coord = {}
for card in ideas:
    settings_by_coord.setdefault(card["coordinate"], card["variants"][0]["settings"])
fields_by_coord = {}
for coord in settings_by_coord:
    filepath = ROOT / "data" / "job_os" / "metadata" / (coord + ".json")
    blob = json.loads(filepath.read_text("utf-8"))
    fields_by_coord[coord] = {r["id"]: r for r in blob["fields"]}

rows = []
new_payloads = set()
for group, coord, title, mode, arms, note in new_groups:
    settings = settings_by_coord[coord]
    if mode == "ADJACENT_SIGNAL_SWAP":
        assert is_swap(arms[0][1], arms[1][1]), group
    if mode == "TWO_BY_TWO_POSITION_AND_OPERATOR":
        assert is_swap(arms[0][1], arms[1][1]) and is_swap(arms[2][1], arms[3][1]), group
    for arm, expression in arms:
        result = validator.validate(expression, settings)
        assert result.valid, (group, arm, result.errors)
        fields = [fields_by_coord[coord][key] for key in result.fields_used]
        categories = sorted({field["category"]["id"] for field in fields})
        assert len(categories) <= 2
        owner = seen.get(result.payload_fingerprint, "")
        if not owner:
            seen[result.payload_fingerprint] = group + ":" + arm
            new_payloads.add(result.payload_fingerprint)
        shape = analyze_expression(expression)[-1]
        rows.append({
            "group_id": group, "group_title": title, "comparison_kind": mode, "coordinate": coord,
            "arm": arm, "expression": expression, "settings_json": json.dumps(settings, ensure_ascii=False),
            "field_types": "; ".join(f"{field['id']}={field['type']}" for field in fields),
            "categories": " + ".join(categories), "datasets": "; ".join(sorted({field["dataset"]["id"] for field in fields})),
            "operator_calls": result.total_counted_calls, "signature": shape,
            "history_observed": historical.get(shape, 0), "history_snapshot": "广州主库+隔离/旧库/ARC可读历史",
            "local_validation": "PASS", "warnings": " | ".join(result.warnings),
            "payload_fingerprint": result.payload_fingerprint, "duplicate_of": owner,
            "planned_status": "USE_SHARED_BASELINE" if owner else "NOT_RUN", "reject_or_check": note,
            "source": f"data/job_os/metadata/{coord}.json (historical field snapshot)",
        })

for data, file in ((existing_rows, "原174条对照类型.csv"), (rows, "严格换层扩展实验.csv")):
    with (OUTPUT / file).open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)

strict_existing = [row["idea_id"] for row in existing_rows if row["comparison_kind"] == "ADJACENT_SIGNAL_SWAP"]
counts = Counter(row["comparison_kind"] for row in existing_rows)
print("existing", counts, "new_groups", len(new_groups), "arm_positions", len(rows), "new_payloads", len(new_payloads))
out = [
    "# 真正换层与作用域对照（独立增补）", "",
    "广州主代理严筛历史显式父子对照（同坐标、FULL、同字段、同算子集合、其余设置一致）未找到足够对照来确认位置变化的独立贡献；已有的换层成功记录多伴随中性化、窗口、第二腿或分布重塑等条件变化。这个历史缺口只针对可匹配父子记录，任意 Alpha 未登记亲缘或没有设置证据时不能作因果归因。", "",
    f"原库 58 组中，{len(strict_existing)} 组满足严格的第一信号参数相邻 AST 交换，同时保有完全相同设置、同一字段、相同算子及原参数；其余 {len(existing_rows)-len(strict_existing)} 组包含机制差别、参数或多节点变化。分类逐组记录在 [原174条对照类型.csv](原174条对照类型.csv)。", "",
    "原库可直接作为同位置交换的组为 " + "、".join(strict_existing) + "。即使语法上是严格交换，算子输入尺度、时间对齐、数据覆盖改变也是假设研究对象，应监控输出分布及持仓变化。IDEA-42 本意是保序无效性的语义反例，不作为可独立交付 Alpha。", "",
    f"增补 {len(new_groups)} 组，共 {len(rows)} 个对照位置，去重后在原174条之外新增 {len(new_payloads)} 个载荷。所有通过仓库 ExprValidator 静态语法，按旧字段快照逐行核对最多两类。未做线上模拟，旧快照与现有平台权限需复核。GLB 跨地区试验仍按 opt-in，向量只能在矩阵输出后交换 TS/CS/Group，未经证实支持 VECTOR 输入的算子不可施加在原生 VECTOR 前。", "",
    "[完整表达式、设置、字段来源、精确去重与历史同AST数](严格换层扩展实验.csv)", "",
]
for group, coord, title, mode, _, note in new_groups:
    out += [f"## {group} {title}", "", f"坐标 {coord}，对照类型 `{mode}`。", ""]
    for row in [item for item in rows if item["group_id"] == group]:
        out += [f"- {row['arm']}　`{row['expression']}`；广州可读历史同结构 {row['history_observed']} 条。"
                + (f"复用 {row['duplicate_of']}。" if row["duplicate_of"] else "")]
    out += ["", note, ""]
out += ["## 验收", "", "每个比较以同模式、同日、同字段、同 Universe、同 D1 设置跑完整配对。第一轮只改位置或明确的作用域，分别收录改前改后表达式、Sharpe、Fitness、Turnover、Returns、Margin、覆盖率、适用区域检查、2Y、RN、SC/PC。若两个输出语义一致或指标相同，作为等价性知识；若端点不返回结果，单独标未观测。所列新载荷可直接在实验表中预校验后分批候选，正式执行前再次检查字段及历史去重。", ""]
(OUTPUT / "严格换层对照专项.md").write_text("\n".join(out), encoding="utf-8")
