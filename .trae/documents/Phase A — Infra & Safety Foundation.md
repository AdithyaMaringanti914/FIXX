## Repo Scan Summary
- Execution calls spread across multiple modules:
  - `executor.py` uses `subprocess.Popen` and `subprocess.run` for Windows tools (taskmgr, ms-settings, netsh, powershell) [executor.py:21,29,35,49,55,64,72,80,89,96,107,109,111,116,124,130,139,183–187].
  - `main.py` implements `run_cmd` via `subprocess.run` and issues maintenance shell commands [main.py:74–91,194–201].
  - `security_tools.py` wraps PowerShell via `_run_ps` and calls `netsh`, Defender cmdlets [security_tools.py:8–12,50–55,57–64,70–73].
  - `flask_interface.py` orchestrates OS Comet endpoints and currently emits shell steps (e.g., Set‑MpPreference) [flask_interface.py:2073,2076].
  - `elevated_runner.py` is a separate CLI utility using `subprocess.run` [elevated_runner.py:29–35].
- Web endpoints to preserve:
  - Start run: `POST /os-comet/run` [flask_interface.py:1961].
  - Run status/control: `GET /os-comet/run/<id>/status`, `POST /os-comet/run/<id>/control` [flask_interface.py:2003,2198].
- No existing `config.py` or `runner.py`. Tests directory not present. CI not present.

## Phase A Scope Mapping
- Add feature flags in `config.py` (defaults OFF) with env overrides.
- Introduce single execution boundary: `runner.py` with `run_action(action, allow_execute=False, dry_run=False, safety_context=None)`; only `runner.py` (and whitelisted `elevated_runner.py`) may call `subprocess`.
- Add `safety_validator.py` stub behind `ENABLE_SAFETY_GUARDRAIL`.
- Refactor high‑risk modules to delegate to `runner.run_action` via thin shims, preserving public APIs and UI flows:
  - `executor.py`: replace direct Popen/run calls with `runner.run_action(...)`.
  - `main.py`: route `run_cmd(...)` and autonomous maintenance steps via `runner.run_action('shell', ...)`.
  - `security_tools.py`: implement `_run_ps` using `runner.run_action('powershell', ...)` and expose additional safe toggles.
  - `flask_interface.py`: no endpoint removal; adjust where shell payloads are constructed to prefer `python_tool` or `runner`-mediated actions, maintaining response shape.
- Deliver smoke verification, tests and CI artifacts under `agent_output/phaseA/` only; no commits.

## Files To Create/Modify
- New: `config.py`, `runner.py`, `safety_validator.py`.
- Modified: `executor.py`, `main.py`, `security_tools.py`, `flask_interface.py` (minimal shims only; endpoints unchanged).
- New outputs: `agent_output/phaseA/` tree with trace, patches, tests, CI, manifest, smoke script.

## Implementation Trace (ordered)
1. Create `config.py` with `ENABLE_REASONING`, `ENABLE_SAFETY_GUARDRAIL`, `ENABLE_PLAN_REWRITER`, `ENABLE_PREDICTIVE_DETECTOR`, `ENABLE_MEMORY` (all default False; env override via `os.getenv`) and tiny helper `flag(name)`.
2. Implement `safety_validator.py` with `validate_command(cmd_str)` returning `{risk_level, predicted_effects, blocked, reasons}`; activate only if `ENABLE_SAFETY_GUARDRAIL`.
3. Implement `runner.py`:
   - Public API: `run_action(action, allow_execute=False, dry_run=False, safety_context=None, command=None, timeout=60, shell=False)`.
   - Mapping registry: high‑level actions (`open_task_manager`, `open_services_manager`, `powershell`, `netsh`, `shell`) → concrete command builder.
   - Safety gate: call `safety_validator` when enabled; block/return simulated result if risky.
   - Execution: only here call `subprocess.run/Popen`; when `dry_run` or `allow_execute==False`, return structured simulation `{success: True, simulated: True, command, action, started_at, ended_at}` without executing.
   - Admin handoff: retain compatibility to `elevated_runner.py` by allowing `shell=True` when needed.
