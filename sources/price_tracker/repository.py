from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from price_tracker.db import Session
from price_tracker.models import PriceHistory, Product, User
from price_tracker.parser import ProductInfo


class ProductRepository:
    def get_user_id(self, session, telegram_id, username) -> int:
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

            product = session.scalar(
                select(Product).where(
                    Product.user_id == user_id,
                    Product.url == url,
                )
            )

            if product is not None:
                session.commit()
                return None

            product = Product(
                user_id=user_id,
                name=info.name,
                url=url,
                current_price=info.price,
                currency=info.currency,
            )

            session.add(product)
            session.flush()

            session.add(
                PriceHistory(
                    product_id=product.id,
                    price=info.price,
                )
            )

            product_id = product.id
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
