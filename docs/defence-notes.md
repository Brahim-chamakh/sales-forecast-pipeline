# Defence notes

Capstone "Event-driven ML pipeline on Azure" — oral defence prep (PDF D6: 10 min talk + 5 min questions,
each member must be able to answer a question on the other's part).

## 1. Talk plan (10 minutes, ~1 slide per topic)

| # | Topic | Speaker | Content |
|---|---|---|---|
| 1 | Idea | Brahim | Shop uploads a CSV of last-4-weeks sales → pipeline predicts next week's units per product, shown on a dashboard |
| 2 | Architecture | Brahim | Walk `docs/architecture.png`: Blob `input/` → Event Grid → dispatcher Function → queue → worker Function → ML API (Container Apps) → Blob `output/` + Cosmos DB → `recent` Function → dashboard |
| 3 | Model | Brahim | UCI Online Retail, weekly units + 4 lag features, time-based split, `HistGradientBoostingRegressor` (Poisson loss), MAE 35.87 vs 41.85 baseline (−14 %) |
| 4 | API / Docker | Brahim | FastAPI, multi-stage Dockerfile, deployed on Container Apps (0.25 vCPU/0.5 Gi, 0–2 replicas), `/health` + `/predict` + `/version` |
| 5 | Pipeline reliability | Mohaned | Dispatcher validation (extension/size/columns) → `rejected/` with reason; worker idempotence (blob name + ETag, upsert); 5 retries → poison queue |
| 6 | Observability | Mohaned | App Insights on both API and Functions, 2 custom metrics, 3 KQL queries, `alert-failed-requests` (fired on the poison-queue scenario) |
| 7 | CI/CD + security | Brahim | `ci.yml` (ruff + pytest + build/push to GHCR), `deploy.yml` (OIDC, no secret, required reviewer on `production`) |
| 8 | Azure for Students restrictions | Brahim | Region policy (5 regions → `switzerlandnorth`), Express Container Apps failure, OIDC subject format, no Entra admin rights → managed identity |
| 9 | Costs | Brahim | €25 budget, 20/50/80 % alerts, scale-to-zero, Cosmos/Functions/Container Apps free tiers |
| 10 | Demo | Both | Play `demo/demo-video.mp4` |

## 2. Likely questions with short answers

### Architecture / pipeline design
- **Why a queue between dispatcher and worker (decoupling)?** So a slow or failing worker never blocks file
  validation, and messages can be retried independently without re-touching the blob.
- **What is idempotence and how does the worker achieve it?** Processing the same message twice must give the
  same result. The worker's Cosmos document id is `blob name + ETag`, written with `upsert_item`, and
  `output/<file>.json` is written with `overwrite=True` — so a retried or re-delivered message overwrites the
  same record instead of creating a duplicate.
- **What happens after 5 failed attempts?** `host.json` sets `maxDequeueCount: 5`; after that Azure Functions
  moves the message to `inference-requests-poison` automatically, so it can be inspected without blocking other files.
- **Why Flex Consumption for the Function App?** Pay-per-execution with fast cold start and no idle cost, which
  fits a capstone with occasional file uploads rather than constant traffic.
- **Why scale Container Apps to zero?** The ML API is only called when a file is queued; 0 replicas when idle
  means no compute cost between demos/uploads (see `docs/screenshots/scale-to-zero.png`).

### Model
- **Why a time-based split, not random?** Forecasting is sequential — a random split would leak future weeks
  into training and overstate accuracy. The test set is the last 8 weeks (97,648 train / 22,208 test rows).
- **Why Poisson loss?** The target (units sold) is a non-negative count-like variable; Poisson loss fits that
  distribution better than squared error and never predicts negative sales.
- **Why MAE and RMSE together?** MAE gives the typical per-product error in actual units (easy to explain to a
  shop owner); RMSE penalizes large misses more, which matters for restocking decisions.

### CI/CD and security
- **Why OIDC instead of a secret?** No long-lived Azure credential is stored in GitHub; GitHub proves its
  identity to Entra ID per run via a short-lived federated token, removing a credential that could leak.
- **What does least privilege mean here?** The GitHub identity (`id-github-salesbc`) only has Contributor on
  the resource group `rg-projet-salesbc`, nothing subscription-wide; the Function App's managed identity only
  has the specific data-plane roles it needs (Storage Blob/Queue, Cosmos DB Contributor), not Owner.
- **Why a required reviewer on `production`?** So no deploy reaches the live API/Function App without a human
  (Brahim) clicking Approve — matches the ground rule that only Brahim approves production deploys.

### Observability
- **How does the alert work?** `alert-failed-requests` fires when failed requests exceed 3 over 15 minutes
  (Application Insights metric alert) → `ag-email-notifications` action group sends an email. It fired 3 times
  on 30 Nov 2026 while testing `batch-bad-values.csv` (the poison-queue scenario).
- **What do the 3 KQL queries show?** (1) predictions per hour — throughput; (2) 5 slowest files — performance;
  (3) successes vs errors per component — reliability, and explains why `func-salesbc` shows failures (the
  worker's 5 retries on the bad-values file). Full queries in `docs/kql-queries.md`.

### Azure for Students / troubleshooting
- **What failed on the student subscription and how was it fixed?** See `README.md` §5 for the full table —
  highlights: Container Apps Express mode couldn't pull even a public image (recreated as `ConsumptionOnly`),
  GitHub's new OIDC subject format needed a second federated credential (`AADSTS700213`), and no Entra admin
  rights meant using a user-assigned managed identity instead of a service principal.

### Costs
- **What does it cost and how is it cleaned up?** See `docs/cost-report.md` for the estimate/actual; budget
  alerts at 20/50/80 % of €25. Clean-up (`infra/99_cleanup.sh`) deletes the resource group within 48 h of the
  defence — not run yet.

## 3. Cross-briefing: who must answer what about the other's part

- **Brahim must be able to answer** (Mohaned's part): dispatcher validation rules and rejection reasons;
  idempotence mechanism (ETag + upsert); poison-queue trigger (`maxDequeueCount`); dashboard refresh mechanism
  (30 s polling of `/api/recent`) and what it renders; how the 3 KQL queries were built and what each shows;
  how the alert was configured and verified.
- **Mohaned must be able to answer** (Brahim's part): why `switzerlandnorth` and the region restriction;
  the model's features/split/metric choices and why Poisson loss; why OIDC over a secret and what least
  privilege means for the GitHub identity; why Container Apps + Flex Consumption over alternatives; the
  budget/cost structure and clean-up plan.
