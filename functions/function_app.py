
import json
import logging
import os
from datetime import datetime, timezone
from functools import lru_cache
from urllib.parse import quote, unquote, urlsplit

import azure.functions as func
import requests
from azure.cosmos import CosmosClient
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient
from azure.storage.queue import QueueClient, TextBase64EncodePolicy


# ------------------------------------------------------------
# Application and configuration
# ------------------------------------------------------------

app = func.FunctionApp()

STORAGE_ACCOUNT_URL = os.environ.get("STORAGE_ACCOUNT_URL", "").strip()
QUEUE_ACCOUNT_URL = os.environ.get("QUEUE_ACCOUNT_URL", "").strip()
COSMOS_ACCOUNT_URL = os.environ.get("COSMOS_ACCOUNT_URL", "").strip()

API_BASE_URL = os.environ.get(
    "API_BASE_URL",
    "http://localhost:8000"
).rstrip("/")

DASHBOARD_ORIGIN = os.environ.get("DASHBOARD_ORIGIN", "*").strip()

MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024

ALLOWED_EXTENSIONS = {".csv"}

REQUIRED_COLUMNS = {
    "product_id",
    "units_1w_ago",
    "units_2w_ago",
    "units_3w_ago",
    "units_4w_ago",
}

_credential = DefaultAzureCredential()

# Reuse the HTTP connection pool across Function executions.
_http = requests.Session()


# ------------------------------------------------------------
# Storage helpers: managed identity in Azure, connection
# string when running locally with Azurite.
# ------------------------------------------------------------

def _storage_connection_string() -> str:
    connection_string = os.environ.get("AzureWebJobsStorage", "").strip()

    if not connection_string:
        raise RuntimeError(
            "AzureWebJobsStorage is missing. "
            "Configure the Azurite connection string locally."
        )

    return connection_string


@lru_cache(maxsize=1)
def _blob_service() -> BlobServiceClient:
    if STORAGE_ACCOUNT_URL:
        return BlobServiceClient(
            account_url=STORAGE_ACCOUNT_URL,
            credential=_credential,
        )

    return BlobServiceClient.from_connection_string(
        _storage_connection_string()
    )


@lru_cache(maxsize=10)
def _queue_client(name: str) -> QueueClient:
    # Azure Functions queue triggers expect Base64-encoded messages.
    policy = TextBase64EncodePolicy()

    if QUEUE_ACCOUNT_URL:
        return QueueClient(
            account_url=QUEUE_ACCOUNT_URL,
            queue_name=name,
            credential=_credential,
            message_encode_policy=policy,
        )

    return QueueClient.from_connection_string(
        _storage_connection_string(),
        queue_name=name,
        message_encode_policy=policy,
    )


@lru_cache(maxsize=1)
def _cosmos_container():
    if not COSMOS_ACCOUNT_URL:
        # Cosmos DB is intentionally disabled during local development.
        return None

    client = CosmosClient(
        COSMOS_ACCOUNT_URL,
        credential=_credential,
    )

    database = client.get_database_client("pipeline")

    return database.get_container_client("inferences")


# ------------------------------------------------------------
# CSV validation
# ------------------------------------------------------------

def _validate_csv(
    blob_bytes: bytes,
    blob_name: str,
) -> tuple[bool, str, list[dict]]:

    import csv
    import io

    extension = os.path.splitext(blob_name)[1].lower()

    if extension not in ALLOWED_EXTENSIONS:
        return False, f"unsupported extension: {extension}", []

    if len(blob_bytes) > MAX_FILE_SIZE_BYTES:
        return (
            False,
            f"file too large: {len(blob_bytes)} bytes",
            [],
        )

    try:
        text = blob_bytes.decode("utf-8-sig")

        reader = csv.DictReader(io.StringIO(text))

        columns = set(reader.fieldnames or [])

        if not REQUIRED_COLUMNS.issubset(columns):
            missing = REQUIRED_COLUMNS - columns

            return (
                False,
                f"missing columns: {sorted(missing)}",
                [],
            )

        rows = list(reader)

    except Exception as exc:
        return False, f"could not parse csv: {exc}", []

    if not rows:
        return False, "empty file", []

    return True, "", rows


# ------------------------------------------------------------
# Blob helpers
# ------------------------------------------------------------

