import asyncio
import logging
import os
from decimal import InvalidOperation

import requests
from aiogram import Bot, Dispatcher
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import Message
from dotenv import load_dotenv

from price_tracker.parser import ProductParser

dp = Dispatcher()
parser = ProductParser()


@dp.message(CommandStart())
async def start(message: Message) -> None:
    await message.answer(
        "Привет! Я бот для отслеживания цен.\n"
        "Чтобы узнать цену товара, отправь /check и ссылку.\n"
        "Список команд: /help"
    )


@dp.message(Command("help"))
async def help_command(message: Message) -> None:
    await message.answer(
        "/start - начать работу\n"
        "/check - узнать цену товара по ссылке\n\n"
        "Пока поддерживается сайт books.toscrape.com"
    )


@dp.message(Command("check"))
async def check(message: Message, command: CommandObject) -> None:
    if not command.args:
        await message.answer("Отправь /check и ссылку на товар")
        return

    url = command.args.strip()

    try:
        info = await asyncio.to_thread(parser.get_product_info, url)
    except ValueError as error:
        await message.answer(str(error))
        return
    except (requests.RequestException, InvalidOperation):
        await message.answer("Не удалось получить цену товара")
        return

    await message.answer(
        f"Товар: {info.name}\nЦена: {info.price} {info.currency}\nСсылка: {url}"
    )


async def main() -> None:
    load_dotenv()

    token = os.getenv("BOT_TOKEN")

    if not token:
        raise RuntimeError("Укажи BOT_TOKEN в файле .env")

    logging.basicConfig(level=logging.INFO)

    bot = Bot(token=token)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
