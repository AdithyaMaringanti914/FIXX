Original:
subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd], capture_output=True, text=True, timeout=timeout)

Modified:
run_action("powershell", allow_execute=True, command=cmd, timeout=timeout)
