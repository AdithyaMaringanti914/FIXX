from typing import Dict

def validate_command(cmd_str: str) -> Dict:
    cmd = (cmd_str or "").lower()
    reasons = []
    risk = "low"
    blocked = False
    effects = []
    if " rm -rf" in cmd or ":\\windows\\" in cmd:
        risk = "high"; blocked = True; reasons.append("destructive path pattern")
    if "reg delete" in cmd or "format " in cmd:
        risk = "high"; blocked = True; reasons.append("registry/format operation")
    if "netsh" in cmd:
        risk = "medium"; effects.append("network stack change")
    if "set-mppreference" in cmd:
        risk = "medium"; effects.append("defender realtime toggle")
    return {"risk_level": risk, "predicted_effects": effects, "blocked": blocked, "reasons": reasons}
