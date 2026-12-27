from fastapi.testclient import TestClient

from accounting.database import connect
from api.app import app
from api.deps import get_conn


def test_login_and_permission_gate(tmp_path, monkeypatch):
    db = tmp_path / "api.db"
    monkeypatch.setenv("ANAS_DB", str(db))
    monkeypatch.setenv("ANAS_ADMIN_PASSWORD", "admin123")

    def override():
        conn = connect(db, seed=True)
        try:
            yield conn
        finally:
            conn.close()

    app.dependency_overrides[get_conn] = override
    client = TestClient(app)
    denied = client.get("/api/products")
    assert denied.status_code == 401
    bad = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert bad.status_code == 400
    login = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert login.status_code == 200
    token = login.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert "products.read" in me.json()["permissions"]
    products = client.get("/api/products", headers=headers)
    assert products.status_code == 200
    assert any(item["sku"] == "RUN-40" for item in products.json())
    roles = client.get("/api/roles", headers=headers)
    cashier = next(role for role in roles.json() if role["name"] == "كاشير")
    stores = client.get("/api/stores", headers=headers)
    mazeh = next(store for store in stores.json() if store["code"] == "MZ")
    hamra = next(store for store in stores.json() if store["code"] == "HM")
    missing_store = client.post(
        "/api/users",
        headers=headers,
        json={
            "username": "sale",
            "display_name": "بائع",
            "password": "sale123",
            "role_ids": [cashier["id"]],
            "store_ids": [],
            "active": True,
        },
    )
    assert missing_store.status_code == 400
    created = client.post(
        "/api/users",
        headers=headers,
        json={
            "username": "sale",
            "display_name": "بائع",
            "password": "sale123",
            "role_ids": [cashier["id"]],
            "store_ids": [mazeh["id"]],
            "active": True,
        },
    )
    assert created.status_code == 200
    sale_login = client.post("/api/auth/login", json={"username": "sale", "password": "sale123"})
    sale_headers = {"Authorization": f"Bearer {sale_login.json()['token']}"}
    blocked = client.get("/api/reports", headers=sale_headers)
    assert blocked.status_code == 403
    allowed = client.get("/api/sales", headers=sale_headers)
    assert allowed.status_code == 200
    mine = client.get("/api/stores", headers=sale_headers)
    assert [store["code"] for store in mine.json()] == ["MZ"]
    other = client.post(
        "/api/sales",
        headers=sale_headers,
        json={
            "store_id": hamra["id"],
            "sold_at": "2026-12-20",
            "customer_name": "زبون",
            "lines": [{"product_id": 1, "quantity": "1", "unit_price": "45"}],
        },
    )
    assert other.status_code == 400
    spaced = client.post(
        "/api/users",
        headers=headers,
        json={
            "username": "door",
            "display_name": "بائع الباب",
            "password": "  door12  ",
            "role_ids": [cashier["id"]],
            "store_ids": [mazeh["id"]],
            "active": True,
        },
    )
    assert spaced.status_code == 200
    door = client.post("/api/auth/login", json={"username": "door", "password": "door12"})
    assert door.status_code == 200
    by_name = client.post("/api/auth/login", json={"username": "بائع الباب", "password": "door12"})
    assert by_name.status_code == 200
    scanned = client.get("/api/scan", headers=headers, params={"code": "RUN-40"})
    assert scanned.status_code == 200
    assert scanned.json()["sku"] == "RUN-40"
    missing = client.get("/api/scan", headers=headers, params={"code": "NO-SUCH"})
    assert missing.status_code == 400
    app.dependency_overrides.clear()