4. Refactor `executor.py` functions to delegate to `runner.run_action` while preserving signatures.
5. Refactor `main.py`:
   - `run_cmd` calls `runner.run_action('shell', allow_execute=True|False based on param, dry_run=False, command=command, shell=True)`.
   - Autonomous maintenance steps build actions with `allow_execute=False` unless explicitly allowed; structure preserved.
6. Refactor `security_tools.py`:
   - `_run_ps` → use `runner.run_action('powershell', allow_execute=True|False based on param, command=cmd)`.
   - Keep existing functions stable; add small helpers `set_defender_realtime`, `update_defender_signatures`, `set_firewall_enabled` (already present) routed via `runner`.
7. Minimal shim in `flask_interface.py` to prefer `python_tool` over raw shell in `_build_security_plan` and ensure any shell use is mediated through runner; endpoint contracts unchanged.
8. Generate Phase A artifacts under `agent_output/phaseA/`:
   - `implementation_trace.md` (this ordered list with rationales, risks, rollbacks).
   - `patches/` with unified diffs for each modified file.
   - `files/` with new files full content and modified-file excerpts (original + modified segments).
   - `tests/` with PyTest files specified below.
   - `ci/phaseA.yml` to run `smoke_verify.sh` and `pytest -q`.
   - `smoke_verify.sh` to enforce subprocess boundary and check undeleted tracked files.
   - `manifest.json` enumerating created/modified files.
   - `commit_plan.md` suggesting 3 small commits.

## Key Artifacts (content previews)
### config.py
```python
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
```

### safety_validator.py
```python
from typing import Dict

def validate_command(cmd_str: str) -> Dict:
    cmd = (cmd_str or "").lower()
    reasons = []
    risk = "low"
    blocked = False
    effects = []
    # Simple rules: block mass delete/system registry edits
    if " rm -rf" in cmd or ":\\windows\\" in cmd:
        risk = "high"; blocked = True; reasons.append("Destructive path pattern")
    if "reg delete" in cmd or "format " in cmd:
        risk = "high"; blocked = True; reasons.append("Registry/format operation")
    if "netsh" in cmd:
        risk = "medium"; effects.append("Network stack change")
    if "set-mppreference" in cmd:
        risk = "medium"; effects.append("Defender realtime toggle")
    return {"risk_level": risk, "predicted_effects": effects, "blocked": blocked, "reasons": reasons}
```

### runner.py (skeleton)
```python
import time, subprocess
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
        res = validate_command(command if isinstance(command, str) else " ".join(cmd))
        if res.get("blocked"):
            return {"success": False, "simulated": True, "blocked": True, "validator": res, "command": cmd, "action": action, "started_at": start, "ended_at": time.time()}
    if dry_run or not allow_execute:
        return {"success": True, "simulated": True, "blocked": False, "command": cmd, "action": action, "started_at": start, "ended_at": time.time()}
    try:
        completed = subprocess.run(cmd, shell=use_shell, capture_output=True, text=True, timeout=timeout)
        return {"success": completed.returncode == 0, "output": completed.stdout or "", "error": completed.stderr or "", "return_code": completed.returncode, "command": cmd, "action": action, "started_at": start, "ended_at": time.time()}
    except subprocess.TimeoutExpired:
        return {"success": False, "error": f"Timeout after {timeout}s", "return_code": 124, "command": cmd, "action": action, "started_at": start, "ended_at": time.time()}
```

### Refactor Patches (unified diff previews)