def _get_blob_name(blob_url: str) -> str:
    """
    Extract the blob name following the input container
    from an Azure Blob URL or an Azurite Blob URL.
    """

    path = urlsplit(blob_url).path

    marker = "/input/"

    if marker not in path:
        raise ValueError(
            f"Blob URL does not point to the input container: {blob_url}"
        )

    blob_name = path.split(marker, 1)[1]
    blob_name = unquote(blob_name)

    if not blob_name:
        raise ValueError("The blob name is empty.")

    return blob_name


def _reject_blob(
    blob_service: BlobServiceClient,
    blob_name: str,
    reason: str,
    source_blob=None,
    blob_bytes: bytes | None = None,
) -> None:
    """
    Copy an oversized blob directly within storage, or upload
    an already-downloaded invalid file to the rejected container.
    """

    rejected_blob = blob_service.get_blob_client(
        container="rejected",
        blob=blob_name,
    )

    if source_blob is not None:
        copy_options = {}

        # Azure-to-Azure copy from a private storage account:
        # authorize access to the source with managed identity.
        if STORAGE_ACCOUNT_URL:
            token = _credential.get_token(
                "https://storage.azure.com/.default"
            ).token

            copy_options["source_authorization"] = f"Bearer {token}"

        rejected_blob.start_copy_from_url(
            source_blob.url,
            metadata={"reason": reason},
            **copy_options,
        )

    elif blob_bytes is not None:
        rejected_blob.upload_blob(
            blob_bytes,
            overwrite=True,
            metadata={"reason": reason},
        )

    else:
        raise ValueError(
            "Either source_blob or blob_bytes must be provided."
        )


# ------------------------------------------------------------
# Function 1: dispatcher
#
# Trigger: Event Grid
# Job:
#   - Read a BlobCreated event.
#   - Check the file extension and size.
#   - Check required CSV columns.
#   - Reject invalid files.
#   - Queue valid files for inference.
# ------------------------------------------------------------

