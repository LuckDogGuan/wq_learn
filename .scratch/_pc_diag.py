# -*- coding: utf-8 -*-
"""PC 获取诊断：测 correlations/prod + check 里的 PROD_CORRELATION 当前状态。只读。"""
import json
from wq_research_v2.auth_session import BrainAuthSession

ALPHAS = ["O06Jalg1", "d59KLNoK", "WjYxmdNP"]

auth = BrainAuthSession()
auth.authenticate()

for aid in ALPHAS:
    r = auth.get(f"/alphas/{aid}/correlations/prod", timeout=30)
    print(f"[{aid}] /correlations/prod -> http {r.status_code}, body={repr((r.text or '')[:200])}")

    c = auth.get(f"/alphas/{aid}/check", timeout=30)
    pc_val = pc_res = None
    if c.status_code == 200 and (c.text or "").strip():
        try:
            d = json.loads(c.text)
            checks = d.get("is", {}).get("checks", []) if isinstance(d.get("is"), dict) else d.get("checks", [])
            for ch in checks:
                if ch.get("name") == "PROD_CORRELATION":
                    pc_val = ch.get("value")
                    pc_res = ch.get("result")
        except Exception:
            pass
    print(f"[{aid}] /check PROD_CORRELATION -> value={pc_val}, result={pc_res}")

    # alpha 详情里的 prodCorrelation / 状态 / 提交时间
    a = auth.get(f"/alphas/{aid}", timeout=30)
    if a.status_code == 200 and (a.text or "").strip():
        try:
            d = json.loads(a.text)
            isd = d.get("is") or {}
            print(f"[{aid}] status={d.get('status')} dateSubmitted={d.get('dateSubmitted')} "
                  f"prodCorr={isd.get('prodCorrelation')} sharpe={isd.get('sharpe')}")
        except Exception:
            pass
    print("-" * 60)

auth.close()
