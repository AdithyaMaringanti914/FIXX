FixMate AI

Overview
- Native UI (CustomTkinter) and fallback Flask web interface.
- Task logs are persisted to `logs/task_manager.log`.

Global Hotkey (Auto Heal)
- Hotkey: `Ctrl+Alt+H` triggers Auto Heal in the native UI.
- Dependency: the `keyboard` package is now included in `requirements.txt`.
- Windows requirements: global keyboard hooks typically require Administrator rights. If the hotkey does not trigger, run the app as Administrator.
- Antivirus/endpoint protection may block low-level hooks; allow the app or run with elevated privileges.

Troubleshooting Solution Application
- Some solutions execute system commands like `devmgmt.msc`, `sfc /scannow`, and `dism /online /cleanup-image /restorehealth`.
- These commands may require Administrator rights and can time out or return non‑zero codes if permissions are insufficient.
- Check `logs/task_manager.log` for execution output, error messages, and return codes.
- If a command times out, re‑run with admin rights or execute the command manually in an elevated terminal.

Development Notes
- Start native UI: `python main.py --ui`
- Start web interface: `python main.py --web`
- Recent logs: `logs/task_manager.log`

OS Autopilot: Live Troubleshooting (Web)
- Open the web UI: `python main.py --web` and browse `http://localhost:5000/`.
- Enter your issue (e.g., `wifi disconnects`) and click `Fix Automatically (OS Autopilot)`.
- The app reads OS state, builds a plan, and executes steps automatically.
- A live timeline shows step status (`pending`, `running`, `success`, `failed`, `waiting_for_admin`) and logs.
- If a step needs elevation, you will see: `Waiting for admin approval (UAC prompt).` Confirm the UAC prompt to continue.

API Endpoints
- `POST /os-comet/run` body: `{ "issue": "wifi disconnects", "allow_execute": true }` → returns `{ run_id }`.
- `GET /os-comet/run/<run_id>/status` → returns current timeline, snapshot, statuses, and logs.

Notes
- OS Autopilot integrates existing intent classification, plan building, and the FixMate tool-execution engine.
- Existing modes (`--autonomous`, `--ui`, `--web`) remain; runs execute in background threads per session.

Security & Protection (AI-Assisted Antivirus)
- Open the web UI and select the `Security & Protection` tab (shield icon).
- Security Summary shows verdict (`Protected` / `At Risk` / `Unknown`), Defender and firewall status, and last scan time.
- Click `Refresh` to update the summary using `/security/status`.
- Click `Run Smart Security Scan` to build and execute a security plan with a live timeline.
- Use `Explain This Threat` to get risk and recommended action for a process/file.
- Security recipes (e.g., `Windows Defender not turning on`, `Frequent malware pop-ups`, `Too many unknown startup programs`) pre-fill issue analysis and start the fix flow.

Security API
- `GET /security/status` → summary with `verdict`, `defender`, `firewall`, `last_scan_time`, `success`, `summary`.
- `POST /security/smart-scan` → starts a security run; returns `{ run_id }`. Poll `/os-comet/run/<run_id>/status` for timeline.
- `POST /security/explain` body: `{ "name": "process.exe", "path": "C:\\Path\\to\\process.exe", "hash": "..." }` → returns heuristic insights and recommendation bullets.

How It Executes
- Plans use FixMate `ActionStep` entries (`shell` and `python_tool`) and execute through the existing OS Comet worker.
- Admin-gated actions display `waiting_for_admin` and require UAC elevation where appropriate.
- Timeline status and logs mirror Autopilot semantics for consistent UI/UX.

Dashboard Enhancements
- Alerts: configurable thresholds for CPU/RAM/network to highlight risks without backend changes.
- Snapshots/Export: capture dashboard health state and export JSON/CSV from the UI.
- Guided Templates: quick issue presets for common user problems; loads into analysis input.

Start Commands
- Web interface: `python main.py --web` → open `http://localhost:5000/`.
- Native UI: `python main.py --ui`.
- Autonomous monitor mode: `python main.py --autonomous` (optional OS monitor and notifications).
