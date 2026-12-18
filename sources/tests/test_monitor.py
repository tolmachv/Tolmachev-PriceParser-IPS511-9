import asyncio
from decimal import Decimal
from unittest.mock import AsyncMock, Mock

import pytest
from aiogram import Bot
from price_tracker.models import Product
from price_tracker.monitor import Monitor
from price_tracker.parser import ProductInfo, ProductParser
from price_tracker.repository import ProductRepository


@pytest.mark.parametrize(
    "old_price, expected",
    [
        (Decimal("30.00"), "Цена снизилась!"),
        (Decimal("10.00"), "Цена выросла!"),
        (None, None),
    ],
)
def test_notification(old_price, expected):
    repo = Mock(spec=ProductRepository)
    parser = Mock(spec=ProductParser)
    bot = AsyncMock(spec=Bot)

    product = Product(
        id=1,
        name="Test book",
        url="https://books.toscrape.com/book",
        current_price=Decimal("25.50"),
        currency="GBP",
    )

    repo.get_tracked_products.return_value = [(123, product)]
    repo.update_price.return_value = old_price

    parser.get_product_info.return_value = ProductInfo(
        name="Test book",
        price=Decimal("20.00"),
        currency="GBP",
    )

    monitor = Monitor(repo, parser)

    asyncio.run(monitor.check_prices(bot))

    repo.update_price.assert_called_once_with(1, Decimal("20.00"))

    if expected is None:
        bot.send_message.assert_not_called()
    else:
        bot.send_message.assert_awaited_once()
        message = bot.send_message.call_args.kwargs
        assert message["chat_id"] == 123
        assert expected in message["text"]
