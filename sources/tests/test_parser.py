from decimal import Decimal

import pytest
from price_tracker.parser import ProductParser


def test_product_info():
    html = """
    <div class="product_main">
        <h1>Test book</h1>
        <p class="price_color">£25.50</p>
    </div>
    """

    info = ProductParser().extract_product_info(html)

    assert info.name == "Test book"
    assert info.price == Decimal("25.50")
    assert info.currency == "GBP"


def test_missing_price():
    with pytest.raises(ValueError):
        ProductParser().extract_product_info("<h1>Book</h1>")


def test_wrong_site():
    with pytest.raises(ValueError):
        ProductParser().get_product_info("https://example.com")
