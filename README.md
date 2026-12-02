# Sales Forecast Pipeline

Event-driven ML pipeline on Azure — ECE Paris capstone, *Distributed Systems and AI* (Artificial Intelligence group).

Upload a CSV of a batch of products' last-4-weeks sales into Blob Storage → the file is validated, queued,
sent to a containerised ML API → each product's predicted units sold next week is written back and shown,
ranked, on a live dashboard.

## 1. Architecture

![Architecture](docs/architecture.png)

*Source of the diagram: `docs/architecture.html` (open in a browser to edit/re-export).* Text version:

```
Blob Storage          Event Grid        Storage Queue        Function         ML API (Container Apps)
  input/        -->   + dispatcher -->  inference-requests -->  worker   -->   HTTPS /predict
                       Function          (+ poison queue)      Function            |
                                                                   |               v
                                                                   v          Blob output/
                                                              Cosmos DB  <--------+
                                                              (pipeline.inferences)
                                                                   |
                                                                   v
                                                        HTTP Function /api/recent
                                                                   |
                                                                   v
                                                   Dashboard ($web static site + Chart.js)
```

Cross-cutting: Application Insights (OpenTelemetry) on both the API and the Function App, GitHub Actions
CI/CD with OIDC login (no Azure secret in GitHub), a $25 budget with alerts at 20/50/80%.

## 2. Repository structure

```
model/      training notebook (train.ipynb), requirements.txt, versioned model (model-1.0.0.joblib)
api/        FastAPI ML service, tests, multi-stage Dockerfile
functions/  Azure Functions v2 app: dispatcher, worker, recent (function_app.py)
web/        static dashboard (index.html + Chart.js)
infra/      commented az CLI script to create the Azure foundation
docs/       time log, cost report, KQL queries, screenshots
.github/    ci.yml (lint + test + build/push image), deploy.yml (OIDC deploy)
```

## 3. Dataset and model

- **Dataset:** [UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail) (541,909 transactions,
  Dec 2010–Dec 2011, UK online retailer), licence CC BY 4.0.
- **Task:** regression — predict a product's units sold next week from its last 4 weeks of sales.
- **Prep (`model/train.ipynb`):** drop cancellations (`InvoiceNo` starting with `C`), returns/free items
  (`Quantity`/`UnitPrice` ≤ 0), aggregate into Monday–Sunday weekly units per product (52 complete weeks),
  build 4 lag features (`units_1w_ago`…`units_4w_ago`), time-based split (last 8 weeks = test set).
- **Model:** `HistGradientBoostingRegressor` (scikit-learn, Poisson loss), fixed `random_state=42`.
- **Metrics on the test set** (22,208 rows), vs. the naive "repeat last week" baseline:

  | Model | MAE | RMSE |
  |---|---|---|
  | Baseline — repeat last week | 41.85 | 176.85 |
  | Gradient boosting | **35.87** | **142.07** |

  14% lower MAE, 20% lower RMSE than the baseline.
- **Export:** `model/model-1.0.0.joblib` (0.19 MB, well under the 100 MB limit), CPU inference ≈ 5 ms for
  100 rows — well under the 1 s requirement.

## 4. Region choice

**Region: `switzerlandnorth`** (all resources).

- The Azure for Students subscription only allows 5 regions (policy "Allowed resource deployment regions"):
  `austriaeast`, `spaincentral`, `polandcentral`, `norwayeast`, `switzerlandnorth`.
- All 5 also appear in `az functionapp list-flexconsumption-locations`.
- We chose `switzerlandnorth`: closest mature region to Paris (latency), and every service we need is available there.
  Cosmos DB was created first (PDF §3.2) and its Free Tier was accepted on the first try, which validated the region.
- Backup region if a service had been refused: `norwayeast`.

## 5. Restrictions encountered (Azure for Students)

