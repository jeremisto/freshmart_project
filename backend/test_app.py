import pytest
from app import create_app, db, seed_demo_data, BranchInventory, Customer


@pytest.fixture()
def client(tmp_path):
    database_file = tmp_path / "test.db"
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_file}"})
    with app.app_context():
        db.create_all()
        seed_demo_data()
    test_client = app.test_client()
    test_client.post("/api/auth/signup", json={
        "name": "Test Operator", "email": "operator@example.com", "password": "OperatorPass123"
    })
    yield test_client
    with app.app_context():
        db.session.remove()
        db.drop_all()


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "healthy"


def test_three_kigali_branches_are_seeded(client):
    response = client.get("/api/branches")
    assert response.status_code == 200
    assert len(response.get_json()) == 3


def test_products_are_available_per_branch(client):
    response = client.get("/api/products?branch_id=2")
    assert response.status_code == 200
    assert len(response.get_json()) >= 1
    assert all(p["branch_id"] == 2 for p in response.get_json())


def test_create_product_validation(client):
    response = client.post("/api/products", json={"name": "Test item"})
    assert response.status_code == 400


def test_create_customer_and_earn_loyalty_points(client):
    created = client.post("/api/customers", json={"name": "Test Customer", "phone": "0788111222"})
    assert created.status_code == 201
    customer_id = created.get_json()["id"]
    product = client.get("/api/products?branch_id=1").get_json()[0]
    sale = client.post("/api/sales", json={"branch_id": 1, "customer_id": customer_id, "items": [{"product_id": product["id"], "quantity": 1}]})
    assert sale.status_code == 201
    assert sale.get_json()["loyalty_points_earned"] == int(float(sale.get_json()["total"]) // 1000)
    customer = next(c for c in client.get("/api/customers").get_json() if c["id"] == customer_id)
    assert customer["loyalty_points"] > 0


def test_sale_reduces_selected_branch_stock(client):
    product = client.get("/api/products?branch_id=2").get_json()[0]
    original_stock = product["stock"]
    response = client.post("/api/sales", json={"branch_id": 2, "items": [{"product_id": product["id"], "quantity": 1}]})
    assert response.status_code == 201
    updated = client.get("/api/products?branch_id=2").get_json()
    selected = next(p for p in updated if p["id"] == product["id"])
    assert selected["stock"] == original_stock - 1
    other_branch = client.get("/api/products?branch_id=1").get_json()
    other = next(p for p in other_branch if p["id"] == product["id"])
    assert other["stock"] == original_stock


def test_sale_rejects_insufficient_stock(client):
    product = client.get("/api/products?branch_id=1").get_json()[0]
    response = client.post("/api/sales", json={"branch_id": 1, "items": [{"product_id": product["id"], "quantity": product["stock"] + 1}]})
    assert response.status_code == 409


def test_purchase_order_receipt_updates_branch_inventory(client):
    supplier = client.get("/api/suppliers").get_json()[0]
    product = client.get("/api/products?branch_id=3").get_json()[0]
    before = product["stock"]
    created = client.post("/api/purchase-orders", json={"supplier_id": supplier["id"], "branch_id": 3, "items": [{"product_id": product["id"], "quantity": 8, "unit_cost": 500}]})
    assert created.status_code == 201
    order_id = created.get_json()["id"]
    received = client.post(f"/api/purchase-orders/{order_id}/receive")
    assert received.status_code == 200
    assert received.get_json()["status"] == "received"
    after = client.get("/api/products?branch_id=3").get_json()
    assert next(p for p in after if p["id"] == product["id"])["stock"] == before + 8
    assert client.post(f"/api/purchase-orders/{order_id}/receive").status_code == 409


def test_branch_daily_report_contains_all_branches(client):
    response = client.get("/api/reports/branches/daily")
    assert response.status_code == 200
    assert len(response.get_json()["branches"]) == 3


def test_sale_returns_printable_receipt_and_receipt_can_be_retrieved(client):
    product = client.get("/api/products?branch_id=1").get_json()[0]
    response = client.post("/api/sales", json={"branch_id": 1, "customer_name": "Receipt Customer", "items": [{"product_id": product["id"], "quantity": 2}]})
    assert response.status_code == 201
    receipt = response.get_json()
    assert receipt["receipt_number"] == f"FM-{receipt['id']:06d}"
    assert receipt["customer_name"] == "Receipt Customer"
    assert len(receipt["items"]) == 1
    assert receipt["total"] == receipt["items"][0]["line_total"]
    saved = client.get(f"/api/sales/{receipt['id']}/receipt")
    assert saved.status_code == 200
    assert saved.get_json()["receipt_number"] == receipt["receipt_number"]


def test_receipt_returns_404_for_unknown_sale(client):
    assert client.get("/api/sales/99999/receipt").status_code == 404



def test_signup_creates_account_and_starts_session(client):
    response = client.post("/api/auth/signup", json={
        "name": "FreshMart Admin",
        "email": "admin@example.com",
        "password": "StrongPass123"
    })
    assert response.status_code == 201
    assert response.get_json()["email"] == "admin@example.com"
    assert client.get("/api/auth/me").get_json()["authenticated"] is True


def test_signup_rejects_short_password(client):
    response = client.post("/api/auth/signup", json={
        "name": "Test User", "email": "short@example.com", "password": "123"
    })
    assert response.status_code == 400


def test_login_rejects_wrong_password(client):
    client.post("/api/auth/signup", json={
        "name": "Test User", "email": "user@example.com", "password": "CorrectPass123"
    })
    client.post("/api/auth/logout")
    response = client.post("/api/auth/login", json={
        "email": "user@example.com", "password": "wrong-password"
    })
    assert response.status_code == 401


def test_logout_clears_session(client):
    client.post("/api/auth/signup", json={
        "name": "Test User", "email": "logout@example.com", "password": "StrongPass123"
    })
    response = client.post("/api/auth/logout")
    assert response.status_code == 200
    assert client.get("/api/auth/me").status_code == 401



def test_protected_api_requires_login(tmp_path):
    database_file = tmp_path / "auth-test.db"
    app = create_app({"TESTING": True, "SECRET_KEY": "test-secret", "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_file}"})
    with app.app_context():
        db.create_all()
        seed_demo_data()
    client = app.test_client()
    assert client.get("/api/branches").status_code == 401
    registered = client.post("/api/auth/signup", json={
        "name": "Protected User", "email": "protected@example.com", "password": "SecurePass123"
    })
    assert registered.status_code == 201
    assert client.get("/api/branches").status_code == 200
    with app.app_context():
        db.session.remove()
        db.drop_all()
