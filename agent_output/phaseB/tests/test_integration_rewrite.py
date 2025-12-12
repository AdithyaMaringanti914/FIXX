import os
from agent_output.phaseB.files.plan_rewriter import rewrite_plan

def test_integration_simulated_failure_triggers_rewrite():
    os.environ["ENABLE_PLAN_REWRITER"] = "true"
    run = {
        "issue": "wifi disconnects",
        "meta": {"intent": "network"},
        "timeline": [{"id": "s1", "title": "Reset Winsock", "status": "failed"}],
        "steps": [{"id": "s1", "label": "Reset Winsock", "kind": "shell", "payload": {"command": "netsh winsock reset"}}]
    }
    failed_idx = 0
    failed = run["steps"][failed_idx]
    alts = rewrite_plan(run["steps"], failed, {"issue": run["issue"], "intent": run["meta"]["intent"]})
    run["steps"].extend(alts)
    for j, alt in enumerate(alts):
        run["timeline"].append({"index": len(run["timeline"])+1, "id": alt["id"], "title": alt["label"], "status": "planned"})
    assert len(alts) >= 1
    assert any(s["status"] == "planned" for s in run["timeline"][-len(alts):])
