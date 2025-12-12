Title: Phase B — Reasoning Engine & Plan Rewriter

Ordered Tasks:
1. Scanned repository and Phase A artifacts; identified runner boundary, API server, UI templates, and flags.
2. Implemented reasoning module (reasoning.py) with infer_root_cause, transformer prompt template, and rule-based fallback; gated by ENABLE_REASONING.
3. Implemented plan rewriter (plan_rewriter.py) with rewrite_plan, retry policy, and safety_validator integration; gated by ENABLE_PLAN_REWRITER.
4. Prepared Flask integration patch: added env flag helpers; wired reasoning capture before plan build; appended plan rewrite alternatives on shell-step failure; added GET /reasoning/run/<run_id> and POST /plan-rewrite/<run_id>/step/<step_id>.
5. Prepared UI patch: added collapsible Reasoning panel and Plan Rewrite button; implemented polling/rendering for reasoning and rewrite trigger.
6. Wrote unit tests for reasoning fallback and flag behavior; wrote unit tests for rewrite_plan alternatives; created integration test simulating failing step and plan rewrite append.
7. Generated excerpts documenting original vs modified code regions for flask_interface.py and enhanced_index.html.
8. Compiled manifest and commit plan; ensured all new logic is feature-flag gated and additive-only.
