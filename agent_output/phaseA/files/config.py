import os

def _env_bool(name: str, default: bool=False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    v = str(val).strip().lower()
    return v in ("1","true","yes","on")

ENABLE_REASONING = _env_bool("ENABLE_REASONING", False)
ENABLE_SAFETY_GUARDRAIL = _env_bool("ENABLE_SAFETY_GUARDRAIL", False)
ENABLE_PLAN_REWRITER = _env_bool("ENABLE_PLAN_REWRITER", False)
ENABLE_PREDICTIVE_DETECTOR = _env_bool("ENABLE_PREDICTIVE_DETECTOR", False)
ENABLE_MEMORY = _env_bool("ENABLE_MEMORY", False)

def flag(name: str) -> bool:
    return globals().get(name, False)
