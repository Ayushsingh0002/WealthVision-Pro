from server import app
import database
import pytest

@pytest.fixture
def clients(monkeypatch, tmp_path):
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    monkeypatch.setenv("SESSION_DB_DIR", str(tmp_path))
    return app.test_client(), app.test_client()

def test_isolated_sessions(clients):
    a, b = clients
    assert a.post('/api/portfolios', json={'name':'Private'}).status_code == 201
    assert len(a.get('/api/portfolios').json) == 1
    assert b.get('/api/portfolios').json == []

def test_bad_json_and_csrf(clients):
    a, _ = clients
    assert a.post('/api/portfolios', json=['bad']).status_code == 400
    assert a.post('/api/portfolios', json={'name':'x'}, headers={'Sec-Fetch-Site':'cross-site'}).status_code == 403

def test_nonfinite_csv(tmp_path):
    conn = database.open_db(str(tmp_path / 'test.db'))
    pid = database.create_portfolio(conn, 'test')
    assert database.import_csv(conn,pid,'symbol,shares,cost_basis\nAAPL,inf,10\n') == 0
    assert database.get_holdings(conn,pid) == []
    conn.close()

def test_cookie_demo_persistence_and_limit(clients, monkeypatch):
    monkeypatch.setenv("DEMO_ENCRYPTED_STORE", "1")
    a, b = clients
    for i in range(5):
        assert a.post('/api/portfolios', json={'name':f'Demo {i}'}).status_code == 201
    assert a.post('/api/portfolios', json={'name':'Too many'}).status_code == 413
    assert len(a.get('/api/portfolios').json) == 5
    assert b.get('/api/portfolios').json == []

    with a.session_transaction() as sess:
        assert isinstance(sess["demo_data"], str)
        assert "Demo 0" not in sess["demo_data"]

def test_bodyless_demo_and_delete_json_header(clients, monkeypatch):
    monkeypatch.setenv("DEMO_ENCRYPTED_STORE", "1")
    a, _ = clients
    result = a.post('/api/portfolios', json={'name':'Demo'})
    pid = result.json['id']
    assert a.post(f'/api/portfolios/{pid}/demo', headers={'Content-Type':'application/json'}).status_code == 200
    assert len(a.get(f'/api/portfolios/{pid}/holdings').json) == 5
    assert a.delete(f'/api/portfolios/{pid}', headers={'Content-Type':'application/json'}).status_code == 200
