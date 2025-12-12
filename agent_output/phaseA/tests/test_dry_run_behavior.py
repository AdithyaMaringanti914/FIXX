from agent_output.phaseA.files.runner import run_action

def test_dry_run_never_executes():
    res = run_action('shell', allow_execute=False, dry_run=True, command='echo hi')
    assert res.get('simulated') is True
    assert res.get('success') is True
