Original:
subprocess.run(command, shell=True, capture_output=True, text=True, timeout=timeout)

Modified:
run_action("shell", allow_execute=True, command=command, timeout=timeout, shell=True)
