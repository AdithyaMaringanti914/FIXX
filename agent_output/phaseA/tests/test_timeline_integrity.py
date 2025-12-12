from flask_interface import create_app

def test_timeline_shape_preserved():
    app = create_app()
    client = app.test_client()
    rv = client.post('/os-comet/run', json={'issue':'disk check','allow_execute':False,'dry_run':True})
    run_id = rv.get_json()['run_id']
    st = client.get(f'/os-comet/run/{run_id}/status').get_json()
    assert isinstance(st['timeline'], list)
