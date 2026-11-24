FROM python:3.14-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY pyproject.toml .
COPY src ./src
COPY config ./config
RUN pip install --no-cache-dir --no-deps .

ENV CONFIG_PATH=/app/config/config.yaml
ENV DATA_PATH=/data

EXPOSE 8888
CMD ["uvicorn", "reg_copilot.api:app", "--host", "0.0.0.0", "--port", "8888"]
