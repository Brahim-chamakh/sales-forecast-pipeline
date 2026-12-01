
# KQL Queries – Application Insights

Run these queries in **Application Insights `appi-salesbc` → Logs**.

The same data is also available in the Log Analytics workspace `log-salesbc` using the tables `AppTraces`, `AppRequests`, and `AppMetrics`.

All three queries were checked against real data on 1 December 2026.

**Project:** Sales Forecast Pipeline  
**Resource:** `appi-salesbc`

**Screenshots:**
- `docs/screenshots/kql-1.png`
- `docs/screenshots/kql-2.png`
- `docs/screenshots/kql-3.png`

## 1. Predictions per hour

Each processed file writes a log line containing `inference_done`, its filename, processing duration, and number of products.

```kusto
traces
| where message startswith "inference_done"
| summarize inferences = count() by bin(timestamp, 1h)
| order by timestamp asc
| render timechart
```

![KQL 1](screenshots/kql-1.png)

## 2. Five slowest files

This query identifies the five files with the longest processing times.

```kusto
traces
| where message startswith "inference_done"
| parse message with "inference_done file=" file " duration_ms=" duration_ms:double " products=" products:int
| top 5 by duration_ms desc
| project timestamp, file, duration_ms, products
```

![KQL 2](screenshots/kql-2.png)

## 3. Distribution of HTTP codes and errors

This query summarizes HTTP requests by Function App/API role, result code, and success status.

```kusto
requests
| summarize total = count() by cloud_RoleName, resultCode, success
| order by total desc
```

Failed requests on `func-salesbc` include the worker's failed attempts when processing `batch-bad-values.csv`. After the configured retry limit, the message is moved to `inference-requests-poison`.

![KQL 3](screenshots/kql-3.png)

## Bonus: Custom metrics of the API

```kusto
customMetrics
| where cloud_RoleName == "api-salesbc"
| summarize total = sum(valueSum), calls = sum(valueCount) by name
```

- `inferences`: number of product forecasts returned.
- `model_latency_ms`: latency of each `/predict` call.
