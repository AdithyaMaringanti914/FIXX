import argparse
import base64
import json
import os
import sys
import time
import subprocess


def decode_cmd(cmd64: str) -> str:
    try:
        return base64.b64decode(cmd64.encode("ascii")).decode("utf-8")
    except Exception:
        return ""


def write_json(path: str, payload: dict) -> None:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
    except Exception:
        pass
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def run_command(command: str, timeout: int) -> dict:
    start = time.time()
    try:
        completed = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return {
            "success": completed.returncode == 0,
            "output": completed.stdout or "",
            "error": completed.stderr or "",
            "return_code": completed.returncode,
            "command": command,
            "started_at": start,
            "ended_at": time.time(),
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "output": "",
            "error": f"Command timed out after {timeout} seconds",
            "return_code": 124,
            "command": command,
            "started_at": start,
            "ended_at": time.time(),
        }
    except Exception as e:
        return {
            "success": False,
            "output": "",
            "error": f"Execution error: {e}",
            "return_code": 1,
            "command": command,
            "started_at": start,
            "ended_at": time.time(),
        }


def main():
    parser = argparse.ArgumentParser(description="Run a command with admin rights and emit JSON output.")
    parser.add_argument("--command", dest="command", help="Command to execute")
    parser.add_argument("--cmd64", dest="cmd64", help="Base64-encoded command to execute")
    parser.add_argument("--out", dest="out", required=True, help="Path to JSON output file")
    parser.add_argument("--timeout", dest="timeout", type=int, default=60, help="Timeout in seconds")
    args = parser.parse_args()

    command = args.command or decode_cmd(args.cmd64 or "")
    if not command:
        write_json(
            args.out,
            {
                "success": False,
                "output": "",
                "error": "No command provided to elevated runner",
                "return_code": 2,
                "command": "",
                "started_at": time.time(),
                "ended_at": time.time(),
            },
        )
        sys.exit(2)

    result = run_command(command, args.timeout)
    write_json(args.out, result)
    # Mirror exit code to help debugging
    sys.exit(result.get("return_code", 1))


if __name__ == "__main__":
    main()

