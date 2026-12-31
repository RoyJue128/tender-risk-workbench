from fastapi.testclient import TestClient

from app.main import app


def test_health(monkeypatch, tmp_path):
    data_dir = tmp_path / "isolated"
    monkeypatch.setenv("DATA_DIR", str(data_dir))

    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
        assert app.state.data_dir == data_dir.resolve()
        assert data_dir.is_dir()
