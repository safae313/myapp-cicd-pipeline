import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pytest
from unittest.mock import Mock
from flask.sessions import SecureCookieSessionInterface

import app as shop_app
import tasks as shop_tasks


# ------------------------------------------
# Fake database for automated tests
# ------------------------------------------

class FakeCursor:
    def __init__(self, rows=None, row=None):
        self.rows = rows or []
        self.row = row

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.row


class FakeDatabase:
    def __init__(self):
        self.products = [
            {
                "id": 1,
                "name": "Clavier mécanique",
                "description": "Clavier compact",
                "price": 59.99,
            },
            {
                "id": 2,
                "name": "Souris sans fil",
                "description": "Souris ergonomique",
                "price": 24.50,
            },
        ]
        self.orders = []
        self.order_items = []
        self.fail_order_insert = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, query, params=None):
        query = " ".join(query.split()).lower()

        if "select * from products" in query:
            return FakeCursor(rows=self.products)

        if "where id = any" in query:
            ids = params[0]
            products = [
                p for p in self.products if p["id"] in ids
            ]
            return FakeCursor(rows=products)

        if "where id =" in query:
            product_id = params[0]
            product = next(
                (p for p in self.products if p["id"] == product_id),
                None,
            )
            return FakeCursor(row=product)

        if "insert into orders" in query:
            if self.fail_order_insert:
                raise RuntimeError("Database unavailable")

            order_id = len(self.orders) + 1
            self.orders.append({
                "id": order_id,
                "customer_name": params[0],
                "customer_email": params[1],
                "total": params[2],
            })
            return FakeCursor(row={"id": order_id})

        if "insert into order_items" in query:
            self.order_items.append(params)
            return FakeCursor()

        raise AssertionError(f"Unexpected SQL query: {query}")


# ------------------------------------------
# Pytest fixture
# ------------------------------------------

@pytest.fixture
def client(monkeypatch):
    fake_db = FakeDatabase()

    original_session_interface = shop_app.app.session_interface

    shop_app.app.config.update(
        TESTING=True,
        SECRET_KEY="pytest-test-secret",
    )

    # Avoid connecting to Redis during tests
    shop_app.app.session_interface = SecureCookieSessionInterface()

    # Replace the real database with our fake database
    monkeypatch.setattr(
        shop_app,
        "get_db",
        lambda: fake_db,
    )

    # Avoid sending real Celery tasks
    monkeypatch.setattr(
        shop_app.send_order_email,
        "delay",
        Mock(),
    )

    with shop_app.app.test_client() as test_client:
        yield test_client, fake_db

    shop_app.app.session_interface = original_session_interface


# ------------------------------------------
# Home and cart tests
# ------------------------------------------

def test_home_page(client):
    test_client, _ = client

    response = test_client.get("/")

    assert response.status_code == 200
    assert b"Clavier" in response.data


def test_empty_cart(client):
    test_client, _ = client

    response = test_client.get("/cart")

    assert response.status_code == 200


def test_add_product_to_cart(client):
    test_client, _ = client

    response = test_client.post("/add/1")

    assert response.status_code == 302
    assert response.location.endswith("/cart")

    with test_client.session_transaction() as session:
        assert session["cart"]["1"] == 1


def test_add_unknown_product(client):
    test_client, _ = client

    response = test_client.post("/add/999")

    assert response.status_code == 302
    assert response.location.endswith("/")


def test_remove_product_from_cart(client):
    test_client, _ = client

    with test_client.session_transaction() as session:
        session["cart"] = {"1": 2}

    response = test_client.post("/remove/1")

    assert response.status_code == 302

    with test_client.session_transaction() as session:
        assert "1" not in session["cart"]


# ------------------------------------------
# Checkout tests
# ------------------------------------------

def test_checkout_page(client):
    test_client, _ = client

    response = test_client.get("/checkout")

    assert response.status_code == 200


def test_checkout_missing_customer_information(client):
    test_client, _ = client

    with test_client.session_transaction() as session:
        session["cart"] = {"1": 1}

    response = test_client.post(
        "/checkout",
        data={"name": "", "email": ""},
    )

    assert response.status_code == 200
    assert "Veuillez renseigner" in response.get_data(as_text=True)


def test_checkout_empty_cart(client):
    test_client, _ = client

    response = test_client.post(
        "/checkout",
        data={
            "name": "Test Customer",
            "email": "test@example.com",
        },
    )

    assert response.status_code == 302
    assert response.location.endswith("/cart")


def test_successful_checkout(client):
    test_client, fake_db = client

    with test_client.session_transaction() as session:
        session["cart"] = {"1": 2}

    response = test_client.post(
        "/checkout",
        data={
            "name": "Test Customer",
            "email": "test@example.com",
        },
    )

    assert response.status_code == 200
    assert b"Test Customer" in response.data

    assert len(fake_db.orders) == 1
    assert fake_db.orders[0]["total"] == pytest.approx(119.98)

    assert len(fake_db.order_items) == 1

    with test_client.session_transaction() as session:
        assert "cart" not in session

    shop_app.send_order_email.delay.assert_called_once()


def test_checkout_database_error(client):
    test_client, fake_db = client

    fake_db.fail_order_insert = True

    with test_client.session_transaction() as session:
        session["cart"] = {"1": 1}

    response = test_client.post(
        "/checkout",
        data={
            "name": "Test Customer",
            "email": "test@example.com",
        },
    )

    assert response.status_code == 200
    assert "Une erreur est survenue" in response.get_data(as_text=True)

    shop_app.send_order_email.delay.assert_not_called()


# ------------------------------------------
# Celery task tests
# ------------------------------------------

def test_send_order_email(monkeypatch):
    monkeypatch.setattr(
        shop_tasks.time,
        "sleep",
        Mock(),
    )

    result = shop_tasks.send_order_email.run(
        123,
        "Test Customer",
        "test@example.com",
    )

    assert result == {
        "status": "sent",
        "order_id": 123,
        "customer_email": "test@example.com",
    }
