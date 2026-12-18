import logging
import os
import secrets
from decimal import InvalidOperation

import requests
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from sqlalchemy.exc import SQLAlchemyError

from price_tracker.models import PriceHistory, Product
from price_tracker.parser import ProductParser
from price_tracker.repository import ProductRepository
from price_tracker.schemas import (
    HistoryResponse,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
)

repo = ProductRepository()
parser = ProductParser()
user_id = 0

api_key = APIKeyHeader(name="X-API-Key", auto_error=False)


def check_key(key: str | None = Depends(api_key)) -> None:
    expected = os.getenv("API_KEY")

    if not expected or not key:
        raise HTTPException(401, "Нет доступа")

    if not secrets.compare_digest(key.encode(), expected.encode()):
        raise HTTPException(401, "Неверный ключ")


app = FastAPI(
    title="Price Tracker API",
    description="API для работы с отслеживаемыми товарами",
    version="1.0",
    dependencies=[Depends(check_key)],
)


@app.exception_handler(SQLAlchemyError)
async def db_error(request: Request, error: SQLAlchemyError) -> JSONResponse:
    logging.error("Ошибка базы данных: %s", type(error).__name__)

    return JSONResponse(
        status_code=500,
        content={"detail": "Ошибка работы с базой"},
    )


@app.get("/products", response_model=list[ProductResponse])
def products() -> list[Product]:
    return repo.get_products(user_id)


@app.get("/products/{product_id}", response_model=ProductResponse)
def product(product_id: int) -> Product:
    item = repo.get_product(user_id, product_id)

    if item is None:
        raise HTTPException(404, "Товар не найден")

    return item


@app.post(
    "/products",
    response_model=ProductResponse,
    status_code=201,
)
def add(data: ProductCreate) -> Product:
    try:
        info = parser.get_product_info(data.url)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except requests.RequestException, InvalidOperation:
        raise HTTPException(502, "Не удалось получить цену") from None

    product_id = repo.add_product(user_id, "demo", data.url, info)

    if product_id is None:
        raise HTTPException(409, "Товар уже добавлен")

    return product(product_id)


@app.put("/products/{product_id}", response_model=ProductResponse)
def update(product_id: int, data: ProductUpdate) -> Product:
    item = repo.update_product(user_id, product_id, data.name)

    if item is None:
        raise HTTPException(404, "Товар не найден")

    return item


@app.delete("/products/{product_id}")
def remove(product_id: int) -> dict[str, str]:
    if not repo.remove_product(user_id, product_id):
        raise HTTPException(404, "Товар не найден")

    return {"message": "Товар удалён"}


@app.get(
    "/products/{product_id}/history",
    response_model=list[HistoryResponse],
)
def history(product_id: int) -> list[PriceHistory]:
    product(product_id)

    return repo.get_history(user_id, product_id)
