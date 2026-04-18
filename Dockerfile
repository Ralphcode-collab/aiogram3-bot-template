FROM python:3.12-slim AS builder
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt

FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
        libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -r -u 1000 bot
COPY --from=builder /root/.local /home/bot/.local
COPY --chown=bot:bot bot/ ./bot/
ENV PATH=/home/bot/.local/bin:$PATH
USER bot
EXPOSE 8080
CMD ["python", "-m", "bot.main"]
