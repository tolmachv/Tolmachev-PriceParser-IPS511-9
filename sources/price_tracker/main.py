import asyncio
import logging
import os
from contextlib import suppress
from decimal import InvalidOperation

import requests
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import Message
from dotenv import load_dotenv
from sqlalchemy.exc import SQLAlchemyError

from price_tracker.monitor import Monitor
from price_tracker.parser import ProductInfo, ProductParser
from price_tracker.repository import ProductRepository

dp = Dispatcher()
dp.message.filter(F.chat.type == "private")

parser = ProductParser()
repo = ProductRepository()


async def get_info(message: Message, url: str) -> ProductInfo | None:
    try:
        return await asyncio.to_thread(parser.get_product_info, url)
    except ValueError as error:
        await message.answer(str(error))
    except requests.RequestException, InvalidOperation:
        await message.answer("Не удалось получить цену товара")

    return None


def get_id(command: CommandObject) -> int | None:
    try:
        product_id = int(command.args or "")

        if 0 < product_id <= 2147483647:
            return product_id
    except ValueError:
        pass

    return None


@dp.message(CommandStart())
async def start(message: Message) -> None:
    user = message.from_user

    if user is None:
        return

    try:
        await asyncio.to_thread(repo.register, user.id, user.username)
    except SQLAlchemyError:
        logging.exception("Ошибка регистрации")
        await message.answer("Не удалось подключиться к базе")
        return

    await message.answer(
        "Привет! Я бот для отслеживания цен.\n"
        "Добавь товар через /add и ссылку.\n"
        "Список команд: /help"
    )


@dp.message(Command("help"))
async def help_command(message: Message) -> None:
    await message.answer(
        "/start - начать работу\n"
        "/check - узнать цену по ссылке\n"
        "/add - добавить товар\n"
        "/list - мои товары\n"
        "/remove - удалить товар по ID\n"
        "/history - история цен по ID\n\n"
        "Пока поддерживается books.toscrape.com"
    )


@dp.message(Command("check"))
async def check(message: Message, command: CommandObject) -> None:
    if not command.args:
        await message.answer("Отправь /check и ссылку")
        return

    url = command.args.strip()
    info = await get_info(message, url)

    if info is None:
        return

    await message.answer(
        f"Товар: {info.name}\nЦена: {info.price} {info.currency}\nСсылка: {url}"
    )


@dp.message(Command("add"))
async def add(message: Message, command: CommandObject) -> None:
    user = message.from_user

    if user is None:
        return

    if not command.args:
        await message.answer("Отправь /add и ссылку")
        return

    url = command.args.strip()

    if len(url) > 2048:
        await message.answer("Слишком длинная ссылка")
        return

    info = await get_info(message, url)

    if info is None:
        return

    try:
        product_id = await asyncio.to_thread(
            repo.add_product,
            user.id,
            user.username,
            url,
            info,
        )
    except SQLAlchemyError:
        logging.exception("Ошибка добавления товара")
        await message.answer("Не удалось сохранить товар")
        return

    if product_id is None:
        await message.answer("Этот товар уже добавлен")
        return

    await message.answer(
        f"Товар добавлен!\n\n"
        f"ID: {product_id}\n"
        f"Название: {info.name}\n"
        f"Цена: {info.price} {info.currency}"
    )


@dp.message(Command("list"))
async def products(message: Message) -> None:
    user = message.from_user

    if user is None:
        return

    try:
        items = await asyncio.to_thread(repo.get_products, user.id)
    except SQLAlchemyError:
        logging.exception("Ошибка получения товаров")
        await message.answer("Не удалось получить товары")
        return

    if not items:
        await message.answer("У тебя пока нет товаров")
        return

    for i in range(0, len(items), 10):
        lines = ["Твои товары:\n"]

        for product in items[i : i + 10]:
            lines.append(
                f"ID: {product.id}\n"
                f"{product.name}\n"
                f"Цена: {product.current_price} "
                f"{product.currency}\n"
            )

        await message.answer("\n".join(lines))


@dp.message(Command("remove"))
async def remove(message: Message, command: CommandObject) -> None:
    user = message.from_user
    product_id = get_id(command)

    if user is None:
        return

    if product_id is None:
        await message.answer("Пример: /remove 2")
        return

    try:
        removed = await asyncio.to_thread(repo.remove_product, user.id, product_id)
    except SQLAlchemyError:
        logging.exception("Ошибка удаления товара")
        await message.answer("Не удалось удалить товар")
        return

    if removed:
        await message.answer("Товар удалён")
    else:
        await message.answer("Товар не найден")


@dp.message(Command("history"))
async def history(message: Message, command: CommandObject) -> None:
    user = message.from_user
    product_id = get_id(command)

    if user is None:
        return

    if product_id is None:
        await message.answer("Пример: /history 2")
        return

    try:
        items = await asyncio.to_thread(repo.get_history, user.id, product_id)
    except SQLAlchemyError:
        logging.exception("Ошибка получения истории")
        await message.answer("Не удалось получить историю")
        return

    if not items:
        await message.answer("История не найдена")
        return

    lines = ["История цен:\n"]

    for item in items:
        date = item.checked_at.strftime("%d.%m.%Y %H:%M")
        lines.append(f"{date} UTC: {item.price}")

    await message.answer("\n".join(lines))


async def main() -> None:
    load_dotenv()

    token = os.getenv("BOT_TOKEN")

    if not token:
        raise RuntimeError("Укажи BOT_TOKEN в файле .env")

    logging.basicConfig(level=logging.INFO)

    interval = int(os.getenv("CHECK_INTERVAL", "1800"))

    if interval <= 0:
        raise ValueError("Интервал должен быть больше нуля")

    bot = Bot(token=token)
    monitor = Monitor(repo, parser)

    task = asyncio.create_task(monitor.run(bot, interval))

    try:
        await dp.start_polling(bot, close_bot_session=False)
    finally:
        task.cancel()

        with suppress(asyncio.CancelledError):
            await task

        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
