import os
from typing import Any, Dict, List

def _env_bool(name: str, default: bool = False) -> bool:
    v = os.getenv(name)
    if v is None:
        return default
    v = str(v).strip().lower()
    return v in ("1", "true", "yes", "y", "on")

def _validate_shell(cmd: str) -> Dict[str, Any]:
    try:
        from agent_output.phaseA.files.safety_validator import validate_command  # type: ignore
    except Exception:
        validate_command = None
    if validate_command:
        res = validate_command(cmd)
        return res or {"risk_level": "UNKNOWN", "blocked": False, "reasons": [], "predicted_effects": []}
    return {"risk_level": "UNKNOWN", "blocked": False, "reasons": [], "predicted_effects": []}

def _alternatives_for_step(failed_step: Dict[str, Any], context: Dict[str, Any]) -> List[Dict[str, Any]]:
    kind = (failed_step.get("kind") or "").lower()
    label = failed_step.get("label") or ""
    issue = (context.get("issue") or "").lower()
    intent = (context.get("intent") or "general").lower()
    alts: List[Dict[str, Any]] = []
    if intent in ("network", "wifi"):
        curated = [
            ("Reset Winsock catalog", "netsh winsock reset"),
            ("Reset IP stack", "netsh int ip reset"),
        ]
        for i, (desc, cmd) in enumerate(curated, start=1):
            verdict = _validate_shell(cmd)
            if not verdict.get("blocked", False):
                alts.append({
                    "id": f"rw_net_{i}",
                    "label": desc,
                    "kind": "shell",
                    "payload": {"command": cmd},
                    "needs_admin": True,
                    "risk_level": verdict.get("risk_level", "LOW"),
                })
    elif intent in ("performance", "slow", "high_cpu"):
        cmd = "sfc /scannow"
        verdict = _validate_shell(cmd)
        if not verdict.get("blocked", False):
            alts.append({
                "id": "rw_perf_1",
                "label": "Repair system files (sfc)",
                "kind": "shell",
                "payload": {"command": cmd},
                "needs_admin": True,
                "risk_level": verdict.get("risk_level", "MEDIUM"),
            })
    else:
        cmd = "DISM /Online /Cleanup-Image /RestoreHealth"
        verdict = _validate_shell(cmd)
        if not verdict.get("blocked", False):
            alts.append({
                "id": "rw_gen_1",
                "label": "Repair Windows image (DISM)",
                "kind": "shell",
                "payload": {"command": cmd},
                "needs_admin": True,
                "risk_level": verdict.get("risk_level", "MEDIUM"),
            })
    return alts

def rewrite_plan(old_plan: List[Dict[str, Any]], failed_step: Dict[str, Any], context: Dict[str, Any]) -> List[Dict[str, Any]]:
    use_rewriter = _env_bool("ENABLE_PLAN_REWRITER", False)
    if not use_rewriter:
        return []
    return _alternatives_for_step(failed_step, context)
