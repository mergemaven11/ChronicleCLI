FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CHRONICLE_DATA_DIR=/data

WORKDIR /app

COPY pyproject.toml poetry.lock README.md ./
COPY cli ./cli
COPY journal.py ./journal.py

RUN python -m pip install --no-cache-dir .

VOLUME ["/data"]
ENTRYPOINT ["chronicle"]
CMD ["--help"]
