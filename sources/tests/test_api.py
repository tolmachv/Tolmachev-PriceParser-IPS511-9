import os
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from price_tracker import api, repository
from price_tracker.db import engine
from price_tracker.parser import ProductInfo
from sqlalchemy.orm import sessionmaker

headers = {"X-API-Key": "test-key"}
url = "https://books.toscrape.com/test-book"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("API_KEY", "test-key")

    with TestClient(api.app) as client:
        yield client


@pytest.fixture
def db_client(client, monkeypatch):
    if os.getenv("RUN_DB_TESTS") != "1":
        pytest.skip("Database tests are disabled")

    with engine.connect() as connection:
        transaction = connection.begin()

        session = sessionmaker(
            bind=connection,
            join_transaction_mode="create_savepoint",
        )

        monkeypatch.setattr(repository, "Session", session)
        monkeypatch.setattr(api, "user_id", uuid4().int % (10**12) + 10**12)

        monkeypatch.setattr(
            api.parser,
            "get_product_info",
            lambda url: ProductInfo(
                name="Test book",
                price=Decimal("25.50"),
                currency="GBP",
            ),
        )

        try:
            yield client
        finally:
            transaction.rollback()


def test_without_key(client):
    response = client.get("/products")

    assert response.status_code == 401


def test_wrong_key(client):
    response = client.get(
        "/products",
        headers={"X-API-Key": "wrong"},
    )

    assert response.status_code == 401


def test_invalid_url(client):
    response = client.post(
        "/products",
        json={"url": ""},
        headers=headers,
    )

    assert response.status_code == 422


def test_invalid_name(client):
    response = client.put(
        "/products/1",
        json={"name": "   "},
        headers=headers,
    )

    assert response.status_code == 422


def test_crud(db_client):
    response = db_client.post(
        "/products",
        json={"url": url},
        headers=headers,
    )

    assert response.status_code == 201

    product_id = response.json()["id"]

    response = db_client.get(
        f"/products/{product_id}",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Test book"

    response = db_client.put(
        f"/products/{product_id}",
        json={"name": "New name"},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["name"] == "New name"

    response = db_client.get(
        f"/products/{product_id}/history",
        headers=headers,
    )

    assert response.status_code == 200
    assert Decimal(response.json()[0]["price"]) == Decimal("25.50")

    response = db_client.delete(
        f"/products/{product_id}",
        headers=headers,
    )

    assert response.status_code == 200

    response = db_client.get(
        f"/products/{product_id}",
        headers=headers,
    )

    assert response.status_code == 404


def test_duplicate(db_client):
    db_client.post(
        "/products",
        json={"url": url},
        headers=headers,
    )

    response = db_client.post(
        "/products",
        json={"url": url},
        headers=headers,
    )

    assert response.status_code == 409
