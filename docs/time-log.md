# Time log

Capstone "Event-driven ML pipeline on Azure" - one line per work session (PDF section 9, D4).

| Date | Member | Task | Duration | Blocker |
|------|--------|------|----------|---------|
| 2026-11-29 | Brahim | Read the brief, chose the use case (next-week sales forecast) and the dataset (UCI Online Retail, CC BY 4.0) | 0.5 h | - |
| 2026-11-29 | Brahim | Data prep + model training in notebook (weekly units per product, 4 lag features, time-based split), baseline comparison: MAE 35.87 vs 41.85 | 1 h | - |
| 2026-11-29 | Brahim | GitHub repo, project structure, CI/CD fixes (lowercase GHCR image, version + SHA tags, resource names), project plan + teammate guide | 1.5 h | Local .git folder deleted by mistake -> reconnected to GitHub with git fetch + reset |
| 2026-11-29 | Brahim | API tests in a clean conda env (6 passed), ruff import fix | 0.5 h | Shared user site-packages (langsmith plugin) broke pytest -> fixed with PYTHONNOUSERSITE=1 |
| 2026-11-30 | Brahim | Docker multi-stage image build + local run, /health and /predict tested | 0.5 h | Port 8000 already used by another local project -> ran on 8001 |
| 2026-11-30 | Brahim | Azure foundation in switzerlandnorth: resource group + tags, Cosmos DB Free Tier, storage (containers, queue, static website), Log Analytics capped 0.2 GB/day + App Insights, EUR 25 budget with 20/50/80 % alerts | 0.75 h | - |
| 2026-11-30 | Brahim | CI fixes (ci.yml indentation, MODEL_PATH for tests, GHCR package access + public), API deployment on Container Apps with /health probes | 1.5 h | GHCR push denied (package not linked to repo); Express Container Apps environment could not pull the image -> recreated a standard ConsumptionOnly environment |
| 2026-11-30 | Brahim | Function App identity + roles + settings, Mohaned's access, GitHub OIDC identity + secrets + production approval, PR #1 review/merge, first automatic deploy, Event Grid, dashboard on $web | 1 h | AADSTS700213 (new GitHub OIDC subject format) -> added a matching federated credential; Contributor alone not enough for Mohaned to use storage -> added data roles |
| 2026-12-01 | Brahim | Checks of the pipeline and telemetry (custom metrics, OTEL_SERVICE_NAME), README completed (region, restrictions, deployment, observability), working KQL queries, version 1.0.1 deployed to prove CI/CD | 1 h | Cloud Shell cannot query App Insights directly -> queried the Log Analytics workspace |
| 2026-12-02 | Brahim | Clean-up of duplicate alert + action group, pending deploys approved/rejected, scale-to-zero screenshot | 0.25 h | - |
| 2026-11-30 | Mohaned | Local setup (Python 3.12, Functions Core Tools, Azurite), functions dispatcher / worker / recent (Base64 queue messages, reused HTTP session + timeout, idempotent upsert, top-10 forecasts), local tests | _ h | |
| 2026-11-30 | Mohaned | Dashboard: ranked product table + top-10 Chart.js chart, 30 s refresh, tested with mock data | _ h | |
| 2026-11-30 | Mohaned | Azure end-to-end tests (valid -> output, missing column + .txt -> rejected, bad values -> poison queue), action group + alert, alert fired | _ h | |
| 2026-12-01 | Mohaned | 3 KQL queries + screenshots, README pipeline sections, architecture diagram | _ h | First screenshots taken in App Insights Agent mode -> redone in the Logs query editor |

## Totals

| Member | Total |
|--------|-------|
| Brahim | 8.5 h |
| Mohaned | 4 h (split across his lines above) |
