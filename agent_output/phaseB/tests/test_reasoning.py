import os
import json
from agent_output.phaseB.files.reasoning import infer_root_cause, PROMPT_TEMPLATE

def test_reasoning_fallback_returns_structure():
    os.environ["ENABLE_REASONING"] = "false"
    telemetry = {"cpu_percent": 85, "ram_total": 16_000_000_000, "ram_available": 1_000_000_000, "network_ping_ok": False}
    res = infer_root_cause("wifi disconnects and system slow", telemetry)
    assert isinstance(res, dict)
    assert isinstance(res.get("predicates"), list)
    assert isinstance(res.get("reasoning_tree"), list)
    assert isinstance(res.get("confidence"), float)
    assert "prompt_template" in res and PROMPT_TEMPLATE in res["prompt_template"]
    assert res.get("mode") == "fallback_rule_based"

def test_reasoning_enabled_flag_changes_mode():
    os.environ["ENABLE_REASONING"] = "true"
    res = infer_root_cause("windows update stuck", {"network_ping_ok": True})
    assert res.get("mode") == "enabled_rule_based"
    assert 0.0 <= res.get("confidence", 0.0) <= 1.0
