Original excerpt (flask_interface.py:1715-1732)
```
def _os_comet_worker(run_id: str, issue: str, allow_execute: bool):
    # Always prefer the run-scoped flag to honor dry-run and UI gating
    run = OS_COMET_RUNS.get(run_id)
    if not run:
        return
    # Normalize allow_execute from run dict (fix: honor dry_run and UI toggle)
    try:
        allow_execute = bool(run.get('allow_execute'))
    except Exception:
        allow_execute = bool(allow_execute)
    # Initialize control/state fields
    run['control'] = run.get('control') or 'RUNNING'
    run['status'] = 'DIAGNOSTIC'
    run['attempts'] = 0
    run['max_attempts'] = run.get('max_attempts', 2)
    snapshot = _capture_os_snapshot()
    run['snapshot'] = snapshot
```

Modified excerpt (with Phase B reasoning integration)
```
def _os_comet_worker(run_id: str, issue: str, allow_execute: bool):
    run = OS_COMET_RUNS.get(run_id)
    if not run:
        return
    try:
        allow_execute = bool(run.get('allow_execute'))
    except Exception:
        allow_execute = bool(allow_execute)
    run['control'] = run.get('control') or 'RUNNING'
    run['status'] = 'DIAGNOSTIC'
    run['attempts'] = 0
    run['max_attempts'] = run.get('max_attempts', 2)
    snapshot = _capture_os_snapshot()
    run['snapshot'] = snapshot
    if ENABLE_REASONING and infer_root_cause:
        try:
            rc = infer_root_cause(issue, snapshot if isinstance(snapshot, dict) else {})
            run['reasoning'] = rc
            run.setdefault('meta_logs', []).append("Reasoning captured")
        except Exception as e:
            run.setdefault('meta_logs', []).append(f"Reasoning error: {e}")
```

Original excerpt (flask_interface.py:1926-1946)
```
elif step.kind == 'shell':
    cmd = step.payload.get('command')
    if step.needs_admin and (require_admin_consent or not _is_admin()):
        step.status = 'waiting_for_admin'
        step.logs.append('Waiting for admin approval (UAC prompt).')
        run['timeline'][i]['status'] = step.status
        run['timeline'][i]['logs'] = list(step.logs)
        continue
    engine.current_solution = {'command': cmd, 'description': step.label, 'problem': issue}
    result = engine.execute_solution()
    out = (result.get('output') or '')
    err = (result.get('error') or '')
    if out:
        step.logs.append(out[:300])
    if err:
        step.logs.append(f"Error: {err}")
    step.status = 'success' if result.get('success') else 'failed'
    run['timeline'][i]['logs'] = list(step.logs)
    run['timeline'][i]['explanation'] = step.user_explanation or run['timeline'][i].get('explanation','')
    run['timeline'][i]['status'] = step.status
    _broadcast_ui_action(run_id, step, phase=('success' if result.get('success') else 'failed'), index=i+1, total_steps=len(steps))
```

Modified excerpt (Phase B plan rewrite on failure)
```
elif step.kind == 'shell':
    cmd = step.payload.get('command')
    if step.needs_admin and (require_admin_consent or not _is_admin()):
        step.status = 'waiting_for_admin'
        step.logs.append('Waiting for admin approval (UAC prompt).')
        run['timeline'][i]['status'] = step.status
        run['timeline'][i]['logs'] = list(step.logs)
        continue
    engine.current_solution = {'command': cmd, 'description': step.label, 'problem': issue}
    result = engine.execute_solution()
    out = (result.get('output') or '')
    err = (result.get('error') or '')
    if out:
        step.logs.append(out[:300])
    if err:
        step.logs.append(f"Error: {err}")
    step.status = 'success' if result.get('success') else 'failed'
    run['timeline'][i]['logs'] = list(step.logs)
    run['timeline'][i]['explanation'] = step.user_explanation or run['timeline'][i].get('explanation','')
    run['timeline'][i]['status'] = step.status
    _broadcast_ui_action(run_id, step, phase=('success' if result.get('success') else 'failed'), index=i+1, total_steps=len(steps))
    if (not result.get('success')) and ENABLE_PLAN_REWRITER and rewrite_plan:
        try:
            ctx = {'issue': issue, 'intent': run.get('meta', {}).get('intent', 'general')}
            alts = rewrite_plan(steps, {'id': step.id, 'label': step.label, 'kind': step.kind, 'payload': step.payload}, ctx) or []
            base = len(run['timeline'])
            for j, alt in enumerate(alts):
                idx = base + j
                run['timeline'].append({'index': idx+1, 'id': alt.get('id'), 'title': alt.get('label'), 'status': 'planned', 'logs': []})
                run.setdefault('meta_logs', []).append(f"Plan rewrite appended: {alt.get('label')}")
                if allow_execute:
                    try:
                        engine.current_solution = {'command': alt['payload']['command'], 'description': alt['label'], 'problem': issue}
                        r2 = engine.execute_solution()
                        run['timeline'][idx]['status'] = 'success' if r2.get('success') else 'failed'
                    except Exception as ex:
                        run['timeline'][idx]['status'] = 'failed'
                        run['timeline'][idx]['logs'].append(f"Rewrite exec error: {ex}")
        except Exception as e:
            run.setdefault('meta_logs', []).append(f"Rewrite error: {e}")
```
