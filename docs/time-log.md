# Time log

Capstone "Event-driven ML pipeline on Azure" – one line per work session (PDF §9, D4).

| Date | Member | Task | Duration | Blocker |
|------|--------|------|----------|---------|
| 2026-11-29 | Brahim | Read the brief, chose the use case (next-week sales forecast) and the dataset (UCI Online Retail, CC BY 4.0) | 0.5 h | – |
| 2026-11-29 | Brahim | Data prep + model training in notebook (weekly units per product, 4 lag features, time-based split), baseline comparison: MAE 35.87 vs 41.85 | 1 h | – |
| 2026-11-29 | Brahim | GitHub repo, project structure, CI/CD fixes (lowercase GHCR image, version + SHA tags, resource names), project plan + teammate guide | 1.5 h | Local .git folder deleted by mistake → reconnected to GitHub with git fetch + reset |
| 2026-11-29 | Brahim | API tests in a clean conda env (6 passed), ruff import fix | 0.5 h | Shared user site-packages (langsmith plugin) broke pytest → fixed with PYTHONNOUSERSITE=1 |
| 2026-11-30 | Brahim | Docker multi-stage image build + local run, /health and /predict tested | 0.5 h | Port 8000 already used by another local project → ran on 8001 |

## Totals

| Member | Total |
|--------|-------|
| Brahim | 4 h |
| Mohaned | 4 h |