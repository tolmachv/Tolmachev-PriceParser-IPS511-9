FROM python:3.14-slim

WORKDIR /app

ENV PYTHONPATH=/app/sources
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY sources/ sources/
COPY migrations/ migrations/
COPY alembic.ini .

RUN useradd -m appuser
USER appuser

CMD ["python", "-m", "price_tracker.main"]
