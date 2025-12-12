#!/usr/bin/env bash
set -euo pipefail
python -m pytest -q
if git rev-parse --git-dir >/dev/null 2>&1; then
  git fetch origin main || true
  dels=$(git diff --name-status origin/main... | awk '$1=="D"{print $2}')
  if [ -n "$dels" ]; then
    echo "$dels"; exit 1
  fi
fi
violations=$(grep -R --line-number -E "subprocess\.run|subprocess\.Popen" . --exclude-dir=agent_output --exclude=runner.py --exclude=elevated_runner.py || true)
if [ -n "$violations" ]; then
  echo "$violations"; exit 1
fi
