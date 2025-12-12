Commit 1: Add Reasoning Engine
- Add agent_output/phaseB/files/reasoning.py implementing infer_root_cause with prompt template and rule-based fallback.
- Include environment gating via ENABLE_REASONING.
- Add unit tests for reasoning behavior and prompt coverage.

Commit 2: Add Plan Rewriter
- Add agent_output/phaseB/files/plan_rewriter.py implementing rewrite_plan with safety_validator integration.
- Gate via ENABLE_PLAN_REWRITER.
- Add unit tests ensuring alternatives are produced for network/performance/general intents.

Commit 3: Server & UI Additions (Feature-flagged)
- Add patch for flask_interface.py: reasoning capture before planning, plan rewrite on failure, and new endpoints:
  - GET /reasoning/run/<run_id>
  - POST /plan-rewrite/<run_id>/step/<step_id>
- Add patch for templates/enhanced_index.html: hidden Reasoning panel and Plan Rewrite button; JS to fetch/render reasoning and trigger rewrite.
- Add excerpts documenting original vs modified regions.

Commit 4: Integration Tests & Manifest
- Add integration test simulating failed step rewrite path.
- Add implementation_trace.md and manifest.json.
- Ensure all Phase B outputs are under agent_output/phaseB/.
