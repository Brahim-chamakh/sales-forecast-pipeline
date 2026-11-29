# Teammate guide – pipeline, dashboard and observability

**Project:** next-week sales forecast – event-driven ML pipeline on Azure (ECE Paris capstone)
**Repo:** https://github.com/Brahim-chamakh/sales-forecast-pipeline
**Your part:** `functions/` (dispatcher, worker, recent), `web/` (dashboard), alert + KQL queries, demo video.
**Brahim's part:** model, API, Docker, CI/CD, Azure resources, permissions, cost report.

Each step says **what to do**, **why** (brief), and the **PDF section** it covers.
🔒 = you need something from Brahim first. Everything else you can do alone, locally, for free.

---

## 0. The big picture (read once)

```
upload CSV → input/ blob ─(Event Grid)→ dispatcher ─→ queue ─→ worker ─→ ML API /predict
                                           │                    │
                                    rejected/ (bad file)        ├→ output/<file>.json
                                                                └→ Cosmos DB ─→ /api/recent ─→ dashboard
```

| Function | Trigger | Job | PDF |
|---|---|---|---|
| `dispatcher` | Event Grid (a blob was created in `input/`) | Check the file (extension, size, columns). Good → message to the queue. Bad → copy to `rejected/` with the reason. | 4.3 |
| `worker` | Queue message | Read the CSV, call the API, save the full result to `output/`, save a summary to Cosmos DB. | 4.3 |
| `recent` | HTTP GET | Return the last 20 results as JSON for the dashboard. | 4.4 |

**Key ideas you must be able to explain at the defence:**
- **Why a queue between the two functions?** *Decoupling*: if the API is slow or down, files wait in the queue instead of being lost.
- **Retries + poison queue:** a message that fails 5 times (`maxDequeueCount: 5` in `host.json`) moves to `inference-requests-poison`. It's a *dead-letter queue*: you inspect it later instead of retrying forever.
- **Idempotence:** the same message can be delivered twice. The worker uses `id = blob name + ETag` and an **upsert**, so processing twice overwrites the same record instead of creating a duplicate.

The input CSV format (the same columns the model was trained on):
```
product_id,units_1w_ago,units_2w_ago,units_3w_ago,units_4w_ago
85123A,120,95,110,88
```
Test files are ready in `docs/samples/`:

| File | Expected result |
|---|---|
| `batch-valid.csv` | Prediction in `output/` and on the dashboard |
| `batch-missing-column.csv` | Copied to `rejected/` (missing columns) |
| `notes.txt` | Copied to `rejected/` (wrong extension) |
| `batch-bad-values.csv` | Passes the dispatcher, but the worker fails on `abc` 5 times → **poison queue** |

---

## 1. Install the tools (≈ 30 min, once)

| Tool | Install | Why |
|---|---|---|
| Git + Python **3.12** | python.org / git-scm.com | Same Python version as Azure (PDF 4.3) |
| VS Code + extensions **Azure Functions**, **Azurite** | VS Code marketplace | Run the functions and a fake Azure Storage locally |
| Azure Functions Core Tools v4 | `winget install Microsoft.Azure.FunctionsCoreTools` | The `func start` command |
| Azure Storage Explorer | microsoft.com | See containers and queues (Azurite or real Azure) |

**Azurite** emulates Blob and Queue storage on your PC, so you need no Azure account and spend no money (PDF 3.1, point 2).

## 2. Get the code

```bash
git clone https://github.com/Brahim-chamakh/sales-forecast-pipeline.git
cd sales-forecast-pipeline
git checkout -b feature/pipeline
```
Work on your own branch. Your code reaches Azure only when it's merged into `main`: GitHub Actions deploys it (PDF 3.1, point 3).

## 3. Run the ML API locally

The worker needs an API to call. Run Brahim's API on your PC:
```bash
cd api
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
$env:MODEL_PATH = "..\model\model-1.0.0.joblib"
python -m uvicorn app.main:app --port 8000
```
Check http://localhost:8000/docs. You should see `/health`, `/version`, `/predict`, `/metrics`. Leave this terminal open.

## 4. Make the functions run locally

### 4.1 Settings
```bash
cd functions
copy local.settings.json.example local.settings.json
```
In `local.settings.json`, set `STORAGE_ACCOUNT_URL`, `QUEUE_ACCOUNT_URL` and `COSMOS_ACCOUNT_URL` to `""` (empty), and keep `"API_BASE_URL": "http://localhost:8000"`.
`local.settings.json` is in `.gitignore`. **Never commit it**: a secret in the repo costs −2 points.

### 4.2 Code fix 1: work with Azurite *and* Azure
In Azure we connect with the Function App's **managed identity** (no password, PDF 4.3). Azurite doesn't support that, so locally we fall back to the connection string. Replace the three helpers in `function_app.py`:

