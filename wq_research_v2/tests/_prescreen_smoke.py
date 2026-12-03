"""预筛集成冒烟测试：验证 evaluate() 在完整流程中正确落地低夏普/厂字型排除。"""
import json
import os
import tempfile
from contextlib import closing
from pathlib import Path

from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.alpha_screen_store import ScreenStore
from wq_research_v2.alpha_screening import BatchScreen

SETTINGS = {"instrumentType": "EQUITY", "region": "EUR", "universe": "TOP1200", "delay": 1,
            "neutralization": "INDUSTRY", "simulationMode": "FULL", "maxTrade": "OFF"}
EMPTY_THEMES = {"themes": [], "pure_quota": {}}


def checks():
    return [{"name": n, "result": "PASS"} for n in ("LOW_SHARPE", "LOW_FITNESS", "LOW_TURNOVER",
            "HIGH_TURNOVER", "CONCENTRATED_WEIGHT", "LOW_SUB_UNIVERSE_SHARPE")] + [
        {"name": "IS_LADDER_SHARPE", "result": "PASS", "value": 2.20, "limit": 1.58}]


def main():
    tmp = tempfile.mkdtemp(prefix="psmoke_")
    source = Path(tmp) / "source.db"
    ledger = LedgerStore(source)
    ledger._conn.execute("""INSERT INTO experiment_batches
        (batch_id,queue_type,source_side,region,universe,delay,simulation_mode,slots_required,status,created_at_utc,updated_at_utc,est_platform_date)
        VALUES ('sample','NORMAL','ADMIN_ORIGINAL','EUR','TOP1200',1,'FULL',1,'RUNNING','2026-12-02','2026-12-02','2026-12-02')""")
    for key, alpha_id, mode, status, sharpe in (
        ("a", "sampleLowSharpe", "FULL", "COMPLETED_FULL", 0.3),   # 低夏普 -> EXCLUDED_LOW_SHARPE
        ("b", "sampleQuick", "QUICK", "COMPLETED_QUICK", 2.3),      # QUICK
        ("c", "sampleGood", "FULL", "COMPLETED_FULL", 2.3),         # 正常 -> 进硬检
    ):
        ledger._conn.execute("""INSERT INTO sim_tasks
            (task_id,batch_id,payload_fingerprint,canonical_dedup_key,source_side,queue_type,region,universe,delay,
             simulation_mode,expression,settings_json,status,alpha_id,sharpe,fitness,margin,turnover,checks_json)
            VALUES (?,'sample',?,?,'ADMIN_ORIGINAL','NORMAL','EUR','TOP1200',1,?,'rank(close)',?,?,?,?,1.1,0.001,0.2,?)""",
            (key, key, key, mode, json.dumps({**SETTINGS, "simulationMode": mode}), status, alpha_id, sharpe, json.dumps(checks())))
    ledger._conn.commit()
    ledger.close()

    with closing(ScreenStore(os.path.join(tmp, "screen.db"))) as store:
        runner = BatchScreen(store, None, EMPTY_THEMES, 0)
        runner.scan({"ledger": source}, {"scope": "test"}, apply_tags=False)
        st = store.status()
        print("candidates:", st["candidates"])
        print("ra_hard:", st["stages"]["ra_hard"])
        cand = st["candidates"]
        assert cand.get("EXCLUDED_LOW_SHARPE") == 1, cand
        assert cand.get("QUICK") == 1, cand
        assert cand.get("FULL") == 1, cand
        assert st["stages"]["ra_hard"] == {"PASS": 1}, st["stages"]["ra_hard"]
    print("SMOKE OK")


if __name__ == "__main__":
    main()
