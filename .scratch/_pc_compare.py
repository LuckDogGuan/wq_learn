# -*- coding: utf-8 -*-
"""实测：ACTIVE(已提交) alpha vs UNSUBMITTED(未提交) alpha 的 PC 获取差异。只读。"""
import json
from wq_research_v2.auth_session import BrainAuthSession

# ACTIVE = 已提交(2025年OS阶段)；UNSUBMITTED = 从未提交
CASES = [
    ("889bj3jl", "ACTIVE"),
    ("rK3qPjpj", "ACTIVE"),
    ("wpmNbAY1", "ACTIVE"),
    ("akYK6pKv", "ACTIVE"),
    ("O06Jalg1", "UNSUBMITTED"),
    ("d59KLNoK", "UNSUBMITTED"),
]

auth = BrainAuthSession()
auth.authenticate()

for aid, kind in CASES:
    r = auth.get(f"/alphas/{aid}/correlations/prod", timeout=30)
    body = (r.text or "").strip()
    pc_max = None
    if r.status_code == 200 and body:
        try:
            j = json.loads(body)
            pc_max = j.get("max")
        except Exception:
            pass

    c = auth.get(f"/alphas/{aid}/check", timeout=30)
    pc_check_val = pc_check_res = None
    if c.status_code == 200 and (c.text or "").strip():
        try:
            d = json.loads(c.text)
            checks = d.get("is", {}).get("checks", []) if isinstance(d.get("is"), dict) else d.get("checks", [])
            for ch in checks:
                if ch.get("name") == "PROD_CORRELATION":
                    pc_check_val = ch.get("value")
                    pc_check_res = ch.get("result")
        except Exception:
            pass

    a = auth.get(f"/alphas/{aid}", timeout=30)
    status = prodcorr = None
    if a.status_code == 200 and (a.text or "").strip():
        try:
            d = json.loads(a.text)
            status = d.get("status")
            prodcorr = (d.get("is") or {}).get("prodCorrelation")
        except Exception:
            pass

    print(f"[{kind:11s}] {aid} | prod接口 max={pc_max} | check.PROD_CORRELATION val={pc_check_val}/{pc_check_res} "
          f"| status={status} prodCorr={prodcorr}")

auth.close()
