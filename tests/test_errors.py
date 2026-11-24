from fastapi.testclient import TestClient
from app.main import app
from app.api.routes import customers as customers_module

client = TestClient(app)


def assert_error_shell(response, status_code: int, code: str):
    assert response.status_code == status_code
    body = response.json()
    assert set(body.keys()) == {"error"}
    err = body["error"]
    assert set(err.keys()) == {"code", "message", "request_id"}
    assert err["code"] == code
    assert err["message"]
    assert err["request_id"]
    # 错误响应也要带上 request_id，方便排障
    assert response.headers.get("X-Request-ID") == err["request_id"]


# 404 路由：走的 StarletteHTTPException → http_error_handler
def test_route_not_found():
    response = client.get("/no-such-path")
    assert_error_shell(response, 404, "NOT_FOUND")


# 404 业务：delete 一个不存在的 id，service 抛 AppError → app_error_handler
def test_business_not_found():
    response = client.delete("/customers/999999")
    assert_error_shell(response, 404, "CUSTOMER_NOT_FOUND")


# 422 校验：limit 传非数字，参数校验失败 → validation_error_handler
def test_validation_error():
    response = client.get("/customers", params={"limit": "abc"})
    assert_error_shell(response, 422, "VALIDATION_ERROR")


# 500 兜底：未捕获异常 → unhandled_error_handler
def test_internal_error(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("something exploded")

    # 让 delete customer 的 service 抛未捕获异常
    monkeypatch.setattr(customers_module, "delete_customer_service", boom)

    client_no_raise = TestClient(app, raise_server_exceptions=False)
    response = client_no_raise.delete("/customers/1")
    assert_error_shell(response, 500, "INTERNAL_ERROR")
