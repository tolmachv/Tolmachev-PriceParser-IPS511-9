import os

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import sessionmaker

load_dotenv()


def get_url() -> URL:
    return URL.create(
        "postgresql+psycopg",
        username="tracker",
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST", "localhost"),
        port=5432,
        database="price_tracker",
    )


engine = create_engine(get_url(), pool_pre_ping=True)
Session = sessionmaker(bind=engine)
