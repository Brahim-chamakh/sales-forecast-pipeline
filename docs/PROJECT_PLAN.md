# Project plan – Next-week sales forecast on Azure

**Team:** Brahim (subscription owner: model, API, CI/CD, Azure) · Mohaned (pipeline functions, dashboard, observability)
**Repo:** https://github.com/Brahim-chamakh/sales-forecast-pipeline
**Detailed instructions for Mohaned:** `docs/TEAMMATE_GUIDE.md`

---

## Part 1 – What the professor wants

### The project in one sentence
When a CSV of sales is dropped into Azure Storage, it is **automatically** validated, queued, sent to a containerised ML API, stored, and shown on a dashboard. Everything is monitored, deployed from GitHub without secrets, and costs only a few dollars.

**Our version:** upload the last 4 weeks of sales for a batch of products → the model predicts **how many units of each product will sell next week** → products are ranked on a live dashboard.

### The architecture we must build (PDF §2)
```
CSV → Blob input/ ─(Event Grid)→ dispatcher ─→ Storage Queue (5 retries → poison) ─→ worker ─→ ML API (Container Apps)
                        │                                                              │
                  rejected/ (bad file)                                       output/ + Cosmos DB ─→ /api/recent ─→ dashboard ($web)
Cross-cutting: Application Insights · GitHub Actions (OIDC) · managed identity · budget & alerts
```

### Rules and limits
- **Time:** 12 h per student, over 15 days. Log real hours in the time log.
- **Budget:** $25 maximum, on Brahim's Azure for Students credit (realistic: under $5).
- **Model:** lightweight, inference under 1 s on CPU. No VM, no GPU, no Kubernetes.
- **Security:** no password, key or connection string in the repo.

### Deliverables (PDF §9)
| # | Deliverable | Who |
|---|---|---|
| D1 | Public GitHub repo: `model/ api/ functions/ web/ .github/workflows/ infra/ docs/` | Both |
| D2 | README: diagram, region choice, dataset + metrics, deployment steps, curl example, example event + queue message, 3 KQL queries with screenshots, table of student-account restrictions | Both |
| D3 | Cost report (1 page): estimate, actual cost on D15, gap, proof of deletion | Brahim |
| D4 | Time log: one line per work session, total per member | Both |
| D5 | Video, 5 min max: CI/CD deploy, valid + invalid upload, dashboard, App Insights + alert | Mohaned (edit), both (record) |
| D6 | Oral defence, 10 min + 5 min questions. **Each member presents their part and answers a question about the other's part** | Both |

### Marking scheme (PDF §10) – out of 20, + 3 bonus
| Points | Criterion | Main owner |
|---|---|---|
| 4 | ML model + containerised API (metrics, version, 4 endpoints, tests, multi-stage image, scale to zero) | Brahim |
| 4 | Event-driven pipeline (filtered Event Grid, validation/rejection, queue + retries + poison, idempotent worker) | Mohaned |
| 2 | Persistence + dashboard (Cosmos DB, /api/recent, automatic refresh) | Mohaned |
| 3 | Observability (OpenTelemetry, 2 metrics, 1 alert fired, 3 KQL queries) | Mohaned (+ Brahim for API metrics) |
| 3 | CI/CD + security (green CI, OIDC deploy with managed identity, no secrets, least privilege) | Brahim |
| 2 | Costs + student-account compliance (region justified, budget + alerts, cost report, deletion proven) | Brahim |
| 2 | Documentation, demo, defence | Both |

**Penalties:** secret in the repo **−2** · going over $25 **−2** · resources still running 48 h after the defence **−1**.

---

## Part 2 – The plan, step by step

**How to read it:** each step has an **owner**, what it **depends on** (steps that must be finished first), a short explanation, and the PDF section it covers.
✅ = done · 🔁 = can be done at the same time as the other person's steps

### Order of work (who hands over to whom)