| # | Restriction / error | What we saw | Solution applied |
|---|---|---|---|
| 1 | Region policy | Only 5 allowed regions | Picked `switzerlandnorth`, present in both the policy list and the Flex Consumption list (§4) |
| 2 | Function App creation | `Cannot change the site func-salesbc to the App Service Plan … due to hosting constraints` | The app already existed from an earlier run; reused it instead of re-creating it |
| 3 | Container Apps environment in **Express** mode | Image pull failed (`Authentication failed when pulling container image`) even for a public GHCR image; `ExpressRevisionSuffixNotSupported` | Deleted the Express environment (subscription quota = 1 environment) and re-created a standard `ConsumptionOnly` environment linked to `log-salesbc` |
| 4 | GHCR package not linked to the repo | CI push denied: `permission_denied: write_package` | Package settings → Manage Actions access → repo with **Write**; package made **public** so Container Apps pulls it without credentials |
| 5 | OIDC subject format | `AADSTS700213: No matching federated identity record` – GitHub now sends `repo:Brahim-chamakh@169317347/sales-forecast-pipeline@1476599966:environment:production` | Added a second federated credential with that exact subject (the classic `repo:owner/repo:environment:production` one is kept) |
| 6 | No Entra ID admin rights | Cannot create a service principal | GitHub deploys with a **user-assigned managed identity + federated credential**, Contributor on the resource group only |
| 7 | Contributor cannot assign roles | Role assignments must be made by the owner | Brahim (subscription owner) assigned the Function App identity: Storage Blob Data Owner, Storage Queue Data Contributor, Cosmos DB Built-in Data Contributor |
| 8 | Teammate access to data | Contributor on the RG was not enough to use the containers/queues in the portal | Added Storage Blob Data Contributor + Storage Queue Data Reader for Mohaned on the storage account |
| 9 | Static Web Apps region limits | – | Dashboard hosted as a Blob Storage static website (`$web`), as recommended by the PDF |
| 10 | ACR Tasks unavailable / ACR cost | – | Image built in GitHub Actions and published to GHCR (free) |
| 11 | Cloud Shell cannot query App Insights directly | `Audience https://api.applicationinsights.io is not a supported MSI token audience` | Queried the Log Analytics workspace `log-salesbc` instead (same data, `App*` tables) |

## 6. Running locally

### API
```powershell
cd api
pip install -r requirements-dev.txt
pytest
uvicorn app.main:app --reload
```

### Example `/predict` call
```powershell
curl -X POST http://localhost:8000/predict -H "Content-Type: application/json" -d "{\"products\": [{\"product_id\": \"85123A\", \"units_1w_ago\": 120, \"units_2w_ago\": 95, \"units_3w_ago\": 110, \"units_4w_ago\": 88}]}"
```
Response:
```json
{"model_version": "1.0.0", "forecasts": [{"product_id": "85123A", "predicted_units": 104.3}]}
```

### Functions (Azurite emulator, no Azure account needed)
```powershell
cd functions
copy local.settings.json.example local.settings.json
pip install -r requirements.txt
func start
```

### Example Event Grid event (BlobCreated on input/)
```json
{
  "id": "example-event-id",
  "eventType": "Microsoft.Storage.BlobCreated",
  "subject": "/blobServices/default/containers/input/blobs/batch-2026-11-29.csv",
  "eventTime": "2026-11-29T10:00:00Z",
  "data": {
    "api": "PutBlob",
    "url": "https://<account>.blob.core.windows.net/input/batch-2026-11-29.csv",
    "eTag": "0x8D...",
    "contentLength": 2048
  }
}
```

The dispatcher only reads `subject` (must contain `/containers/input/blobs/`), `data.url` (to get the blob name),
`data.eTag` (passed on for idempotence) and `data.contentLength` (size check before downloading).

<!-- TODO Mohaned: replace both examples with a real event / message copied from the dispatcher logs or Storage Explorer -->

### Example queue message (`inference-requests`)
```json
{"blob_name": "batch-2026-11-29.csv", "etag": "0x8D...", "size": 2048, "timestamp": "2026-11-29T10:00:01Z"}
```
The message is small on purpose: it only points to the file, and the worker downloads the CSV itself.
It is sent Base64-encoded (`TextBase64EncodePolicy`), because the Functions queue trigger decodes Base64 by default:
without it every message failed and ended in the poison queue.

