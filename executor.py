import platform
import subprocess
import webbrowser
from typing import Dict, Any
from security_tools import (
    get_defender_status,
    get_firewall_status,
    run_defender_quick_scan,
    list_startup_entries,
    disable_startup_entry,
    list_suspicious_processes,
    kill_suspicious_process,
)

IS_WINDOWS = platform.system() == "Windows"


def open_task_manager() -> bool:
    if not IS_WINDOWS:
        return False
    subprocess.Popen(["taskmgr"])  # Opens Task Manager
    return True


def open_network_settings() -> bool:
    if not IS_WINDOWS:
        return False
    # Windows 10/11 Settings URI
    subprocess.Popen(["start", "ms-settings:network-status"], shell=True)
    return True

def open_wifi_settings() -> bool:
    if not IS_WINDOWS:
        return False
    subprocess.Popen(["start", "ms-settings:network-wifi"], shell=True)
    return True

def open_proxy_settings() -> bool:
    if not IS_WINDOWS:
        return False
    subprocess.Popen(["start", "ms-settings:network-proxy"], shell=True)
    return True


def run_network_troubleshooter() -> bool:
    if not IS_WINDOWS:
        return False
    # Classic troubleshooter (may vary by version)
    subprocess.Popen(["msdt.exe", "/id", "NetworkDiagnosticsNetworkAdapter"])
    return True


def run_windows_update_troubleshooter() -> bool:
    if not IS_WINDOWS:
        return False
    # Classic Windows Update troubleshooter
    subprocess.Popen(["msdt.exe", "/id", "WindowsUpdateDiagnostic"])
    return True

def open_services_manager() -> bool:
    if not IS_WINDOWS:
        return False
    subprocess.Popen(["services.msc"])  # Services MMC
    return True


def restart_network_adapter() -> bool:
    if not IS_WINDOWS:
        return False
    # TODO: replace with actual adapter reset logic (netsh / PowerShell).
    # For now, open the adapters page:
    subprocess.Popen(["ncpa.cpl"])  # Opens Network Connections
    return True


def clear_temp_files() -> bool:
    if not IS_WINDOWS:
        return False
    # Simple & safe: launch Disk Cleanup for system drive
    subprocess.Popen(["cleanmgr.exe"])  # Disk Cleanup
    return True


def optimize_high_cpu() -> bool:
    if not IS_WINDOWS:
        return False
    # Placeholder: open Task Manager for now
    subprocess.Popen(["taskmgr"])  # Open Task Manager for inspection
    return True


def fix_slow_performance() -> bool:
    if not IS_WINDOWS:
        return False
    # Example: open Performance Options / power plan
    subprocess.Popen(["control.exe", "powercfg.cpl"])  # Power Options
    return True


def update_drivers() -> bool:
    if not IS_WINDOWS:
        return False
    # Open Device Manager
    subprocess.Popen(["devmgmt.msc"])  # Device Manager
    return True


def open_advanced_settings(section: str = "") -> bool:
    if not IS_WINDOWS:
        return False

    section = (section or "").lower()

    if "device manager" in section:
        subprocess.Popen(["devmgmt.msc"])  # Device Manager
    elif "update history" in section:
        subprocess.Popen(["start", "ms-settings:windowsupdate-history"], shell=True)
    elif "reliability monitor" in section:
        subprocess.Popen(["perfmon.exe", "/rel"])  # Reliability Monitor
    elif "event viewer" in section:
        subprocess.Popen(["eventvwr.msc"])  # Event Viewer
    else:
        # Fallback: open main Settings
        subprocess.Popen(["start", "ms-settings:"], shell=True)

    return True


def open_windows_update() -> bool:
    if not IS_WINDOWS:
        return False
    subprocess.Popen(["start", "ms-settings:windowsupdate"], shell=True)
    return True

def open_update_history() -> bool:
    if not IS_WINDOWS:
        return False
    subprocess.Popen(["start", "ms-settings:windowsupdate-history"], shell=True)
    return True


def scan_for_malware() -> bool:
    if not IS_WINDOWS:
        return False
    # Example: trigger Microsoft Defender quick scan
    # May need admin; wrap in your real app accordingly.
    subprocess.Popen([
        "powershell",
        "-Command",
        "Start-MpScan -ScanType QuickScan"
    ])
    return True

