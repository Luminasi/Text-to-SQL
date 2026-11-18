from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_get_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers.get("X-Request-ID") is not None

def test_get_customer():
    response = client.get("/customers", params={"limit": "abc"})
    assert response.status_code == 422
    assert response.headers.get("X-Request-ID") is not None

# def test_post_memory():
#     response = client.post("/memory/add")
#     assert response.status_code == 500
#     assert response.headers.get("X-Request-ID") is not None