#### executor.py → delegate to runner
```diff
--- a/executor.py
+++ b/executor.py
@@
-import subprocess
+from runner import run_action
@@ def open_task_manager() -> bool:
-    subprocess.Popen(["taskmgr"])  # Opens Task Manager
-    return True
+    run_action("open_task_manager", allow_execute=True)
+    return True
@@ def scan_for_malware() -> bool:
-    subprocess.Popen([
-        "powershell",
-        "-Command",
-        "Start-MpScan -ScanType QuickScan"
-    ])
+    run_action("powershell", allow_execute=True, command="Start-MpScan -ScanType QuickScan")
     return True
@@ def check_network_status() -> str | bool:
-    net_json = subprocess.run(ps_cmd, capture_output=True, text=True, timeout=10)
+    net_json = run_action("powershell", allow_execute=True, command="(Get-NetAdapter | Select-Object Name,Status,LinkSpeed | ConvertTo-Json -Compress)")
-    wlan = subprocess.run(wlan_cmd, capture_output=True, text=True, timeout=10)
+    wlan = run_action("shell", allow_execute=True, command="netsh wlan show interfaces")
-    ping = subprocess.run(ping_cmd, capture_output=True, text=True, timeout=10)
+    ping = run_action("shell", allow_execute=True, command="ping -n 3 1.1.1.1")
```

#### main.py → route run_cmd and maintenance via runner
```diff
--- a/main.py
+++ b/main.py
@@
-import subprocess
+from runner import run_action
@@ def run_cmd(command, timeout=30):
-    proc = subprocess.run(
-        command,
-        shell=True,
-        capture_output=True,
-        text=True,
-        timeout=timeout,
-    )
+    res = run_action("shell", allow_execute=True, command=command, timeout=timeout, shell=True)
+    return {"success": res.get("success", False), "output": res.get("output",""), "error": res.get("error",""), "return_code": res.get("return_code", 0), "command": command}
@@ Autonomous maintenance
-            "ipconfig /flushdns",
+            # executed via runner
+            "ipconfig /flushdns",
```

#### security_tools.py → `_run_ps` via runner
```diff
--- a/security_tools.py
+++ b/security_tools.py
@@
-import subprocess
+from runner import run_action
@@ def _run_ps(cmd: str, timeout: int = 8) -> subprocess.CompletedProcess:
-    return subprocess.run([
-        "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd
-    ], capture_output=True, text=True, timeout=timeout)
+    res = run_action("powershell", allow_execute=True, command=cmd, timeout=timeout)
+    class _Completed:
+        def __init__(self, out, err, code):
+            self.stdout = out; self.stderr = err; self.returncode = code
+    return _Completed(res.get("output",""), res.get("error",""), res.get("return_code", 0))
```

#### flask_interface.py → keep endpoints, prefer python_tool; shell steps mediated
```diff
--- a/flask_interface.py
+++ b/flask_interface.py
@@ def _build_security_plan(signals: dict) -> list[ActionStep]:
-            steps.append(ActionStep(
-                id=secrets.token_hex(6),
-                label='Enable real-time protection',
-                kind='shell',
-                payload={'command': 'powershell -NoProfile -Command "Set-MpPreference -DisableRealtimeMonitoring $false"'},
-                needs_admin=True,
-                category='remediation',
-                status='pending',
-                logs=[]
-            ))
+            steps.append(ActionStep(
+                id=secrets.token_hex(6),
+                label='Enable real-time protection',
+                kind='python_tool',
+                payload={'tool_name': 'set_defender_realtime', 'params': {'enable': True}},
+                needs_admin=True,
+                category='remediation',
+                status='pending',
+                logs=[]
+            ))
```

