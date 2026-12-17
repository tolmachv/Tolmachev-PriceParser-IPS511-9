from dataclasses import dataclass
from decimal import Decimal
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup


@dataclass
class ProductInfo:
    name: str
    price: Decimal
    currency: str


class ProductParser:
    def get_product_info(self, url: str) -> ProductInfo:
        address = urlparse(url)

        if address.netloc != "books.toscrape.com" or address.scheme != "https":
            raise ValueError("Этот сайт пока не поддерживается")

        response = requests.get(url, timeout=10, allow_redirects=False)
        response.raise_for_status()

        if response.status_code != 200:
            raise ValueError("Не удалось открыть страницу")

        response.encoding = "utf-8"

        return self.extract_product_info(response.text)

    def extract_product_info(self, html: str) -> ProductInfo:
        soup = BeautifulSoup(html, "html.parser")

        name = soup.select_one(".product_main h1")
        price = soup.select_one(".product_main .price_color")

        if name is None or price is None:
            raise ValueError("Не удалось найти название или цену")

        value = price.get_text(strip=True)

        if not value.startswith("£"):
            raise ValueError("Не удалось определить валюту")

        return ProductInfo(
            name=name.get_text(strip=True),
            price=Decimal(value[1:]),
            currency="GBP",
        )
