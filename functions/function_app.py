import json
import logging
import os
from datetime import datetime, timezone

import azure.functions as func
import requests
from azure.cosmos import CosmosClient
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient
from azure.storage.queue import QueueClient

app = func.FunctionApp()

STORAGE_ACCOUNT_URL = os.environ.get("STORAGE_ACCOUNT_URL")  # e.g. https://<account>.blob.core.windows.net
QUEUE_ACCOUNT_URL = os.environ.get("QUEUE_ACCOUNT_URL")  # e.g. https://<account>.queue.core.windows.net
COSMOS_ACCOUNT_URL = os.environ.get("COSMOS_ACCOUNT_URL")  # e.g. https://<account>.documents.azure.com:443/
API_BASE_URL = os.environ.get("API_BASE_URL", "")  # ML API base URL, e.g. https://api-<team>.<region>.azurecontainerapps.io
DASHBOARD_ORIGIN = os.environ.get("DASHBOARD_ORIGIN", "*")

MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_EXTENSIONS = {".csv"}
REQUIRED_COLUMNS = {"product_id", "units_1w_ago", "units_2w_ago", "units_3w_ago", "units_4w_ago"}

_credential = DefaultAzureCredential()


def _blob_service() -> BlobServiceClient:
    return BlobServiceClient(account_url=STORAGE_ACCOUNT_URL, credential=_credential)


def _queue_client(name: str) -> QueueClient:
    return QueueClient(account_url=QUEUE_ACCOUNT_URL, queue_name=name, credential=_credential)


def _cosmos_container():
    client = CosmosClient(COSMOS_ACCOUNT_URL, credential=_credential)
    database = client.get_database_client("pipeline")
    return database.get_container_client("inferences")


def _validate_csv(blob_bytes: bytes, blob_name: str) -> tuple[bool, str, list[dict]]:
    import csv
    import io

    extension = os.path.splitext(blob_name)[1].lower()
    if extension not in ALLOWED_EXTENSIONS:
        return False, f"unsupported extension: {extension}", []

    if len(blob_bytes) > MAX_FILE_SIZE_BYTES:
        return False, f"file too large: {len(blob_bytes)} bytes", []

    try:
        text = blob_bytes.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        if not REQUIRED_COLUMNS.issubset(set(reader.fieldnames or [])):
            missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
            return False, f"missing columns: {sorted(missing)}", []
        rows = list(reader)
    except Exception as exc:  # noqa: BLE001 - any parsing failure is a rejection, not a crash
        return False, f"could not parse csv: {exc}", []

    if not rows:
        return False, "empty file", []

    return True, "", rows


@app.function_name(name="dispatcher")
@app.event_grid_trigger(arg_name="event")
def dispatcher(event: func.EventGridEvent):
    data = event.get_json()
    blob_url: str = data["url"]
    blob_name = blob_url.split("/input/", 1)[-1]
    etag = data.get("eTag", "")
    content_length = data.get("contentLength", 0)

    blob_service = _blob_service()
    source_blob = blob_service.get_blob_client(container="input", blob=blob_name)
    blob_bytes = source_blob.download_blob().readall()

    is_valid, reason, _ = _validate_csv(blob_bytes, blob_name)

    if not is_valid:
        rejected_blob = blob_service.get_blob_client(container="rejected", blob=blob_name)
        rejected_blob.upload_blob(blob_bytes, overwrite=True)
        rejected_blob.set_blob_metadata({"reason": reason})
        logging.warning("Rejected %s: %s", blob_name, reason)
        return

    message = {
        "blob_name": blob_name,
        "etag": etag,
        "size": content_length,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    _queue_client("inference-requests").send_message(json.dumps(message))
    logging.info("Queued %s for inference", blob_name)


@app.function_name(name="worker")
@app.queue_trigger(arg_name="msg", queue_name="inference-requests", connection="AzureWebJobsStorage")
def worker(msg: func.QueueMessage):
    message = json.loads(msg.get_body().decode("utf-8"))
    blob_name = message["blob_name"]
    etag = message["etag"]
    document_id = f"{blob_name}-{etag}".replace("/", "_")

    blob_service = _blob_service()
    source_blob = blob_service.get_blob_client(container="input", blob=blob_name)
    blob_bytes = source_blob.download_blob().readall()

    _, _, rows = _validate_csv(blob_bytes, blob_name)
    products = [
        {
            "product_id": row["product_id"],
            "units_1w_ago": float(row["units_1w_ago"]),
            "units_2w_ago": float(row["units_2w_ago"]),
            "units_3w_ago": float(row["units_3w_ago"]),
            "units_4w_ago": float(row["units_4w_ago"]),
        }
        for row in rows
    ]

    start = datetime.now(timezone.utc)
    response = requests.post(f"{API_BASE_URL}/predict", json={"products": products}, timeout=10)
    response.raise_for_status()
    result = response.json()
    duration_ms = (datetime.now(timezone.utc) - start).total_seconds() * 1000

    output_blob = blob_service.get_blob_client(container="output", blob=f"{blob_name}.json")
    output_blob.upload_blob(json.dumps(result), overwrite=True)

    document = {
        "id": document_id,
        "fileName": blob_name,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "modelVersion": result["model_version"],
        "forecastCount": len(result["forecasts"]),
        "topForecast": result["forecasts"][0] if result["forecasts"] else None,
        "durationMs": round(duration_ms, 2),
    }
    _cosmos_container().upsert_item(document)
    logging.info("Processed %s in %.2f ms", blob_name, duration_ms)


@app.function_name(name="recent")
@app.route(route="api/recent", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
def recent(req: func.HttpRequest) -> func.HttpResponse:
    container = _cosmos_container()
    items = list(
        container.query_items(
            query="SELECT TOP 20 * FROM c ORDER BY c.timestamp DESC",
            enable_cross_partition_query=True,
        )
    )
    return func.HttpResponse(
        json.dumps(items, default=str),
        mimetype="application/json",
        headers={"Access-Control-Allow-Origin": DASHBOARD_ORIGIN},
    )