| Phase | Brahim | Mohaned |
|---|---|---|
| 0 – Model & repo | **1 → 6** ✅ (6 in progress) | – |
| 1 – Local work (in parallel 🔁) | **13 → 16** | **7 → 12** (starts after 6) |
| 2 – Azure | **17 → 27** (24 needs Mohaned's 12) | waits, or polishes the dashboard |
| 3 – Test & observe | – | **28 → 30** (after 26, 27) |
| 4 – Deliverables | **31, 37, 39** | **32, 33, 34** |
| Together | **35, 36, 38** | **35, 36, 38** |

In short: **Brahim 1–6 → Mohaned 7–12 (meanwhile Brahim 13–23) → Brahim 24–27 → Mohaned 28–30 → both 31–38 → Brahim 39.**

---

### Phase 0 – Model and repository

1. **[Brahim] ✅ Choose the dataset and the task.** Depends on: –
   UCI Online Retail (541,909 transactions, licence CC BY 4.0). Task: regression, predicting next week's units per product. *(PDF §1, §4.1)*

2. **[Brahim] ✅ Prepare the data and train the model.** Depends on: 1
   - Clean (remove cancellations and returns), aggregate into weekly units per product, and build 4 features: sales 1, 2, 3 and 4 weeks ago.
   - Time-based split: the last 8 weeks are the test set, so the model never sees the future.
   - Gradient boosting (Poisson loss). **MAE 35.87 vs 41.85** for the "repeat last week" baseline. *(PDF §4.1: 2 metrics vs a naive baseline)*

3. **[Brahim] ✅ Export the versioned model.** Depends on: 2
   `model-1.0.0.joblib`: 0.19 MB (limit 100 MB), 5 ms per 100 rows (limit 1 s). *(PDF §4.1)*

4. **[Brahim] ✅ Create the repo and the first code.** Depends on: 3
   Public repo with the required folders, a first version of the API, functions, dashboard, workflows and Azure script. *(PDF §9 D1)*

5. **[Brahim] ✅ Fix the CI/CD files.**
   - Docker image name in lowercase (GHCR requires it), tags `1.0.0` + commit SHA.
   - Resource names `salesbc`, the test import path.
   - Teammate guide + sample test files. *(PDF §4.2, §4.6)*

6. **[Brahim] Push the last fixes and invite Mohaned.** Depends on: 5
   GitHub → Settings → Collaborators → add Mohaned. Send him the link to `docs/TEAMMATE_GUIDE.md`.

### Phase 1 – Local work, in parallel 🔁 (no Azure needed, no cost)

7. **[Mohaned] Install the tools and get the code.** Depends on: 6
   - Install Python 3.12, VS Code + Azure Functions + Azurite extensions, Functions Core Tools, Storage Explorer.
   - Clone the repo and create the branch `feature/pipeline`. *(Guide §1–2)*

8. **[Mohaned] Run the ML API on his PC.** Depends on: 7
   The worker needs an API to call: run `uvicorn` and check `/docs`. *(Guide §3)*

9. **[Mohaned] Fix and complete the functions.** Depends on: 7
   - **Azurite fallback**, so the code runs locally with a fake Azure Storage.
   - **Base64 queue messages**, a real bug: without it every message goes to poison.
   - A **reused HTTP session + timeout** (PDF §4.3).
   - The top 10 forecasts in Cosmos DB, for the dashboard.
   - A log line used by the KQL queries. *(Guide §4)*

10. **[Mohaned] Test the pipeline locally + screenshots.** Depends on: 8, 9
    - Valid file → `output/`.
    - Wrong columns and wrong extension → `rejected/`.
    - Bad values → 5 failures → **poison queue**.

    Write 3 lines on this failure scenario for the README. *(PDF §4.3 "Done when", Guide §5)*

11. **[Mohaned] Build the dashboard.** Depends on: 9
    - A table of the latest file's products ranked by expected units.
    - A Chart.js bar chart of the top 10.
    - The history of the last 20 files, refreshed every 30 s.

    Test it with a mock JSON file. *(PDF §4.4, Guide §6)*

12. **[Mohaned] Open a Pull Request to `main`.** Depends on: 10, 11
    CI runs automatically. Brahim reviews it in step 24.

13. **[Brahim] 🔁 Clean Python environment + tests.** Depends on: 5
    - Create a project environment instead of Anaconda `base`, which causes version conflicts.
    - `python -m pytest -v`: 6 tests pass (success, invalid input → 422, missing body → 422…).
    - `python -m ruff check .` *(PDF §4.2: at least 3 tests)*

14. **[Brahim] 🔁 Build and run the Docker image.** Depends on: 13
    - Multi-stage image, non-root user, HEALTHCHECK, **under 500 MB**.
    - Call `/health`, `/version`, `/predict`, `/metrics` with curl. *(PDF §4.2)*

15. **[Brahim] 🔁 CI green + public image.** Depends on: 14
    - GitHub Actions runs lint + tests and pushes the image to `ghcr.io`.
    - Make the package **public**, so Azure can pull it without a password. *(PDF §4.2, §6)*

16. **[Brahim] 🔁 Add 2 custom metrics to the API.** Depends on: 13
    An OpenTelemetry counter "number of inferences" and a histogram "model latency", which appear in Application Insights. *(PDF §4.5)*

### Phase 2 – Azure (Brahim owns the subscription)

17. **[Brahim] Choose the Azure region.** Depends on: –
    The region must be in the subscription's **allowed list** AND support **Flex Consumption**. Write it down in the time log. *(PDF §3.2)*

18. **[Brahim] Create the Azure foundation.** Depends on: 17
    - Resource group with the tags `projet=dscc`.
    - **Cosmos DB first**, because it's the service most often refused.
    - Storage: `input/ output/ rejected/ models/`, the queue, and the static website.
    - Log Analytics **capped at 0.2 GB/day** + Application Insights. *(PDF §3.2, §4.3–4.5, §6)*

19. **[Brahim] Budget.** Depends on: 18
    $25, with email alerts at 20 / 50 / 80 %. *(PDF §4.7)*

20. **[Brahim] Deploy the API to Container Apps.** Depends on: 15, 18
    - 0.25 vCPU / 0.5 GiB, **0 to 2 replicas**, liveness and readiness probes on `/health`, App Insights connection.
    - Check that `curl https://<api>/predict` works from the Internet.
    - Screenshot **0 replicas** after a few idle minutes. *(PDF §4.2 "Done when")*

21. **[Brahim] Create the Function App.** Depends on: 18
    - Flex Consumption, Python 3.12, 512 MB.
    - **Managed identity + roles** on Storage and Cosmos DB (no keys). Only the owner can assign roles.
    - App settings: storage URLs, Cosmos URL, API URL. *(PDF §4.3, §4.6)*

22. **[Brahim] Give Mohaned access to the resource group.** Depends on: 18
    Contributor role on `rg-projet-salesbc` only. If the invitation fails, CI/CD is enough. *(PDF §3.1)*

23. **[Brahim] Secret-free deployment (OIDC).** Depends on: 18
    - A managed identity for GitHub + a federated credential, with Contributor on the resource group only.
    - 3 GitHub secrets (non-sensitive IDs only).
    - A `production` environment with Brahim as **required reviewer**. *(PDF §4.6)*

24. **[Brahim] Merge Mohaned's PR → first automatic deploy.** Depends on: 12, 20, 21, 23
    `deploy.yml` updates the API and deploys the functions. Brahim approves the production deployment.

25. **[Brahim] Prove the CI/CD.** Depends on: 24
    - Change the version to 1.0.1, push to `main`, approve.
    - `GET /version` must show the new version. *(PDF §4.6 "Done when")*

26. **[Brahim] Connect Event Grid.** Depends on: 24
    - A subscription on `BlobCreated`, filtered on `input/`, pointing at the dispatcher.
    - It only works after the dispatcher is deployed. *(PDF §4.3, §6)*

27. **[Mohaned + Brahim] Put the dashboard online.** Depends on: 24
    - Mohaned sets the Function App URL in `web/index.html`.
    - Brahim uploads it to `$web` and restricts CORS to the site's address. *(PDF §4.4)*

### Phase 3 – End-to-end test and observability (Mohaned)

28. **[Mohaned] Real end-to-end test in Azure.** Depends on: 22, 26, 27
    - Upload the 4 sample files: valid → **on the dashboard in under a minute**; invalid → `rejected/`; bad values → poison queue.
    - Screenshot everything. *(PDF §4.3, §4.4 "Done when")*

29. **[Mohaned] Create the alert and fire it.** Depends on: 28
    - "Failed requests > 3 in 15 min" → email.
    - Trigger it on purpose with the bad-values file, then screenshot the email. *(PDF §4.5 "Done when")*

30. **[Mohaned] 3 KQL queries + screenshots.** Depends on: 28
    Inferences per hour, the 5 slowest files, the distribution of HTTP codes. Save them in `docs/kql-queries.md`. *(PDF §4.5)*

### Phase 4 – Deliverables

31. **[Brahim] README: his sections.** Depends on: 25
    Region + justification, dataset + metrics, deployment steps, curl example, **table of Azure for Students restrictions we hit and how we solved them**. *(PDF §9 D2)*

32. **[Mohaned] README: his sections.** Depends on: 30
    Example Event Grid event + queue message, failure scenario, KQL queries with screenshots. *(PDF §9 D2)*

33. **[Mohaned] Architecture diagram.** Depends on: –
    `docs/architecture.png`, which can be drawn any time (draw.io).

34. **[Mohaned + Brahim] Demo video (5 min).** Depends on: 25, 28, 29, 30
    CI/CD deploying (Brahim) → valid upload → dashboard → invalid upload → App Insights + alert (Mohaned). Mohaned edits. *(PDF §9 D5)*

35. **[Brahim + Mohaned] Time log.** Depends on: all steps (fill it in after **every** session)
    One line per session: date, name, task, duration, blocker. Totals per member. *(PDF §9 D4)*

36. **[Brahim + Mohaned] Rehearse the defence.** Depends on: 34
    - 10 min presentation + questions.
    - **Each one explains the other's part**: Mohaned must explain Docker/CI/OIDC, Brahim must explain the queue/poison/idempotence. *(PDF §9 D6)*

37. **[Brahim] Cost report.** Depends on: 19, on **day 15**
    Initial estimate, actual cost in Cost Analysis (filtered on `projet=dscc`), the gap explained. *(PDF §4.7, §9 D3)*

38. **[Brahim + Mohaned] Oral defence.** Depends on: 36

39. **[Brahim] Delete everything within 48 h after the defence.**
    - `az group delete`, then screenshots of `az group exists` = false and of `az group list` with no leftover `DefaultResourceGroup-*`.
    - Missing this costs **−1**. *(PDF §4.7)*

### Optional bonus (+1 each, only if 1–36 all work, PDF §8)
- **[Brahim]** Infrastructure as Code: the whole foundation in Bicep, redeployable with one command.
- **[Mohaned]** Load test: 100 files in a burst, then analyse how Functions and Container Apps scale.

---

## Part 3 – Who waits for whom

| Step | Waits for | Why |
|---|---|---|
| Mohaned 7 | Brahim 6 | Needs access to the repo |
| Brahim 20 | Brahim 15 | The Container App pulls the image from GHCR |
| Brahim 24 | **Mohaned 12** + Brahim 20, 21, 23 | Deploys Mohaned's code to resources that must exist |
| Brahim 26 | Brahim 24 | Event Grid checks that the dispatcher exists |
| Mohaned 28 | **Brahim 22, 26, 27** | Needs access + a fully wired pipeline |
| Video 34 | 25 + 28–30 | Shows CI/CD, the pipeline and the alert |

**Biggest risk:** Azure refusing a service in our region (Cosmos DB capacity, Function App quota). That's why Brahim does steps 17–18 **early**, while Mohaned works locally. If something is refused, note it in the time log: it goes in the README's restrictions table, which is graded.
