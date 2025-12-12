import os
from agent_output.phaseB.files.plan_rewriter import rewrite_plan

def test_plan_rewriter_network_alternatives():
    os.environ["ENABLE_PLAN_REWRITER"] = "true"
    old_plan = []
    failed_step = {"id": "nw1", "label": "Flush DNS", "kind": "shell", "payload": {"command": "ipconfig /flushdns"}}
    context = {"issue": "wifi disconnects", "intent": "network"}
    alts = rewrite_plan(old_plan, failed_step, context)
    assert isinstance(alts, list)
    assert len(alts) >= 1
    assert all('payload' in s and 'command' in s['payload'] for s in alts)
    assert all(s.get('needs_admin') for s in alts)

def test_plan_rewriter_respects_flag():
    os.environ["ENABLE_PLAN_REWRITER"] = "false"
    alts = rewrite_plan([], {"id":"x","label":"x","kind":"shell","payload":{}}, {"issue":"x","intent":"general"})
    assert alts == []
