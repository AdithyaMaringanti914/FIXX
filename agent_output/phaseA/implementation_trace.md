1. Create config.py with feature flags (env-driven, default false)
2. Add safety_validator.py with simple rule-based validate_command
3. Implement runner.py with run_action, safety gate, dry-run simulation
4. Refactor executor.py to delegate to runner.run_action
5. Refactor main.py run_cmd and maintenance steps via runner
6. Refactor security_tools.py _run_ps and helpers via runner
7. Adjust flask_interface.py security plan to prefer python_tool over shell
8. Generate unified diffs under patches/ for modified files
9. Add new files and modified-file excerpts under files/
10. Write tests for flags, API endpoints, dry run, timeline integrity
11. Create CI YAML to run smoke_verify.sh and pytest
12. Add smoke_verify.sh enforcing subprocess boundary and no deletions
13. Write manifest.json listing created and modified files
14. Provide commit_plan.md with three small commits
