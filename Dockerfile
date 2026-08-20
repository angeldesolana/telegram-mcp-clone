FROM python:3.13-alpine

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MCP_TRANSPORT=stdio \
    TELEGRAM_READONLY_MAX_LOOKBACK_HOURS=168

COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir -r requirements.txt

COPY main.py ./
COPY telegram_mcp ./telegram_mcp

RUN adduser -D -h /app appuser && chown -R appuser:appuser /app
USER appuser

# Runtime-only secret bindings required: TELEGRAM_API_ID, TELEGRAM_API_HASH,
# TELEGRAM_SESSION_STRING. Never bake secrets into the image.
CMD ["python", "main.py"]
