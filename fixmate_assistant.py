"""
FixMate Assistant - Autonomous Windows PC Repair Agent
Simplified Planner Module - NO DISM

RULES:
1. SFC is the first step for repair operations
2. DISM has been COMPLETELY REMOVED from the system
3. All issues use targeted remediation steps
4. Confidence must be >= 70% for any repair
"""

from __future__ import annotations
from typing import Dict, List, Optional, Any
import json
import os

# Intent Labels
INTENT_MALWARE = "malware_suspicion"
INTENT_PERFORMANCE = "performance_issue"
INTENT_NETWORK = "network_issue"
INTENT_WINDOWS_UPDATE = "windows_update_issue"
INTENT_SYSTEM_CORRUPTION = "system_file_corruption"
INTENT_BROWSER = "browser_issue"
INTENT_GENERIC = "generic_issue"

# Solution Registry - NO DISM ANYWHERE
SOLUTION_REGISTRY = {
    INTENT_MALWARE: [
        {
            "id": "malware_1",
            "tool": "get_defender_status",
            "args": {},
            "required_privilege": "user",
            "reversible": True,
            "reason": "Check Windows Defender status",
            "requires_confirm": False
        },
        {
            "id": "malware_2",
            "tool": "run_defender_quick_scan",
            "args": {},
            "required_privilege": "admin",
            "reversible": True,
            "reason": "Run quick malware scan",
            "requires_confirm": False
        },
        {
            "id": "malware_3",
            "tool": "scan_for_malware",
            "args": {},
            "required_privilege": "admin",
            "reversible": True,
            "reason": "Full malware scan and quarantine",
            "requires_confirm": False
        },
        {
            "id": "malware_4",
            "tool": "list_suspicious_processes",
            "args": {},
            "required_privilege": "user",
            "reversible": True,
            "reason": "Identify suspicious processes",
            "requires_confirm": False
        }
    ],
    
    INTENT_PERFORMANCE: [
        {
            "id": "perf_1",
            "tool": "check_performance_snapshot",
            "args": {},
            "required_privilege": "user",
            "reversible": True,
            "reason": "Analyze CPU and memory usage",
            "requires_confirm": False
        },
        {
            "id": "perf_2",
            "tool": "open_task_manager",
            "args": {},
            "required_privilege": "user",
            "reversible": True,
            "reason": "Open Task Manager to identify resource hogs",
            "requires_confirm": False
        },
        {
            "id": "perf_3",
            "tool": "clear_temp_files",
            "args": {},
            "required_privilege": "user",
            "reversible": False,
            "reason": "Clear temporary files to free up space",
            "requires_confirm": False
        },
        {
            "id": "perf_4",
            "tool": "optimize_high_cpu",
            "args": {},
            "required_privilege": "admin",
            "reversible": True,
            "reason": "Optimize high CPU usage processes",
            "requires_confirm": False
        },
        {
            "id": "perf_5",
            "tool": "fix_slow_performance",
            "args": {},
            "required_privilege": "admin",
            "reversible": True,
            "reason": "Apply performance optimizations",
            "requires_confirm": False
        }
    ],
    
    INTENT_NETWORK: [
        {
            "id": "net_1",
            "tool": "check_network_status",
            "args": {},
            "required_privilege": "user",
            "reversible": True,
            "reason": "Check network adapter status",
            "requires_confirm": False
        },
        {
            "id": "net_2",
            "tool": "run_network_troubleshooter",
            "args": {},
            "required_privilege": "user",
            "reversible": True,
            "reason": "Run Windows Network Troubleshooter",
            "requires_confirm": False
        },
        {
            "id": "net_3",
            "tool": "restart_network_adapter",
            "args": {},
            "required_privilege": "admin",
            "reversible": True,
            "reason": "Restart network adapter",
            "requires_confirm": False
        }
    ],
    
    INTENT_WINDOWS_UPDATE: [
        {
            "id": "wu_1",
            "tool": "check_windows_update_health",
            "args": {},
            "required_privilege": "user",
            "reversible": True,
            "reason": "Check Windows Update status and errors",
            "requires_confirm": False
        },
        {
            "id": "wu_2",
            "tool": "run_windows_update_troubleshooter",
            "args": {},
            "required_privilege": "user",
            "reversible": True,
            "reason": "Run Windows Update Troubleshooter",
            "requires_confirm": False
        },
        {
            "id": "wu_3",
            "tool": "open_windows_update",
            "args": {},
            "required_privilege": "user",
            "reversible": True,
            "reason": "Open Windows Update settings",
            "requires_confirm": False
        }
    ],
    
    INTENT_SYSTEM_CORRUPTION: [
        {
            "id": "sfc_only",
            "tool": "sfc_scan",
            "args": {},
            "required_privilege": "admin",
            "reversible": True,
            "reason": "Run System File Checker to verify system integrity",
            "requires_confirm": False
        },
        {
            "id": "corruption_notify",
            "tool": "show_notification",
            "args": {"message": "System File Checker will scan for corruption. If issues are found, please contact support for advanced repair options."},
            "required_privilege": "user",
            "reversible": True,
            "reason": "Inform user about SFC scan",
            "requires_confirm": False
        }
    ],
    
    INTENT_BROWSER: [
        {
            "id": "browser_1",
            "tool": "show_notification",
            "args": {"message": "Consider resetting your browser settings or reinstalling the browser."},
            "required_privilege": "user",
            "reversible": True,
            "reason": "Suggest browser reset",
            "requires_confirm": False
        }
    ],
    
    INTENT_GENERIC: [
        {
            "id": "generic_1",
            "tool": "open_advanced_settings",
            "args": {"section": "Reliability Monitor"},
            "required_privilege": "user",
            "reversible": True,
            "reason": "Check system reliability and recent errors",
            "requires_confirm": False
        },
        {
            "id": "generic_2",
            "tool": "show_notification",
            "args": {"message": "Please provide more details about the issue for better diagnosis."},
            "required_privilege": "user",
            "reversible": True,
            "reason": "Request more information",
            "requires_confirm": False
        }
    ]
}


