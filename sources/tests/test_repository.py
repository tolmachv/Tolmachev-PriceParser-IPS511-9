import os
from decimal import Decimal
from uuid import uuid4

import pytest
from price_tracker import repository
from price_tracker.db import engine
from price_tracker.models import Product
from price_tracker.parser import ProductInfo
from price_tracker.repository import ProductRepository
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker


@pytest.fixture
def repo(monkeypatch):
    if os.getenv("RUN_DB_TESTS") != "1":
        pytest.skip("Database tests are disabled")

    with engine.connect() as connection:
        transaction = connection.begin()

        session = sessionmaker(
            bind=connection,
            join_transaction_mode="create_savepoint",
        )

        monkeypatch.setattr(repository, "Session", session)

        yield ProductRepository()

        transaction.rollback()


@pytest.fixture
def user_id():
    return uuid4().int % (10**12) + 10**12


@pytest.fixture
def info():
    return ProductInfo(
        name="Test book",
        price=Decimal("25.50"),
        currency="GBP",
    )


def test_add_product(repo, user_id, info):
    product_id = repo.add_product(user_id, "test", "https://example.com/book", info)

    products = repo.get_products(user_id)
    history = repo.get_history(user_id, product_id)

    assert len(products) == 1
    assert products[0].id == product_id
    assert products[0].current_price == info.price
    assert history[0].price == info.price


def test_duplicate_product(repo, user_id, info):
    url = "https://example.com/book"

    repo.add_product(user_id, "test", url, info)
    result = repo.add_product(user_id, "test", url, info)

    assert result is None
    assert len(repo.get_products(user_id)) == 1


def test_remove_product(repo, user_id, info):
    product_id = repo.add_product(user_id, "test", "https://example.com/book", info)

    assert repo.remove_product(user_id, product_id)
    assert repo.get_products(user_id) == []
    assert repo.get_history(user_id, product_id) == []


def test_other_user_product(repo, user_id, info):
    product_id = repo.add_product(user_id, "test", "https://example.com/book", info)

    other_user = user_id + 1

    assert not repo.remove_product(other_user, product_id)
    assert repo.get_history(other_user, product_id) == []
    assert len(repo.get_products(user_id)) == 1


def test_update_price(repo, user_id, info):
    product_id = repo.add_product(user_id, "test", "https://example.com/book", info)

    new_price = Decimal("20.00")

    assert repo.update_price(product_id, new_price) == info.price

    product = repo.get_product(user_id, product_id)
    history = repo.get_history(user_id, product_id)

    assert product.current_price == new_price
    assert len(history) == 2
    assert history[0].price == new_price
    assert history[1].price == info.price

    assert repo.update_price(product_id, new_price) is None
    assert len(repo.get_history(user_id, product_id)) == 2


def test_unique_product_constraint(repo, user_id, info):
    url = "https://example.com/book"

    repo.add_product(user_id, "test", url, info)
    product = repo.get_products(user_id)[0]

    with repository.Session() as session:
        duplicate = Product(
            user_id=product.user_id,
            name=info.name,
            url=url,
            current_price=info.price,
            currency=info.currency,
        )
        session.add(duplicate)

        with pytest.raises(IntegrityError) as error:
            session.flush()

        assert "uq_products_user_id_url" in str(error.value)
        session.rollback()


def test_same_product_for_different_users(repo, user_id, info):
    url = "https://example.com/book"
    other_user = user_id + 1

    first = repo.add_product(user_id, "test", url, info)
    second = repo.add_product(other_user, "test", url, info)

    assert first is not None
    assert second is not None
    assert first != second
    assert len(repo.get_products(user_id)) == 1
    assert len(repo.get_products(other_user)) == 1