```python
from azure.storage.queue import QueueClient, TextBase64EncodePolicy

def _blob_service() -> BlobServiceClient:
    if STORAGE_ACCOUNT_URL:  # Azure: managed identity
        return BlobServiceClient(account_url=STORAGE_ACCOUNT_URL, credential=_credential)
    return BlobServiceClient.from_connection_string(os.environ["AzureWebJobsStorage"])  # Azurite


def _queue_client(name: str) -> QueueClient:
    policy = TextBase64EncodePolicy()  # the queue trigger expects Base64 messages
    if QUEUE_ACCOUNT_URL:
        return QueueClient(account_url=QUEUE_ACCOUNT_URL, queue_name=name,
                           credential=_credential, message_encode_policy=policy)
    return QueueClient.from_connection_string(os.environ["AzureWebJobsStorage"], name,
                                              message_encode_policy=policy)


def _cosmos_container():
    if not COSMOS_ACCOUNT_URL:  # local run without Cosmos DB
        return None
    client = CosmosClient(COSMOS_ACCOUNT_URL, credential=_credential)
    return client.get_database_client("pipeline").get_container_client("inferences")
```
**Why Base64?** The Functions queue trigger decodes messages as Base64 by default. The current code sends plain text, so every message would fail and go to poison. This is a real bug to fix.

### 4.3 Code fix 2: a better worker (PDF 4.3: "timeout on the HTTP call, reused HTTP client")
Create the HTTP session **once**, at module level (below `_credential = ...`):
```python
_http = requests.Session()  # reused across executions: no new TCP/TLS handshake per call
```
In `worker`, replace the `requests.post(...)` line and the end of the function:
```python
    response = _http.post(f"{API_BASE_URL}/predict", json={"products": products}, timeout=(3, 10))
    ...
    document = {
        "id": document_id,
        "fileName": blob_name,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "modelVersion": result["model_version"],
        "forecastCount": len(result["forecasts"]),
        "prediction": result["forecasts"][0] if result["forecasts"] else None,  # top product
        "forecasts": result["forecasts"][:10],  # top 10, ranked, for the dashboard
        "confidence": None,  # regression: no class probability (explain this in the README)
        "durationMs": round(duration_ms, 2),
    }
    container = _cosmos_container()
    if container is not None:
        container.upsert_item(document)  # upsert = idempotent
    logging.info("inference_done file=%s duration_ms=%.1f products=%d",
                 blob_name, duration_ms, len(products))  # used by the KQL queries
```
`timeout=(3, 10)` means 3 s to connect and 10 s to read. Without a timeout, a stuck API would block the worker indefinitely.

Also in `dispatcher`, check the size **before** downloading (cheaper):
```python
    if content_length > MAX_FILE_SIZE_BYTES:
        ...copy to rejected/ with reason "file too large"
```