def open_sound_settings() -> bool:
    if not IS_WINDOWS:
        return False
    subprocess.Popen(["start", "ms-settings:sound"], shell=True)
    return True

def open_bluetooth_settings() -> bool:
    if not IS_WINDOWS:
        return False
    subprocess.Popen(["start", "ms-settings:bluetooth"], shell=True)
    return True

def open_search_settings() -> bool:
    if not IS_WINDOWS:
        return False
    subprocess.Popen(["start", "ms-settings:search"], shell=True)
    return True


def show_notification(message: str) -> bool:
    # Implement with your existing notification system or a placeholder print.
    print(f"[FixMate Notification] {message}")
    return True


def sfc_scan() -> bool:
    if not IS_WINDOWS: return False
    try:
        r = subprocess.run(["sfc", "/scannow"], capture_output=True, text=True, timeout=1200)
        return r.returncode == 0
    except Exception:
        return False


def create_restore_point(description: str = "FixMate Auto Restore Point") -> bool:
    if not IS_WINDOWS: return False
    try:
        cmd = [
            "powershell", "-Command",
            f"Checkpoint-Computer -Description '{description}' -RestorePointType 'MODIFY_SETTINGS'"
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        return r.returncode == 0
    except Exception:
        return False



# --- Diagnostics / Verification helpers ---

def check_network_status() -> str | bool:
    if not IS_WINDOWS:
        return False
    try:
        ps_cmd = [
            "powershell",
            "-NoProfile",
            "-Command",
            "(Get-NetAdapter | Select-Object Name,Status,LinkSpeed | ConvertTo-Json -Compress)"
        ]
        net_json = subprocess.run(ps_cmd, capture_output=True, text=True, timeout=10)
        wlan_cmd = ["netsh", "wlan", "show", "interfaces"]
        wlan = subprocess.run(wlan_cmd, capture_output=True, text=True, timeout=10)
        ping_cmd = ["ping", "-n", "3", "1.1.1.1"]
        ping = subprocess.run(ping_cmd, capture_output=True, text=True, timeout=10)
        out = []
        if net_json.stdout:
            out.append("Adapters: " + net_json.stdout.strip())
        if wlan.stdout:
            out.append("WLAN: " + wlan.stdout.strip().splitlines()[0][:200])
        if ping.stdout:
            out.append("Ping: " + ping.stdout.strip().splitlines()[-1][:200])
        return "\n".join(out) or True
    except Exception as e:
        return f"Network check error: {e}"

def check_windows_update_health() -> str | bool:
    if not IS_WINDOWS:
        return False
    try:
        ps = (
            "$f=@{LogName='System'; ProviderName='Microsoft-Windows-WindowsUpdateClient'; StartTime=(Get-Date).AddDays(-7)};"
            "Get-WinEvent -FilterHashtable $f | Select-Object TimeCreated,Id,LevelDisplayName,Message | ConvertTo-Json -Compress"
        )
        cmd = ["powershell", "-NoProfile", "-Command", ps]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=12)
        if r.returncode == 0 and r.stdout:
            return r.stdout.strip()[:2000]
        return r.stderr.strip() or True
    except Exception as e:
        return f"Windows Update check error: {e}"

def check_bsod_recent() -> str | bool:
    if not IS_WINDOWS:
        return False
    try:
        ps = (
            "$f=@{LogName='System'; Id=1001; StartTime=(Get-Date).AddDays(-14)};"
            "Get-WinEvent -FilterHashtable $f | Select-Object -First 3 TimeCreated,Id,Message | ConvertTo-Json -Compress"
        )
        cmd = ["powershell", "-NoProfile", "-Command", ps]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        if r.returncode == 0 and r.stdout:
            return r.stdout.strip()[:2000]
        return r.stderr.strip() or True
    except Exception as e:
        return f"BSOD check error: {e}"

