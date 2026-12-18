import asyncio
import logging
from decimal import InvalidOperation

import requests
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from sqlalchemy.exc import SQLAlchemyError

from price_tracker.parser import ProductParser
from price_tracker.repository import ProductRepository


class Monitor:
    def __init__(
        self,
        repo: ProductRepository,
        parser: ProductParser,
    ) -> None:
        self.repo = repo
        self.parser = parser

    async def check_prices(self, bot: Bot) -> None:
        try:
            products = await asyncio.to_thread(self.repo.get_tracked_products)
        except SQLAlchemyError:
            logging.exception("Не удалось получить товары")
            return

        logging.info("Товаров для проверки: %s", len(products))

        for telegram_id, product in products:
            try:
                info = await asyncio.to_thread(
                    self.parser.get_product_info,
                    product.url,
                )

                if info.currency != product.currency:
                    continue

                if not info.price.is_finite() or info.price < 0:
                    continue

                old_price = await asyncio.to_thread(
                    self.repo.update_price,
                    product.id,
                    info.price,
                )

                if old_price is None:
                    continue

                difference = abs(old_price - info.price)

                if info.price < old_price:
                    title = "Цена снизилась!"
                else:
                    title = "Цена выросла!"

                await bot.send_message(
                    chat_id=telegram_id,
                    text=(
                        f"{title}\n\n"
                        f"Товар: {product.name}\n"
                        f"Старая цена: {old_price} {info.currency}\n"
                        f"Новая цена: {info.price} {info.currency}\n"
                        f"Разница: {difference} {info.currency}\n\n"
                        f"{product.url}"
                    ),
                )

            except (
                ValueError,
                InvalidOperation,
                requests.RequestException,
                SQLAlchemyError,
                TelegramAPIError,
            ):
                logging.exception(
                    "Ошибка проверки товара %s",
                    product.id,
                )

    async def run(self, bot: Bot, interval: int) -> None:
        while True:
            await self.check_prices(bot)
            await asyncio.sleep(interval)