### 4.4 Start everything
1. VS Code → command palette → **Azurite: Start**.
2. In Storage Explorer → *Emulator* → create the containers `input`, `output`, `rejected` and the queue `inference-requests`.
3. In the `functions` folder:
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
func start
```
You should see `dispatcher`, `worker` and `recent` listed.

## 5. Test the pipeline locally

Event Grid doesn't exist locally, so **you play its role**: upload the file, then send the event by hand.

1. Upload `docs/samples/batch-valid.csv` to `input/` with Storage Explorer.
2. Send the event (PowerShell; the dispatcher only reads `url`, `eTag`, `contentLength`):
```powershell
$body = '[{"id":"1","eventType":"Microsoft.Storage.BlobCreated","subject":"/blobServices/default/containers/input/blobs/batch-valid.csv","eventTime":"2026-12-01T10:00:00Z","dataVersion":"1","data":{"url":"http://127.0.0.1:10000/devstoreaccount1/input/batch-valid.csv","eTag":"0x1","contentLength":200}}]'
Invoke-RestMethod -Method Post -Uri "http://localhost:7071/runtime/webhooks/EventGrid?functionName=dispatcher" -Headers @{"aeg-event-type"="Notification"} -ContentType "application/json" -Body $body
```
3. ✅ Expected: a message appears in the queue, the worker picks it up, and `output/batch-valid.csv.json` appears with products ranked by `predicted_units`.
4. Repeat with `batch-missing-column.csv` and `notes.txt` → ✅ both copied to `rejected/` (check the `reason` metadata).
5. Repeat with `batch-bad-values.csv` → ✅ the worker fails 5 times, then the message is in **`inference-requests-poison`**.
   **Screenshot this**, it's needed for the video (PDF 4.3, "Done when"). Write 3 lines in the README explaining the failure scenario.

Commit and push your branch, then open a **Pull Request** to `main`. CI runs automatically (lint + tests).

## 6. Dashboard (`web/index.html`) – PDF 4.4

Goal: the **latest file's products ranked by expected units**, a **bar chart of the top 10**, and the history of the last 20 files, refreshed every 30 s.

Changes to the existing file:
- **Ranking table** (new, above the history): take `items[0].forecasts` (the newest file) and show one row per product: rank, `product_id`, `predicted_units`.
- **Chart:** labels = `items[0].forecasts.map(f => f.product_id)`, data = `predicted_units`. Title it *"Top 10 products – expected units next week"*.
- **History table:** keep the existing one (file, top product, model, duration, time).
- Keep `setInterval(refresh, 30000)`, which is the "refreshed every 30 s" requirement.

To test without Azure, temporarily make `refresh()` read a local file `mock-recent.json` (copy the shape of one Cosmos DB document from step 4.3), and open the page with VS Code's *Live Server*. Remove the mock afterwards.

---

## 7. 🔒 In Azure (after Brahim has created the resources)

**Brahim gives you:** access to the resource group `rg-projet-salesbc` (Contributor role), the Function App URL, and the storage account name.

1. Merge your PR → `deploy.yml` deploys the functions (Brahim approves the `production` environment, PDF 4.6).
2. Brahim creates the Event Grid subscription. It only works once `dispatcher` exists in Azure (PDF 6, "points of attention").
3. In `web/index.html`, set `API_BASE` to the Function App URL. Brahim uploads the page to `$web` and sets CORS to the site's URL only (PDF 4.4: "CORS restricted to the site's origin").
4. **Real end-to-end test:** upload the 4 sample files to `input/` in the portal or Storage Explorer (no manual event this time, Event Grid does it).
   ✅ valid → on the dashboard in under a minute ✅ invalid → `rejected/` ✅ bad values → poison queue. Screenshot each one.

## 8. 🔒 Observability – PDF 4.5

### 8.1 Alert (email)
Portal → Application Insights `appi-salesbc` → **Alerts → Create → Alert rule**:
- Signal: **Failed requests** (metric), Count, **greater than 3**, aggregation granularity **15 minutes**, evaluated every 15 min (costs a few cents).
- Action group: new → email notification → your email.
- Name: `alert-failed-requests`.
**Trigger it on purpose:** upload `batch-bad-values.csv` 2 times. Each one fails 5 times, which gives 10 failed executions. ✅ Screenshot the alert email (PDF 4.5: "the alert has fired at least once").

### 8.2 Three KQL queries
Application Insights → **Logs**. Paste each query, run it, take a screenshot, and save the query + screenshot in `docs/kql-queries.md`.

**1. Inferences per hour**
```kql
traces
| where message startswith "inference_done"
| summarize inferences = count() by bin(timestamp, 1h)
| render timechart
```
**2. The 5 slowest files**
```kql
traces
| where message startswith "inference_done"
| parse message with "inference_done file=" file " duration_ms=" duration_ms:double " products=" products:int
| top 5 by duration_ms desc
| project timestamp, file, duration_ms, products
```
**3. Distribution of HTTP codes / errors**
```kql
requests
| summarize count() by resultCode, success, cloud_RoleName
| order by count_ desc
```
**Why these queries?** They prove the metrics are real and not just in theory: throughput (1), performance (2), reliability (3).

---

## 9. Video (5 min max) – PDF 9 (D5)

Suggested script:
1. (45 s) Architecture diagram + the idea: "upload sales history → next-week forecast per product".
2. (60 s) A commit on `main` → GitHub Actions deploying → `GET /version` changes (Brahim).
3. (60 s) Upload `batch-valid.csv` → the dashboard updates by itself.
4. (45 s) Upload `notes.txt` → `rejected/`; `batch-bad-values.csv` → poison queue.
5. (60 s) Application Insights: the 3 KQL queries + the alert email.
6. (30 s) Costs: budget + Cost Analysis.

## 10. Time log – graded (PDF 9, D4)

After **every** session, add one line to `docs/time-log.md`:
`| 2026-12-02 | <your name> | Worker fixes + local poison test | 1.5 h | Base64 queue error, fixed |`
Log your real hours, and note every problem: these are good material for the defence.

## Your checklist

- [ ] Tools installed, repo cloned, branch `feature/pipeline`
- [ ] API running locally
- [ ] Code fixes 1 & 2 (Azurite fallback, Base64, reused session, top-10 forecasts, log line)
- [ ] Local tests: valid / rejected ×2 / poison + screenshots
- [ ] Dashboard: ranking table + top-10 chart + 30 s refresh
- [ ] PR merged → deployed
- [ ] 🔒 Azure end-to-end test + screenshots
- [ ] 🔒 Alert fired + 3 KQL queries in `docs/kql-queries.md`
- [ ] Video
- [ ] Time log up to date
- [ ] At the defence: be able to explain Brahim's part too (API, Docker, CI/CD, OIDC)