def check_disk_health_quick() -> str | bool:
    if not IS_WINDOWS:
        return False
    try:
        # Non-admin: Get-PhysicalDisk health status
        ps = "Get-PhysicalDisk | Select-Object DeviceId, FriendlyName, HealthStatus | ConvertTo-Json -Compress"
        cmd = ["powershell", "-NoProfile", "-Command", ps]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        if r.returncode == 0 and r.stdout:
            return r.stdout.strip()[:2000]
        return r.stderr.strip() or True
    except Exception as e:
        return f"Disk health check error: {e}"

def check_performance_snapshot() -> str | bool:
    if not IS_WINDOWS:
        return False
    try:
        ps_cpu = [
            "powershell","-NoProfile","-Command",
            "(Get-Counter '\\Processor(_Total)\\% Processor Time').CounterSamples.CookedValue"
        ]
        cpu = subprocess.run(ps_cpu, capture_output=True, text=True, timeout=8)
        ps_mem = [
            "powershell","-NoProfile","-Command",
            "[math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024,2)"
        ]
        mem = subprocess.run(ps_mem, capture_output=True, text=True, timeout=8)
        out = [f"CPU %: {cpu.stdout.strip()}", f"Free RAM MB: {mem.stdout.strip()}"]
        return " | ".join(out)
    except Exception as e:
        return f"Performance check error: {e}"



def sfc_scan() -> bool:
    if not IS_WINDOWS: return False
    try:
        r = subprocess.run(["sfc", "/scannow"], capture_output=True, text=True, timeout=1200)
        return r.returncode == 0
    except Exception:
        return False


def create_restore_point(description: str = "FixMate Auto Restore Point") -> bool:
    if not IS_WINDOWS: return False
    try:
        cmd = [
            "powershell", "-Command",
            f"Checkpoint-Computer -Description '{description}' -RestorePointType 'MODIFY_SETTINGS'"
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        return r.returncode == 0
    except Exception:
        return False

TOOL_REGISTRY = {
    "open_task_manager": open_task_manager,
    "open_network_settings": open_network_settings,
    "open_wifi_settings": open_wifi_settings,
    "open_proxy_settings": open_proxy_settings,
    "run_network_troubleshooter": run_network_troubleshooter,
    "run_windows_update_troubleshooter": run_windows_update_troubleshooter,
    "open_services_manager": open_services_manager,
    "restart_network_adapter": restart_network_adapter,
    "clear_temp_files": clear_temp_files,
    "optimize_high_cpu": optimize_high_cpu,
    "fix_slow_performance": fix_slow_performance,
    "update_drivers": update_drivers,
    "open_advanced_settings": open_advanced_settings,
    "open_windows_update": open_windows_update,
    "open_update_history": open_update_history,
    "scan_for_malware": scan_for_malware,
    "open_sound_settings": open_sound_settings,
    "open_bluetooth_settings": open_bluetooth_settings,
    "open_search_settings": open_search_settings,
    "show_notification": show_notification,
    # Diagnostics
    "check_network_status": check_network_status,
    "check_windows_update_health": check_windows_update_health,
    "check_bsod_recent": check_bsod_recent,
    "check_disk_health_quick": check_disk_health_quick,
    "check_performance_snapshot": check_performance_snapshot,
    # Security tools
    "get_defender_status": get_defender_status,
    "get_firewall_status": get_firewall_status,
    "run_defender_quick_scan": run_defender_quick_scan,
    "list_startup_entries": list_startup_entries,
    "disable_startup_entry": disable_startup_entry,
    "list_suspicious_processes": list_suspicious_processes,
    "kill_suspicious_process": kill_suspicious_process,
    "sfc_scan": sfc_scan,
    "create_restore_point": create_restore_point,
}



def execute_step(step: Dict[str, Any]) -> bool:
    """
    Execute a tool step produced by FixMate planner.

    Example step:
    {
      "tool": "open_network_settings",
      "args": {"section": ""},
      "reason": "Opening Network Settings..."
    }
    """
    tool_name = step.get("tool")
    args = step.get("args") or {}

    fn = TOOL_REGISTRY.get(tool_name)
    if fn is None:
        print(f"[FixMate] Unknown tool: {tool_name}")
        return False

    try:
        print(f"[FixMate] Executing: {tool_name} | reason={step.get('reason')}")
        result = fn(**args)
        return bool(result)
    except Exception as e:
        print(f"[FixMate] Error while executing {tool_name}: {e}")
        return False
