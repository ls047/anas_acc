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
    products = client.get("/api/products", headers=headers, params={"search": "RUN-40"})
    assert products.status_code == 200
    payload = products.json()
    assert payload["page"] == 1
    assert payload["page_size"] == 10
    assert payload["total"] >= 1
    assert any(item["sku"] == "RUN-40" for item in payload["items"])
    page_two = client.get("/api/products", headers=headers, params={"page": 1, "page_size": 25})
    assert page_two.status_code == 200
    assert page_two.json()["page_size"] == 25
    assert len(page_two.json()["items"]) <= 25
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


def test_list_pages_return_every_record(tmp_path, monkeypatch):
    db = tmp_path / "pages.db"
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
    token = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    first = client.get("/api/products", headers=headers, params={"page": 1, "page_size": 10})
    assert first.status_code == 200
    body = first.json()
    assert body["page_size"] == 10
    assert body["total"] > len(body["items"])
    second = client.get("/api/products", headers=headers, params={"page": 2, "page_size": 10})
    assert second.status_code == 200
    first_ids = {item["id"] for item in body["items"]}
    second_ids = {item["id"] for item in second.json()["items"]}
    assert first_ids and second_ids
    assert first_ids.isdisjoint(second_ids)

    lookup = client.get("/api/products", headers=headers, params={"lookup": True, "active_only": True})
    assert lookup.status_code == 200
    catalog = lookup.json()
    assert catalog["page_size"] == 500
    assert len(catalog["items"]) == catalog["total"]

    collected: list[int] = []
    page = 1
    while True:
        payload = client.get("/api/sales", headers=headers, params={"page": page, "page_size": 10}).json()
        collected.extend(row["id"] for row in payload["items"])
        if len(collected) >= payload["total"] or not payload["items"]:
            break
        page += 1
    assert len(collected) == client.get("/api/sales", headers=headers).json()["total"]
    assert len(collected) == len(set(collected))

    inventory = client.get("/api/reports", headers=headers, params={"table": "inventory", "page": 2, "page_size": 10})
    assert inventory.status_code == 200
    assert inventory.json()["page"] == 2
    assert len(inventory.json()["items"]) == 10
    assert inventory.json()["total"] > 10

    recent = client.get("/api/prices", headers=headers, params={"part": "recent", "page": 2, "page_size": 10})
    assert recent.status_code == 200
    assert recent.json()["page"] == 2
    assert recent.json()["total"] >= len(recent.json()["items"])

    listed = client.get("/api/sales", headers=headers, params={"page": 1, "page_size": 1}).json()["items"][0]
    assert listed["store_name"]
    detail = client.get(f"/api/sales/{listed['id']}", headers=headers)
    assert detail.status_code == 200
    sale = detail.json()
    assert sale["store_name"]
    assert sale["lines"]
    assert sale["lines"][0]["name"]
    assert sale["lines"][0]["unit_price"] is not None

    app.dependency_overrides.clear()
