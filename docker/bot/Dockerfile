FROM python:3.11-slim
WORKDIR /app
# gcc — для сборки колёс; libcairo2 — рендер SVG→PNG (cairosvg); шрифты — кириллица в PDF
RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc libcairo2 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
COPY docker/bot/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/bot/ ./app/bot/
COPY app/core/ ./app/core/
EXPOSE 8080
CMD ["python", "app/bot/bot.py"]
