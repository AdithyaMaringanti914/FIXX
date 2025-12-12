import time
import subprocess
from typing import Optional, Dict, Any
from config import ENABLE_SAFETY_GUARDRAIL
try:
    from safety_validator import validate_command
except Exception:
    validate_command = None

_ACTIONS = {
  "open_task_manager": lambda _: {"cmd": ["taskmgr"], "shell": False},
  "powershell": lambda p: {"cmd": ["powershell","-NoProfile","-ExecutionPolicy","Bypass","-Command", p["command"]], "shell": False},
  "netsh": lambda p: {"cmd": ["netsh"] + (p.get("args") or []), "shell": False},
  "shell": lambda p: {"cmd": p["command"], "shell": True},
}

def run_action(action: str, allow_execute: bool=False, dry_run: bool=False, safety_context: Optional[Dict]=None, command: Optional[str]=None, timeout: int=60, shell: bool=False) -> Dict[str,Any]:
    start = time.time()
    params = {"command": command, "timeout": timeout, "shell": shell}
    spec = _ACTIONS.get(action, _ACTIONS["shell"])(params)
    cmd = spec["cmd"]
    use_shell = spec["shell"]
    if ENABLE_SAFETY_GUARDRAIL and validate_command:
        res = validate_command(command if isinstance(command, str) else (" ".join(cmd) if isinstance(cmd, list) else str(cmd)))
        if res.get("blocked"):
            return {"success": False, "simulated": True, "blocked": True, "validator": res, "command": cmd, "action": action, "started_at": start, "ended_at": time.time()}
    if dry_run or not allow_execute:
        return {"success": True, "simulated": True, "blocked": False, "command": cmd, "action": action, "started_at": start, "ended_at": time.time()}
    try:
        completed = subprocess.run(cmd, shell=use_shell, capture_output=True, text=True, timeout=timeout)
        return {"success": completed.returncode == 0, "output": completed.stdout or "", "error": completed.stderr or "", "return_code": completed.returncode, "command": cmd, "action": action, "started_at": start, "ended_at": time.time()}
    except subprocess.TimeoutExpired:
        return {"success": False, "error": f"Timeout after {timeout}s", "return_code": 124, "command": cmd, "action": action, "started_at": start, "ended_at": time.time()}
