# syntax=docker/dockerfile:1
FROM python:3.12-slim AS builder
WORKDIR /deps
COPY api/requirements.txt .
RUN pip install --no-cache-dir --target=/deps -r requirements.txt

FROM python:3.12-slim
WORKDIR /app

RUN groupadd --gid 1000 app && useradd --uid 1000 --gid app --shell /bin/bash app

COPY --from=builder /deps /usr/local/lib/python3.12/site-packages
COPY api/app ./app
COPY model/model-1.0.0.joblib ./model/model-1.0.0.joblib

ENV MODEL_PATH=/app/model/model-1.0.0.joblib
ENV PYTHONUNBUFFERED=1

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').getcode()==200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