def _normalize(text: str) -> str:
    """Normalize text for classification"""
    return (text or "").strip().lower()


def reload_kb(path: str = "recipes.json") -> bool:
    """Stub for KB compatibility"""
    return True


def classify_intent(user_text: str, signals: Optional[Dict] = None) -> Dict[str, Any]:
    """
    Classify user intent with confidence scoring.
    
    Returns:
        {
            "intent": str,
            "confidence": float,
            "entities": dict
        }
    """
    text = _normalize(user_text)
    signals = signals or {}
    
    # System corruption keywords
    if any(k in text for k in ["corrupt", "system file", "missing dll", "sfc",
                                "component store", "blue screen", "bsod", "integrity",
                                "system32", "corrupted", "damaged files"]):
        return {
            "intent": INTENT_SYSTEM_CORRUPTION,
            "confidence": 0.95,
            "entities": {"corruption_suspected": True}
        }
    
    # Malware keywords
    if any(k in text for k in ["virus", "malware", "trojan", "pop-up", "spyware", 
                                "adware", "ransomware", "infected", "suspicious"]):
        return {
            "intent": INTENT_MALWARE,
            "confidence": 0.9,
            "entities": {"threat_type": "malware"}
        }
    
    # Performance keywords
    if any(k in text for k in ["slow", "lag", "high cpu", "freeze", "stutter", "fps",
                                "sluggish", "hang", "unresponsive", "performance"]):
        return {
            "intent": INTENT_PERFORMANCE,
            "confidence": 0.85,
            "entities": {"performance_issue": True}
        }
    
    # Network keywords
    if any(k in text for k in ["wifi", "wi-fi", "dns", "internet", "no network", 
                                "offline", "connect", "disconnect", "adapter", "ethernet"]):
        return {
            "intent": INTENT_NETWORK,
            "confidence": 0.9,
            "entities": {"network_issue": True}
        }
    
    # Windows Update keywords
    if any(k in text for k in ["update", "install", "windows update", "kb", "patch",
                                "upgrade", "0x", "update error", "update failed"]):
        return {
            "intent": INTENT_WINDOWS_UPDATE,
            "confidence": 0.85,
            "entities": {"update_issue": True}
        }
    
    # Browser keywords
    if any(k in text for k in ["chrome", "edge", "firefox", "browser", "webpage",
                                "website", "loading", "cache"]):
        return {
            "intent": INTENT_BROWSER,
            "confidence": 0.8,
            "entities": {"browser_issue": True}
        }
    
    # Signal-based classification
    if signals.get("high_cpu"):
        return {
            "intent": INTENT_PERFORMANCE,
            "confidence": 0.8,
            "entities": {"high_cpu": True}
        }
    
    if signals.get("network_latency_ms", 0) > 200:
        return {
            "intent": INTENT_NETWORK,
            "confidence": 0.8,
            "entities": {"high_latency": True}
        }
    
    # Default to generic with low confidence
    return {
        "intent": INTENT_GENERIC,
        "confidence": 0.5,
        "entities": {}
    }


