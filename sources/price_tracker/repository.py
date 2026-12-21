from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session as OrmSession

from price_tracker.db import Session
from price_tracker.models import PriceHistory, Product, User
from price_tracker.parser import ProductInfo
from price_tracker.price_checker import price_changed


class ProductRepository:
    def get_user_id(
        self, session: OrmSession, telegram_id: int, username: str | None
    ) -> int:
        query = insert(User).values(
            telegram_id=telegram_id,
            username=username,
        )

        query = query.on_conflict_do_update(
            index_elements=[User.telegram_id],
            set_={"username": username},
        )

        result = query.returning(User.id)

        return session.execute(result).scalar_one()

    def register(self, telegram_id: int, username: str | None) -> None:
        with Session() as session:
            self.get_user_id(session, telegram_id, username)
            session.commit()

    def add_product(
        self,
        telegram_id: int,
        username: str | None,
        url: str,
        info: ProductInfo,
    ) -> int | None:
        with Session() as session:
            user_id = self.get_user_id(session, telegram_id, username)

            query = (
                insert(Product)
                .values(
                    user_id=user_id,
                    name=info.name,
                    url=url,
                    current_price=info.price,
                    currency=info.currency,
                )
                .on_conflict_do_nothing(index_elements=[Product.user_id, Product.url])
                .returning(Product.id)
            )

            product_id = session.execute(query).scalar_one_or_none()

            if product_id is not None:
                session.add(
                    PriceHistory(
                        product_id=product_id,
                        price=info.price,
                    )
                )

            session.commit()

            return product_id

    def get_products(self, telegram_id: int) -> list[Product]:
        with Session() as session:
            query = (
                select(Product)
                .join(User)
                .where(User.telegram_id == telegram_id)
                .order_by(Product.id)
            )

            return list(session.scalars(query).all())

    def remove_product(self, telegram_id: int, product_id: int) -> bool:
        with Session() as session:
            product = session.scalar(
                select(Product)
                .join(User)
                .where(
                    User.telegram_id == telegram_id,
                    Product.id == product_id,
                )
            )

            if product is None:
                return False

            session.execute(
                delete(PriceHistory).where(PriceHistory.product_id == product_id)
            )

            session.delete(product)
            session.commit()

            return True

    def get_history(self, telegram_id: int, product_id: int) -> list[PriceHistory]:
        with Session() as session:
            query = (
                select(PriceHistory)
                .join(Product)
                .join(User)
                .where(
                    User.telegram_id == telegram_id,
                    Product.id == product_id,
                )
                .order_by(PriceHistory.id.desc())
                .limit(10)
            )

            return list(session.scalars(query).all())

    def get_product(self, telegram_id: int, product_id: int) -> Product | None:
        with Session() as session:
            return session.scalar(
                select(Product)
                .join(User)
                .where(
                    User.telegram_id == telegram_id,
                    Product.id == product_id,
                )
            )

    def update_product(
        self, telegram_id: int, product_id: int, name: str
    ) -> Product | None:
        with Session() as session:
            product = session.scalar(
                select(Product)
                .join(User)
                .where(
                    User.telegram_id == telegram_id,
                    Product.id == product_id,
                )
            )

            if product is None:
                return None

            product.name = name
            session.commit()
            session.refresh(product)

            return product

    def get_tracked_products(self) -> list[tuple[int, Product]]:
        with Session() as session:
            query = (
                select(User.telegram_id, Product)
                .join(User, Product.user_id == User.id)
                .where(User.telegram_id > 0)
                .order_by(Product.id)
            )

            return [
                (telegram_id, product)
                for telegram_id, product in session.execute(query)
            ]

    def update_price(self, product_id: int, new_price: Decimal) -> Decimal | None:
        with Session() as session:
            product = session.scalar(
                select(Product).where(Product.id == product_id).with_for_update()
            )

            if product is None:
                return None

            old_price = product.current_price
            product.checked_at = datetime.now(UTC)

            if not price_changed(old_price, new_price):
                session.commit()
                return None

            product.current_price = new_price

            session.add(
                PriceHistory(
                    product_id=product.id,
                    price=new_price,
                )
            )

            session.commit()

            return old_price
