import main

def test_monitor_default_enabled():
    assert main._monitor_enabled_from_args_env([]) is True

def test_no_monitor_flag():
    assert main._monitor_enabled_from_args_env(['--no-monitor']) is False