### What happens to each test file (`docs/samples/`)

| File | Where it ends | Why |
|---|---|---|
| `batch-valid.csv` | `output/batch-valid.csv.json` + Cosmos DB + dashboard | All 5 columns, numeric values |
| `batch-missing-column.csv` | `rejected/` (metadata `reason = missing columns: ['units_3w_ago', 'units_4w_ago']`) | Dispatcher column check |
| `notes.txt` | `rejected/` (metadata `reason = unsupported extension: .txt`) | Dispatcher extension check |
| `batch-bad-values.csv` | `inference-requests-poison` | See failure scenario below |

### Failure scenario (retries + poison queue)

`batch-bad-values.csv` has the right columns, so the dispatcher accepts it and queues it, but `units_1w_ago` contains `abc`:
the worker's `float("abc")` raises an exception, the message becomes visible again after 30 s and is retried, and after
5 failed attempts (`maxDequeueCount: 5` in `host.json`) Azure Functions moves it to `inference-requests-poison`, where it can be
inspected without blocking the other files. Each failed attempt is a failed request in Application Insights, which is what
made `alert-failed-requests` fire.

Duplicates: the Cosmos DB document id is `blob name + ETag` and is written with `upsert_item`, so a retried or re-delivered message
overwrites the same document instead of creating a second one; `output/` is also overwritten (`overwrite=True`).

## 7. Deploying to Azure

Live endpoints:

| Component | URL |
|---|---|
| ML API (Container Apps) | https://api-salesbc.blackwave-d05c95dd.switzerlandnorth.azurecontainerapps.io (`/health`, `/version`, `/predict`, `/metrics`) |
| Function App | https://func-salesbc.azurewebsites.net (`/api/recent`) |
| Dashboard | https://stsalesbcpipe.z1.web.core.windows.net/ |

Steps (subscription owner, Azure Cloud Shell – Bash):

1. **Foundation** – `infra/01_foundation.sh` (set `LOC=switzerlandnorth`): resource group (tags `projet=dscc`, `equipe=salesbc`),
   Cosmos DB Free Tier first, storage (containers `input/ output/ rejected/ models/`, queue `inference-requests`, static website),
   Log Analytics capped at 0.2 GB/day + Application Insights.
2. **Budget** – Cost Management → Budgets on `rg-projet-salesbc`: €25 (≈ $27; alerts at 20/50/80 % keep us under $25).
3. **Container Apps** – one `ConsumptionOnly` environment `cae-salesbc` (logs → `log-salesbc`), app `api-salesbc` from
   `ghcr.io/brahim-chamakh/sales-forecast-pipeline/api`, 0.25 vCPU / 0.5 GiB, 0–2 replicas, external ingress on port 8000,
   liveness + readiness probes on `/health`, `APPLICATIONINSIGHTS_CONNECTION_STRING` stored as a Container Apps secret,
   `OTEL_SERVICE_NAME=api-salesbc`. Scales to 0 replicas when idle (no cost between uploads):

   ![Scale to zero](docs/screenshots/scale-to-zero.png)
4. **Function App** – `func-salesbc`, Flex Consumption, Python 3.12, 512 MB; system-assigned identity with Storage Blob Data Owner,
   Storage Queue Data Contributor and Cosmos DB Built-in Data Contributor; app settings `STORAGE_ACCOUNT_URL`, `QUEUE_ACCOUNT_URL`,
   `COSMOS_ACCOUNT_URL`, `API_BASE_URL`, `DASHBOARD_ORIGIN`; CORS restricted to the dashboard origin.
5. **GitHub OIDC** – user-assigned identity `id-github-salesbc`, Contributor on the resource group only, federated credentials for the
   `production` environment; GitHub secrets `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` (identifiers, no password);
   GitHub environment `production` with a **required reviewer** (Brahim).
