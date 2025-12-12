import subprocess
import platform
import psutil
from typing import List, Dict, Any, Optional

IS_WINDOWS = platform.system().lower() == 'windows'

def _run_ps(cmd: str, timeout: int = 8) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
        capture_output=True, text=True, timeout=timeout
    )

def get_defender_status() -> Dict[str, Any]:
    if not IS_WINDOWS:
        return {"supported": False, "antivirus_enabled": None, "real_time_enabled": None, "last_quick_scan": None, "last_full_scan": None}
    try:
        ps = (
            "try { "
            "$s = Get-MpComputerStatus; "
            "$o = [ordered]@{ "
            "AntivirusEnabled=$s.AntivirusEnabled; "
            "RealTimeProtectionEnabled=$s.RealTimeProtectionEnabled; "
            "AMServiceEnabled=$s.AMServiceEnabled; "
            "NISEnabled=$s.NISEnabled; "
            "QuickScanEndTime=$s.QuickScanEndTime; "
            "FullScanEndTime=$s.FullScanEndTime; "
            "}; "
            "$o | ConvertTo-Json -Compress "
            "} catch { '{\"error\":\"mpstatus_failed\"}' }"
        )
        r = _run_ps(ps, timeout=6)
        out = (r.stdout or "").strip()
        import json
        data = json.loads(out) if out.startswith("{") else {}
        return {
            "supported": True,
            "antivirus_enabled": bool(data.get("AntivirusEnabled", False)),
            "real_time_enabled": bool(data.get("RealTimeProtectionEnabled", False)),
            "last_quick_scan": data.get("QuickScanEndTime"),
            "last_full_scan": data.get("FullScanEndTime")
        }
    except Exception:
        return {"supported": True, "antivirus_enabled": None, "real_time_enabled": None, "last_quick_scan": None, "last_full_scan": None}

def get_firewall_status() -> Dict[str, Any]:
    if not IS_WINDOWS:
        return {"supported": False, "on": None}
    try:
        r = subprocess.run(["netsh", "advfirewall", "show", "allprofiles"], capture_output=True, text=True, timeout=6)
        txt = (r.stdout or r.stderr or "").lower()
        on = "state on" in txt or "on (active)" in txt
        return {"supported": True, "on": bool(on)}
    except Exception:
        return {"supported": True, "on": None}

def set_firewall_enabled(enable: bool) -> bool:
    if not IS_WINDOWS:
        return False
    try:
        state = "True" if enable else "False"
        _run_ps(f"Set-NetFirewallProfile -Profile Domain,Public,Private -Enabled {state} | Out-Null", timeout=10)
        return True
    except Exception:
        return False

def run_defender_quick_scan() -> bool:
    if not IS_WINDOWS:
        return False
    try:
        _run_ps("Start-MpScan -ScanType QuickScan | Out-Null", timeout=10)
        return True
    except Exception:
        return False

def set_defender_realtime(enable: bool) -> bool:
    if not IS_WINDOWS:
        return False
    try:
        val = "$false" if enable else "$true"
        _run_ps(f"Set-MpPreference -DisableRealtimeMonitoring {val} | Out-Null", timeout=10)
        return True
    except Exception:
        return False

def update_defender_signatures() -> bool:
    if not IS_WINDOWS:
        return False
    try:
        _run_ps("Update-MpSignature | Out-Null", timeout=20)
        return True
    except Exception:
        return False

def list_startup_entries() -> List[Dict[str, Any]]:
    if not IS_WINDOWS:
        return []
    try:
        ps = "Get-CimInstance Win32_StartupCommand | Select-Object Name,Command,Location | ConvertTo-Json -Compress"
        r = _run_ps(ps, timeout=8)
        import json
        out = (r.stdout or "").strip()
        if not out:
            return []
        data = json.loads(out)
        if isinstance(data, dict):
            data = [data]
        entries = []
        for e in data:
            name = (e.get("Name") or "").strip()
            cmd = (e.get("Command") or "").strip()
            loc = (e.get("Location") or "").strip()
            risk = "LOW"
            lower = (cmd or "").lower()
            if ("appdata" in lower) or ("temp" in lower) or ("\\users\\" in lower and "roaming" in lower):
                risk = "MEDIUM"
            if ("\\temp\\" in lower) and (".exe" in lower):
                risk = "HIGH"
            entries.append({"name": name, "command": cmd, "location": loc, "risk": risk})
        return entries
    except Exception:
        return []

def disable_startup_entry(name: str) -> bool:
    # Demo-safe: no registry changes; return True as stub
    return True

def list_suspicious_processes(top_n: int = 5) -> List[Dict[str, Any]]:
    procs = []
    try:
        for p in psutil.process_iter(["pid", "name", "exe"]):
            pid = p.info.get("pid")
            name = p.info.get("name") or ""
            exe = p.info.get("exe") or ""
            score = 0
            lower = (exe or "").lower()
            if ("\\temp\\" in lower) or ("appdata\\roaming" in lower):
                score += 2
            if name.endswith(".exe") and "\\system32\\" not in lower and "\\program files" not in lower:
                score += 1
            procs.append({"pid": pid, "name": name, "exe": exe, "score": score})
        procs.sort(key=lambda x: x["score"], reverse=True)
        return [p for p in procs if p["score"] > 0][:top_n]
    except Exception:
        return []

def kill_suspicious_process(pid: int) -> bool:
    try:
        proc = psutil.Process(int(pid))
        proc.terminate()
        return True
    except Exception:
        return False

def explain_threat(name: str, path: Optional[str] = None, hash: Optional[str] = None, source: Optional[str] = None) -> Dict[str, Any]:
    n = (name or "").lower()
    p = (path or "").lower()
    risk = "Low"
    rec = "Ignore or uninstall if unnecessary"
    family = "Unknown/Benign"
    if "toolbar" in n or "optimizer" in n or "driver booster" in n:
        risk = "Medium"
        family = "Potentially Unwanted Program (PUP)"
        rec = "Uninstall; run Defender quick scan"
    if ("\\temp\\" in p) or ("appdata\\roaming" in p):
        risk = "Medium"
    if ("crypt" in n) or ("miner" in n) or ("rat" in n) or ("stealer" in n):
        risk = "High"
        family = "Malware family (heuristic)"
        rec = "Quarantine; run full scan; review startup entries"
    return {
        "name": name,
        "path": path,
        "hash": hash,
        "source": source,
        "likely_family": family,
        "risk_level": risk,
        "recommendation": rec
    }
