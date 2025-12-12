Rollback Plan:
- Toggle flags off: set ENABLE_REASONING=false and ENABLE_PLAN_REWRITER=false to fully revert to legacy flows without changing code.
- Remove endpoints/UI: skip applying the Flask/UI patches to eliminate Phase B routes and the Reasoning panel.
- Tests: exclude agent_output/phaseB/tests from CI to restore Phase A-only verification.

Migration Notes:
- If Phase A’s config.py and runner.py have been merged to project root, replace artifact fallback imports with direct imports:
  - from config import ENABLE_REASONING, ENABLE_PLAN_REWRITER
  - from runner import run_action
- After merging patches, ensure flask_interface.py imports resolve:
  - from reasoning import infer_root_cause
  - from plan_rewriter import rewrite_plan
- Verify safety_validator.validate_command is accessible; if moved, update import path.
- UI: The Reasoning panel and rewrite button are hidden by default; they should be shown only when flags are enabled server-side.
