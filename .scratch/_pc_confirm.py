# -*- coding: utf-8 -*-
"""补充实测：确认 PC 是否全面恢复（含之前一直空体的 WjYxmdNP + 最新 FULL 因子）。只读。"""
import json
from wq_research_v2.auth_session import BrainAuthSession

IDS = ["WjYxmdNP", "vRY71j5z", "E5mn6lq1", "N1KEN7ge", "VkMQx72Y"]

auth = BrainAuthSession()
auth.authenticate()

for aid in IDS:
    r = auth.get(f"/alphas/{aid}/correlations/prod", timeout=30)
    body = (r.text or "").strip()
    pc_max = None
    if r.status_code == 200 and body:
        try:
            pc_max = json.loads(body).get("max")
        except Exception:
            pass
    print(f"{aid} | prod接口 http={r.status_code} max={pc_max} body前80={repr(body[:80])}")

auth.close()
