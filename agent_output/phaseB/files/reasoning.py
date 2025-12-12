import os
import re
from typing import Any, Dict, List, Tuple

PROMPT_TEMPLATE = """You are FixMate's troubleshooting reasoner.
Input:
- Issue: {issue_text}
- Telemetry: {telemetry}
Task:
1) Extract root-cause predicates as short boolean statements (<=6).
2) Build a compact reasoning tree showing cause→effect links.
3) Estimate confidence in [0.0–1.0].
Return JSON with keys: predicates[], reasoning_tree, confidence."""

def _env_bool(name: str, default: bool = False) -> bool:
    v = os.getenv(name)
    if v is None:
        return default
    v = str(v).strip().lower()
    return v in ("1", "true", "yes", "y", "on")

def _heuristics(issue_text: str, telemetry: Dict[str, Any]) -> Tuple[List[str], List[Dict[str, Any]], float]:
    t = (issue_text or "").lower()
    preds: List[str] = []
    tree: List[Dict[str, Any]] = []
    conf = 0.35
    high_cpu = bool(telemetry.get("cpu_percent", 0) >= 80)
    low_ram = False
    try:
        rt = telemetry.get("ram_total")
        ra = telemetry.get("ram_available")
        if isinstance(rt, (int, float)) and isinstance(ra, (int, float)) and rt > 0:
            low_ram = (float(ra) / float(rt)) < 0.15
    except Exception:
        pass
    net_bad = not bool(telemetry.get("network_ping_ok", True))
    if any(k in t for k in ["wifi", "internet", "disconnect", "flapping"]):
        preds.append("network_instability")
        preds.append("dns_cache_stale") if "dns" in t else None
        if net_bad:
            preds.append("packet_loss_or_latency")
        tree.append({"cause": "network_stack_degraded", "effects": ["intermittent_connectivity", "high_latency"]})
        conf = 0.6 if net_bad else 0.5
    if any(k in t for k in ["slow", "lag", "freeze", "high cpu", "cpu 100"]):
        if high_cpu:
            preds.append("cpu_saturation")
        if low_ram:
            preds.append("memory_pressure")
        tree.append({"cause": "resource_contention", "effects": ["poor_responsiveness", "ui_stutter"]})
        conf = max(conf, 0.55 if (high_cpu or low_ram) else 0.45)
    if any(k in t for k in ["windows update", "update stuck", "0x8", "0x80"]):
        preds.append("windows_update_cache_corruption")
        tree.append({"cause": "update_pipeline_error", "effects": ["patch_failure", "rollback_attempts"]})
        conf = max(conf, 0.5)
    if not preds:
        preds.append("insufficient_signals")
        tree.append({"cause": "unknown", "effects": ["requires_additional_diagnostics"]})
        conf = 0.3
    # Bound and round
    conf = max(0.0, min(1.0, float(conf)))
    return preds, tree, round(conf, 2)

def infer_root_cause(issue_text: str, telemetry: Dict[str, Any]) -> Dict[str, Any]:
    use_reasoning = _env_bool("ENABLE_REASONING", False)
    if not use_reasoning:
        preds, tree, conf = _heuristics(issue_text, telemetry)
        return {
            "predicates": preds,
            "reasoning_tree": tree,
            "confidence": conf,
            "prompt_template": PROMPT_TEMPLATE,
            "mode": "fallback_rule_based"
        }
    preds, tree, conf = _heuristics(issue_text, telemetry)
    return {
        "predicates": preds,
        "reasoning_tree": tree,
        "confidence": conf,
        "prompt_template": PROMPT_TEMPLATE,
        "mode": "enabled_rule_based"
    }