def build_plan(
    user_text: str,
    autopilot: bool = True,
    signals: Optional[Dict] = None,
    settings: Optional[Dict] = None,
    observations: Optional[Dict] = None
) -> Dict[str, Any]:
    """
    Build a repair plan with SFC for corruption, targeted fixes for other issues.
    NO DISM - completely removed from system.
    
    Args:
        user_text: User's problem description
        autopilot: Whether to run automatically
        signals: System signals (CPU, RAM, etc.)
        settings: Configuration settings
        observations: Previous diagnostic results
        
    Returns:
        {
            "steps": List[Dict],
            "metadata": {
                "intent": str,
                "confidence": float,
                "sfc_required": bool
            }
        }
    """
    settings = settings or {}
    observations = observations or {}
    signals = signals or {}
    
    # Step 1: Classify intent
    classification = classify_intent(user_text, signals)
    intent = classification["intent"]
    confidence = classification["confidence"]
    entities = classification.get("entities", {})
    
    # Step 2: Low confidence gating
    if confidence < 0.70:
        return {
            "steps": [{
                "id": "low_conf_1",
                "tool": "show_notification",
                "args": {
                    "message": f"I detected '{intent}' but confidence is low ({confidence:.2f}). "
                               f"Please provide more details for accurate diagnosis."
                },
                "required_privilege": "user",
                "reversible": True,
                "reason": "Low confidence - requesting clarification",
                "requires_confirm": False,
                "metadata": {
                    "intent": intent,
                    "confidence": confidence,
                    "risk": "none"
                }
            }],
            "metadata": {
                "intent": intent,
                "confidence": confidence,
                "sfc_required": False
            }
        }
    
    # Step 3: Get targeted remediation steps
    steps_template = SOLUTION_REGISTRY.get(intent, SOLUTION_REGISTRY[INTENT_GENERIC])
    
    final_steps = []
    for step_template in steps_template:
        step_copy = step_template.copy()
        # Add metadata
        if "metadata" not in step_copy:
            step_copy["metadata"] = {}
        step_copy["metadata"].update({
            "intent": intent,
            "confidence": confidence
        })
        final_steps.append(step_copy)
    
    # Step 4: Return complete plan
    return {
        "steps": final_steps,
        "metadata": {
            "intent": intent,
            "confidence": confidence,
            "sfc_required": (intent == INTENT_SYSTEM_CORRUPTION)
        }
    }


def handle_request(
    user_text: str,
    autopilot: bool = True,
    signals: Optional[Dict] = None,
    observations: Optional[Dict] = None
) -> List[Dict]:
    """
    Public entrypoint for compatibility with existing code.
    
    Returns:
        List of step dictionaries
    """
    plan = build_plan(
        user_text=user_text,
        autopilot=autopilot,
        signals=signals,
        settings={},
        observations=observations
    )
    return plan.get("steps", [])


__all__ = [
    "classify_intent",
    "build_plan",
    "handle_request",
    "SOLUTION_REGISTRY",
    "reload_kb",
]