@app.function_name(name="dispatcher")
@app.event_grid_trigger(arg_name="event")
def dispatcher(event: func.EventGridEvent):

    data = event.get_json()

    blob_url = data.get("url")

    if not blob_url:
        raise ValueError("Event Grid event does not contain a blob URL.")

    # Only process files uploaded to the input container.
    if "/containers/input/blobs/" not in event.subject:
        logging.info(
            "Ignoring event outside input container: %s",
            event.subject,
        )
        return

    blob_name = _get_blob_name(blob_url)

    etag = data.get("eTag", "")

    blob_service = _blob_service()

    source_blob = blob_service.get_blob_client(
        container="input",
        blob=blob_name,
    )

    # Check size before downloading the file.
    content_length = data.get("contentLength")

    if content_length is None:
        content_length = source_blob.get_blob_properties().size

    content_length = int(content_length)

    if content_length > MAX_FILE_SIZE_BYTES:

        reason = f"file too large: {content_length} bytes"

        _reject_blob(
            blob_service=blob_service,
            blob_name=blob_name,
            reason=reason,
            source_blob=source_blob,
        )

        logging.warning(
            "Rejected %s: %s",
            blob_name,
            reason,
        )

        return

    # Download only files that are within the size limit.
    blob_bytes = source_blob.download_blob().readall()

    is_valid, reason, _ = _validate_csv(
        blob_bytes,
        blob_name,
    )

    if not is_valid:

        _reject_blob(
            blob_service=blob_service,
            blob_name=blob_name,
            reason=reason,
            blob_bytes=blob_bytes,
        )

        logging.warning(
            "Rejected %s: %s",
            blob_name,
            reason,
        )

        return

    # Small queue message: the worker downloads the actual file.
    message = {
        "blob_name": blob_name,
        "etag": etag,
        "size": content_length,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    _queue_client("inference-requests").send_message(
        json.dumps(message)
    )

    logging.info(
        "Queued %s for inference",
        blob_name,
    )


# ------------------------------------------------------------
# Function 2: worker
#
# Trigger: Storage Queue
# Job:
#   - Download the CSV.
#   - Convert its rows into API input.
#   - Call the ML API.
#   - Save the full prediction JSON in output/.
#   - Save the summary in Cosmos DB.
#
# A failure raises an exception so Azure Functions can retry
# the queue message and eventually move it to the poison queue.
# ------------------------------------------------------------

@app.function_name(name="worker")
@app.queue_trigger(
    arg_name="msg",
    queue_name="inference-requests",
    connection="AzureWebJobsStorage",
)
def worker(msg: func.QueueMessage):

    message = json.loads(
        msg.get_body().decode("utf-8")
    )

    blob_name = message["blob_name"]
    etag = message.get("etag", "")

    # Deterministic Cosmos DB ID: the same blob and ETag
    # produce the same ID, allowing an idempotent upsert.
    document_id = quote(
        f"{blob_name}-{etag}",
        safe="-_.",
    )

    blob_service = _blob_service()

    source_blob = blob_service.get_blob_client(
        container="input",
        blob=blob_name,
    )

    blob_bytes = source_blob.download_blob().readall()

    is_valid, reason, rows = _validate_csv(
        blob_bytes,
        blob_name,
    )

    if not is_valid:
        raise ValueError(
            f"Worker received an invalid CSV: {reason}"
        )

    # Convert CSV values into the ML API input format.
    # Invalid numeric values intentionally raise an exception:
    # this allows the poison-queue test to work as specified.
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

    if not API_BASE_URL:
        raise RuntimeError("API_BASE_URL is not configured.")

    # Call the ML API with a connection timeout of 3 seconds
    # and a response timeout of 10 seconds.
    start = datetime.now(timezone.utc)

    response = _http.post(
        f"{API_BASE_URL}/predict",
        json={"products": products},
        timeout=(3, 10),
    )

    response.raise_for_status()

    result = response.json()

    duration_ms = (
        datetime.now(timezone.utc) - start
    ).total_seconds() * 1000

    if not isinstance(result, dict):
        raise ValueError("ML API returned an invalid JSON response.")

    if "model_version" not in result:
        raise ValueError("ML API response is missing model_version.")

    forecasts = result.get("forecasts")

    if not isinstance(forecasts, list):
        raise ValueError("ML API response is missing the forecasts list.")

    # Save the complete inference result in Blob Storage.
    output_blob = blob_service.get_blob_client(
        container="output",
        blob=f"{blob_name}.json",
    )

    output_blob.upload_blob(
        json.dumps(result),
        overwrite=True,
    )

    # Save the latest-file summary for the dashboard.
    # Regression forecasts do not have classification probabilities,
    # so confidence is intentionally None.
    document = {
        "id": document_id,
        "fileName": blob_name,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "modelVersion": result["model_version"],
        "forecastCount": len(forecasts),
        "prediction": forecasts[0] if forecasts else None,
        "forecasts": forecasts[:10],
        "confidence": None,
        "durationMs": round(duration_ms, 2),
    }

    # Cosmos DB is optional locally, but used in Azure.
    container = _cosmos_container()

    if container is not None:
        container.upsert_item(document)

        logging.info(
            "Saved inference summary to Cosmos DB"
        )
    else:
        logging.info(
            "Cosmos DB disabled locally; skipping database insertion"
        )

    # This exact log format is used by the teammate guide's KQL queries.
    logging.info(
        "inference_done file=%s duration_ms=%.1f products=%d",
        blob_name,
        duration_ms,
        len(products),
    )


# ------------------------------------------------------------
# Function 3: recent
#
# Trigger: HTTP GET /api/recent
# Job:
#   - Return the latest 20 inference summaries.
#   - Supply the data used by the dashboard.
# ------------------------------------------------------------

@app.function_name(name="recent")
@app.route(
    route="recent",
    methods=["GET", "OPTIONS"],
    auth_level=func.AuthLevel.ANONYMOUS,
)
def recent(req: func.HttpRequest) -> func.HttpResponse:

    cors_headers = {
        "Access-Control-Allow-Origin": DASHBOARD_ORIGIN,
        "Access-Control-Allow-Methods": "GET, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
    }

    # Handle browser CORS preflight requests.
    if req.method == "OPTIONS":
        return func.HttpResponse(
            status_code=204,
            headers=cors_headers,
        )

    container = _cosmos_container()

    # Local development: Cosmos DB is disabled.
    if container is None:
        return func.HttpResponse(
            json.dumps([]),
            status_code=200,
            mimetype="application/json",
            headers=cors_headers,
        )

    items = list(
        container.query_items(
            query=(
                "SELECT TOP 20 * FROM c "
                "ORDER BY c.timestamp DESC"
            ),
            enable_cross_partition_query=True,
        )
    )

    return func.HttpResponse(
        json.dumps(items, default=str),
        status_code=200,
        mimetype="application/json",
        headers=cors_headers,
    )
