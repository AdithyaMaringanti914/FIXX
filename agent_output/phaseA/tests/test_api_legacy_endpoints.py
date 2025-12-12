from flask_interface import create_app

def test_os_comet_run_returns_id():
    app = create_app()
    client = app.test_client()
    rv = client.post('/os-comet/run', json={'issue':'wifi disconnects','allow_execute':False})
    assert rv.status_code == 200
    assert 'run_id' in rv.get_json()
