import os
import time
import warnings
from pathlib import Path
from threading import Lock

import joblib
from fastapi import FastAPI
from opentelemetry import metrics
from pydantic import BaseModel, Field

warnings.filterwarnings("ignore", message="X does not have valid feature names")

try:
    from azure.monitor.opentelemetry import configure_azure_monitor

    if os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING"):
        configure_azure_monitor()
except ImportError:
    pass

API_VERSION = "1.0.0"
MODEL_PATH = Path(os.getenv("MODEL_PATH", "/app/model/model-1.0.0.joblib"))

_load_start = time.perf_counter()
_artifact = joblib.load(MODEL_PATH)
_model = _artifact["model"]
_model_version = _artifact["model_version"]
_feature_columns = _artifact["feature_columns"]
_model_load_ms = (time.perf_counter() - _load_start) * 1000

# Custom OpenTelemetry metrics, exported to Application Insights (customMetrics table)
_meter = metrics.get_meter("sales-forecast-api")
_inference_counter = _meter.create_counter(
    "inferences", unit="1", description="Number of product forecasts returned"
)
_latency_histogram = _meter.create_histogram(
    "model_latency_ms", unit="ms", description="Model inference latency per /predict call"
)

_metrics_lock = Lock()
_metrics = {"calls": 0, "total_latency_ms": 0.0}

app = FastAPI(title="Sales Forecast API", version=API_VERSION)


class ProductFeatures(BaseModel):
    product_id: str = Field(min_length=1)
    units_1w_ago: float = Field(ge=0)
    units_2w_ago: float = Field(ge=0)
    units_3w_ago: float = Field(ge=0)
    units_4w_ago: float = Field(ge=0)


class PredictRequest(BaseModel):
    products: list[ProductFeatures] = Field(min_length=1)


class Forecast(BaseModel):
    product_id: str
    predicted_units: float


class PredictResponse(BaseModel):
    model_version: str
    forecasts: list[Forecast]


@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": _model is not None, "model_load_ms": round(_model_load_ms, 2)}


@app.get("/version")
def version():
    return {"api_version": API_VERSION, "model_version": _model_version}


@app.post("/predict", response_model=PredictResponse)
def predict(request: PredictRequest):
    start = time.perf_counter()

    rows = [[getattr(p, col) for col in _feature_columns] for p in request.products]
    predictions = _model.predict(rows)

    forecasts = [
        Forecast(product_id=p.product_id, predicted_units=round(float(pred), 2))
        for p, pred in zip(request.products, predictions)
    ]
    forecasts.sort(key=lambda f: f.predicted_units, reverse=True)

    elapsed_ms = (time.perf_counter() - start) * 1000
    _inference_counter.add(len(forecasts), {"model_version": _model_version})
    _latency_histogram.record(elapsed_ms, {"model_version": _model_version})
    with _metrics_lock:
        _metrics["calls"] += 1
        _metrics["total_latency_ms"] += elapsed_ms

    return PredictResponse(model_version=_model_version, forecasts=forecasts)


@app.get("/metrics")
def metrics():
    with _metrics_lock:
        calls = _metrics["calls"]
        avg_latency_ms = _metrics["total_latency_ms"] / calls if calls else 0.0
        return {"calls": calls, "avg_latency_ms": round(avg_latency_ms, 2)}
