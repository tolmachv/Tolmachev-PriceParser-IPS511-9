from decimal import Decimal

from sqlalchemy import select

from price_tracker.db import Session
from price_tracker.models import PriceHistory, Product, User


def seed() -> None:
    with Session() as session:
        user = session.scalar(select(User).where(User.telegram_id == 0))

        if user is not None:
            print("Тестовые данные уже добавлены")
            return

        user = User(telegram_id=0, username="demo")
        session.add(user)
        session.flush()

        product = Product(
            user_id=user.id,
            name="Test book",
            url="https://books.toscrape.com/",
            current_price=Decimal("25.50"),
            currency="GBP",
        )

        session.add(product)
        session.flush()

        session.add_all(
            [
                PriceHistory(
                    product_id=product.id,
                    price=Decimal("30.00"),
                ),
                PriceHistory(
                    product_id=product.id,
                    price=Decimal("25.50"),
                ),
            ]
        )

        session.commit()
        print("Тестовые данные добавлены")


if __name__ == "__main__":
    seed()