### tests/
- `tests/test_cli_flags.py`
```python
import main

def test_monitor_env_default_enabled(monkeypatch):
    assert main._monitor_enabled_from_args_env([]) is True

def test_no_monitor_flag(monkeypatch):
    assert main._monitor_enabled_from_args_env(['--no-monitor']) is False
```
- `tests/test_api_legacy_endpoints.py`
```python
from flask_interface import create_app

def test_os_comet_run_returns_id():
    app = create_app(); client = app.test_client()
    rv = client.post('/os-comet/run', json={'issue':'wifi disconnects','allow_execute':False})
    assert rv.status_code == 200
    assert 'run_id' in rv.get_json()
```
- `tests/test_dry_run_behavior.py`
```python
from runner import run_action

def test_dry_run_never_executes(monkeypatch):
    res = run_action('shell', allow_execute=False, dry_run=True, command='echo hi')
    assert res.get('simulated') is True
    assert res.get('success') is True
```
- `tests/test_timeline_integrity.py`
```python
from flask_interface import create_app

def test_timeline_shape_preserved():
    app = create_app(); client = app.test_client()
    rv = client.post('/os-comet/run', json={'issue':'disk check','allow_execute':False,'dry_run':True})
    run_id = rv.get_json()['run_id']
    st = client.get(f'/os-comet/run/{run_id}/status').get_json()
    assert isinstance(st['timeline'], list)
```

### smoke_verify.sh
```bash
#!/usr/bin/env bash
set -euo pipefail
python -m pytest -q
# Verify no tracked file deletions vs origin/main (best-effort)
if git rev-parse --git-dir >/dev/null 2>&1; then
  git fetch origin main || true
  git diff --name-status origin/main... | awk '$1=="D"{print $2}' | sed '/^$/d' | tee /dev/stderr && exit 1 || true
fi
# Enforce subprocess boundary: allow runner.py and elevated_runner.py only
violations=$(grep -R --line-number -E "subprocess\.run|subprocess\.Popen" . --exclude-dir=agent_output --exclude=runner.py --exclude=elevated_runner.py || true)
if [ -n "$violations" ]; then
  echo "Subprocess usage outside runner.py/elevated_runner.py:"; echo "$violations"; exit 1
fi
```

### CI `ci/phaseA.yml`
```yaml
name: PhaseA CI
on:
  push:
    paths:
      - 'agent_output/phaseA/**'
  workflow_dispatch: {}
jobs:
  test:
    runs-on: windows-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.11' }
      - run: pip install -r requirements.txt || true
      - run: bash agent_output/phaseA/smoke_verify.sh
```

### manifest.json
```json
{
  "created": [
    "config.py", "runner.py", "safety_validator.py",
    "agent_output/phaseA/implementation_trace.md",
    "agent_output/phaseA/patches/*.diff",
    "agent_output/phaseA/tests/*.py",
    "agent_output/phaseA/ci/phaseA.yml",
    "agent_output/phaseA/smoke_verify.sh",
    "agent_output/phaseA/manifest.json",
    "agent_output/phaseA/commit_plan.md"
  ],
  "modified": ["executor.py", "main.py", "security_tools.py", "flask_interface.py"]
}
```

### commit_plan.md
1. Introduce flags and safety boundary: add `config.py`, `safety_validator.py`, `runner.py` with dry‑run and guardrails.
2. Migrate execution calls: refactor `executor.py`, `main.py`, `security_tools.py` to delegate to `runner.run_action` via shims; preserve public APIs.
3. Add Phase A quality gates: tests, smoke_verify, and CI YAML.

## Rollback Instructions
- For each refactor patch, keep a `.bak` or revert by applying inverse diff:
  - `executor.py`: revert to direct `subprocess.Popen/run` if runner causes regressions.
  - `main.py`: restore original `run_cmd` implementation and maintenance shell list.
  - `security_tools.py`: restore `_run_ps` to direct `subprocess.run` and revert helper additions.
  - `flask_interface.py`: retain original shell payload usage in `_build_security_plan`.
- Disable new features by leaving flags OFF (default) to minimize behaviour change.
- CI and smoke scripts live under `agent_output/phaseA/` only; safe to delete without affecting runtime.

## Next Step
Upon approval, I will generate the `agent_output/phaseA/` directory with the listed artifacts (trace, patches, tests, CI, smoke script, manifest, commit plan) and prepare patches for you to review without committing changes to the repository.