6. **CI/CD** – `ci.yml` (every push/PR): ruff, pytest, image build + push to GHCR tagged `1.0.0`, commit SHA, `latest`.
   `deploy.yml` runs **after CI succeeds on main**, waits for approval, logs in with OIDC, updates the Container App to the commit's image
   and deploys `functions/` to the Flex Consumption app.
7. **Event Grid** – subscription `blob-to-dispatcher` on the storage account, `Microsoft.Storage.BlobCreated`, subject filter
   `/blobServices/default/containers/input/`, endpoint = `dispatcher` function (created after the first deployment).
8. **Dashboard** – `web/index.html` uploaded to the `$web` container; it calls `/api/recent` every 30 s.

Example call:

```bash
curl -X POST https://api-salesbc.blackwave-d05c95dd.switzerlandnorth.azurecontainerapps.io/predict \
  -H "Content-Type: application/json" \
  -d '{"products":[{"product_id":"85123A","units_1w_ago":120,"units_2w_ago":95,"units_3w_ago":110,"units_4w_ago":88}]}'
# {"model_version":"1.0.0","forecasts":[{"product_id":"85123A","predicted_units":154.28}]}
```

## 8. Observability

- One Log Analytics workspace `log-salesbc` (daily cap 0.2 GB) and one workspace-based Application Insights `appi-salesbc`,
  connected to the Function App and to the API (Azure Monitor OpenTelemetry distro).
- **Custom metrics (API, OpenTelemetry):** `inferences` (counter, number of product forecasts returned) and
  `model_latency_ms` (histogram, latency of each `/predict` call), visible in `customMetrics` with `cloud_RoleName = "api-salesbc"`.
  The worker also logs `inference_done file=… duration_ms=… products=…` for each processed file.
- **Alert:** metric alert `alert-failed-requests` (failed requests > 3 over 15 min) → email action group.
  It fired 3 times on 30 Nov 2026 when we uploaded `batch-bad-values.csv` (poison-queue scenario).
- **3 KQL queries** (full text and explanations in `docs/kql-queries.md`), run in `appi-salesbc` → Logs:

  1. **Predictions per hour** – counts the worker's `inference_done` log lines per hour (throughput).
     ```kusto
     traces
     | where message startswith "inference_done"
     | summarize inferences = count() by bin(timestamp, 1h)
     | render timechart
     ```
     ![KQL 1 – predictions per hour](docs/screenshots/kql-1.png)

  2. **5 slowest files** – parses `duration_ms` out of the same log line (performance).
     ```kusto
     traces
     | where message startswith "inference_done"
     | parse message with "inference_done file=" file " duration_ms=" duration_ms:double " products=" products:int
     | top 5 by duration_ms desc
     | project timestamp, file, duration_ms, products
     ```
     ![KQL 2 – slowest files](docs/screenshots/kql-2.png)

  3. **Successes vs errors** – requests per component, HTTP code and success flag (reliability); the failures on
     `func-salesbc` are the worker's 5 attempts on `batch-bad-values.csv`.
     ```kusto
     requests
     | summarize total = count() by cloud_RoleName, resultCode, success
     | order by total desc
     ```
     ![KQL 3 – successes and errors](docs/screenshots/kql-3.png)

## 9. Costs and clean-up

See `docs/cost-report.md`. €25 budget on `rg-projet-salesbc` with alerts at 20/50/80 %:

![Budget](screenshots/budget.png)
![Budget details](screenshots/budget-details.png)

After the defence: `az group delete -n rg-projet-salesbc --yes`, then
`az group exists -n rg-projet-salesbc` (expect `false`) and `az group list -o table` (expect no leftover
`DefaultResourceGroup-*`).

## 10. Team

| Member | Part |
|---|---|
| **Brahim Chamakh** | Dataset + model, FastAPI + tests + Docker, CI/CD (GHCR, OIDC, production approval), Azure foundation, Container Apps, Function App identity/settings, Event Grid, cost report |
| **Mohaned Haddad** | Functions (dispatcher, worker, recent), dashboard, local + Azure pipeline tests (valid / rejected / poison), alert + action group, KQL queries, video |

Time spent per session: `docs/time-log.md`.
