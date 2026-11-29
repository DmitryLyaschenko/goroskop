FROM python:3.11-slim
WORKDIR /app
# pyswisseph собирается из исходников — нужен компилятор C
RUN apt-get update && apt-get install -y --no-install-recommends gcc build-essential && rm -rf /var/lib/apt/lists/*
COPY docker/api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Copy only necessary application code
COPY app/api/ ./app/api/
COPY app/core/ ./app/core/
COPY app/db/ ./app/db/
EXPOSE 8000
CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]