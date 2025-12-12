#!/usr/bin/env python3
import time
import logging
import threading
import os
import subprocess

try:
    import psutil
except Exception:
    psutil = None

try:
    from win32evtlog import OpenEventLog, ReadEventLog, EVENTLOG_SEQUENTIAL_READ, EVENTLOG_FORWARDS_READ
    from win32evtlogutil import SafeFormatMessage
    has_win_events = True
except Exception:
    has_win_events = False

try:
    from win10toast import ToastNotifier
    toaster = ToastNotifier()
except Exception:
    toaster = None

from core_engine import TaskLogger


class OSMonitor:
    """Lightweight OS monitoring agent for Windows.

    - Collects CPU, memory, disk usage and optional ping latency
    - Reads recent Windows Event Log errors/warnings (if available)
    - Computes simple risk signals and logs warnings
    - Optional toast notifications to warn users
    """

    def __init__(self, interval_seconds=60, notify=True):
        self.logger = logging.getLogger(__name__)
        self.task_logger = TaskLogger()
        self.interval = max(int(interval_seconds), 15)
        self.notify = bool(notify)
        self._stop = threading.Event()
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.last_event_record_number = None

        # Thresholds (can be tuned via env)
        try:
            self.cpu_threshold = float(os.environ.get('FIXMATE_CPU_THRESHOLD', '90'))
            self.mem_threshold = float(os.environ.get('FIXMATE_MEM_THRESHOLD', '85'))
            self.disk_threshold = float(os.environ.get('FIXMATE_DISK_THRESHOLD', '90'))
            self.ping_threshold_ms = float(os.environ.get('FIXMATE_PING_THRESHOLD_MS', '200'))
        except Exception:
            self.cpu_threshold, self.mem_threshold, self.disk_threshold, self.ping_threshold_ms = 90, 85, 90, 200

    def start(self):
        self.logger.info("OSMonitor starting")
        self.thread.start()

    def stop(self):
        self._stop.set()
        self.logger.info("OSMonitor stopping")

    def _notify(self, title, msg):
        self.task_logger.log(f"{title}: {msg}", category="MONITOR")
        self.logger.warning(f"{title}: {msg}")
        if self.notify and toaster:
            try:
                toaster.show_toast(title, msg, duration=5, threaded=True)
            except Exception:
                pass

    def _ping_latency_ms(self, host="8.8.8.8"):
        try:
            # Windows ping: -n 2
            proc = subprocess.run(
                f"ping -n 2 {host}", shell=True, capture_output=True, text=True, timeout=10
            )
            out = proc.stdout.lower()
            for line in out.splitlines():
                if "average" in line:
                    # e.g., Average = 23ms
                    parts = line.replace(" ", "").split("=")
                    ms = parts[-1].replace("ms", "")
                    return float(ms)
        except Exception:
            return None
        return None

    def _read_recent_events(self):
        if not has_win_events:
            return []
        events = []
        try:
            hlog = OpenEventLog(None, "System")
            flags = EVENTLOG_SEQUENTIAL_READ | EVENTLOG_FORWARDS_READ
            while True:
                records = ReadEventLog(hlog, flags, 0)
                if not records:
                    break
                for rec in records:
                    rec_num = getattr(rec, 'RecordNumber', None)
                    # Read only new records after last checkpoint
                    if self.last_event_record_number and rec_num and rec_num <= self.last_event_record_number:
                        continue
                    try:
                        msg = SafeFormatMessage(rec, "System")
                    except Exception:
                        msg = str(rec)
                    # Filter only Error/Warning types (1=Error, 2=Warning)
                    evt_type = getattr(rec, 'EventType', 0)
                    if evt_type in (1, 2):
                        events.append((evt_type, msg[:500]))
                if records:
                    self.last_event_record_number = getattr(records[-1], 'RecordNumber', self.last_event_record_number)
        except Exception:
            pass
        return events[-10:]  # latest 10

    def _run_loop(self):
        while not self._stop.is_set():
            try:
                # Metrics
                cpu = psutil.cpu_percent(interval=1) if psutil else None
                mem = psutil.virtual_memory().percent if psutil else None
                disk = None
                try:
                    if psutil:
                        # System drive (best-effort)
                        sys_drive = os.environ.get('SystemDrive', 'C:')
                        disk = psutil.disk_usage(f"{sys_drive}\\").percent
                except Exception:
                    disk = None

                ping_ms = self._ping_latency_ms()

                # Log heartbeat
                hb = f"cpu={cpu} mem={mem} disk={disk} ping={ping_ms}ms"
                self.task_logger.log(f"OSMonitor heartbeat: {hb}", category="MONITOR")

                # Risk checks
                if cpu is not None and cpu >= self.cpu_threshold:
                    self._notify("High CPU usage", f"CPU at {cpu}% (≥ {self.cpu_threshold}%)")
                if mem is not None and mem >= self.mem_threshold:
                    self._notify("High memory usage", f"Memory at {mem}% (≥ {self.mem_threshold}%)")
                if disk is not None and disk >= self.disk_threshold:
                    self._notify("Low disk space", f"System drive at {disk}% used (≥ {self.disk_threshold}%)")
                if ping_ms is not None and ping_ms >= self.ping_threshold_ms:
                    self._notify("Network latency", f"Average ping {int(ping_ms)}ms (≥ {int(self.ping_threshold_ms)}ms)")

                # Recent Windows events (errors/warnings)
                for evt_type, msg in self._read_recent_events():
                    label = "System Warning" if evt_type == 2 else "System Error"
                    self._notify(label, msg)

            except Exception as e:
                self.task_logger.log(f"OSMonitor error: {e}", level="ERROR", category="MONITOR")

            # Sleep until next cycle
            time.sleep(self.interval)

