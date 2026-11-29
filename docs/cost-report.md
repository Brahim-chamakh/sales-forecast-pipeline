# Cost report

| | Amount | Notes |
|---|---|---|
| Initial estimate | ≈ $0–3 | See PDF section 5: Functions Flex Consumption, Container Apps and Event Grid stay in their free grants at this project's volume; only Storage transactions and the alert rule cost a few cents. |
| Actual cost (Cost Analysis, filtered on tag `projet=dscc`, read on D15) | TODO | Screenshot: `docs/screenshots/cost-analysis.png` |
| Gap explained | TODO | |
| Proof of deletion | TODO | `az group exists -n rg-projet-salesbc` → `false`, and `az group list -o table` showing no leftover `DefaultResourceGroup-*` |

Budget: $25 max on the resource group `rg-projet-salesbc`, alerts configured at 20% / 50% / 80% (Cost Management → Budgets, portal — not scriptable from `az` in a student subscription in all regions, set up manually and screenshot it).
