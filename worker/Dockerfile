FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    libjpeg-dev \
    zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./

RUN pip install --upgrade pip && \
    pip install -e .

COPY shared/ ./shared/
COPY api/app/models/ ./api/app/models/
COPY worker/ ./worker/

RUN mkdir -p /app/storage/originals /app/storage/pdfs

CMD ["python", "-m", "worker.main"]

