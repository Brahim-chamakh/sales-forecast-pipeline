# Sales Forecast Pipeline

Event-driven ML pipeline on Azure — ECE Paris capstone, *Distributed Systems and AI* (Artificial Intelligence group).

Upload a CSV of a batch of products' last-4-weeks sales into Blob Storage → the file is validated, queued,
sent to a containerised ML API → each product's predicted units sold next week is written back and shown,
ranked, on a live dashboard.

## 1. Architecture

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

Region: `<chosen-region>` — TODO: fill in after running `infra/01_foundation.sh` STEP 0 (must appear in both
the subscription's "Allowed resource deployment regions" policy **and**
`az functionapp list-flexconsumption-locations`).

## 5. Restrictions encountered (Azure for Students)

| Restriction | Solution applied |
|---|---|
| TODO | TODO |

(Fill in as you run `infra/01_foundation.sh` — see PDF section 3 for the expected list: region policy,
no Entra ID admin rights, ACR Tasks unavailable, Static Web Apps region limits, Cosmos DB portal EUAP-only
regions, Contributor cannot assign roles, etc. Record each one you actually hit, with the region/time in
`docs/time-log.md`.)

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

### Example queue message (`inference-requests`)
```json
{"blob_name": "batch-2026-11-29.csv", "etag": "0x8D...", "size": 2048, "timestamp": "2026-11-29T10:00:01Z"}
```

## 7. Deploying to Azure

1. As the subscription owner, run `infra/01_foundation.sh` in Cloud Shell (fill in `LOC` first — see
   section 4). It creates the resource group, Cosmos DB, Storage (containers, queue, static website), Log
   Analytics + App Insights, the Container Apps environment + API app, the Function App, role assignments,
   and the GitHub OIDC managed identity.
2. Add the printed `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` as GitHub repository secrets.
3. Create a GitHub `production` environment with a required reviewer (public repo — see PDF section 4.6);
   for a private repo, drop the `environment:` line in `deploy.yml` and trigger deploys via
   `workflow_dispatch` instead.
4. Deploy the Functions code once, then create the Event Grid subscription (commented out at the bottom of
   `01_foundation.sh` — it needs the `dispatcher` endpoint to exist first).
5. Edit `web/index.html`'s `API_BASE` constant to the Function App's URL, then upload it to the `$web`
   container: `az storage blob upload --account-name <ST> -c '$web' -f web/index.html -n index.html`.
6. Set up the budget ($25, alerts at 20/50/80%) in Cost Management → Budgets (portal).
7. Set up one alert (error rate or p95 latency) with an email action group.

## 8. Observability

- Application Insights (workspace-based, capped at 0.2 GB/day) connected to both the API and the Function App.
- Custom metrics: number of inferences, model latency (via `/metrics` on the API and `durationMs` on each
  Cosmos DB document).
- 3 KQL queries with screenshots: `docs/kql-queries.md`.

## 9. Costs and clean-up

See `docs/cost-report.md`. After the defence: `az group delete -n rg-projet-salesbc --yes`, then
`az group exists -n rg-projet-salesbc` (expect `false`) and `az group list -o table` (expect no leftover
`DefaultResourceGroup-*`).

## 10. Team

- **Brahim** — dataset, model, API, Functions, dashboard, CI/CD, infra script, docs (this repo).
- **Teammate** — Azure Functions refinement/testing against the live API, dashboard polish, observability
  (alert + KQL queries with screenshots), demo video editing. See the "Team split" message in project
  history for the original task breakdown.
