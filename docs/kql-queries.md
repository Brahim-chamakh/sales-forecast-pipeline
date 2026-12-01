# KQL queries (Application Insights)

Run in **Application Insights `appi-salesbc` → Logs** (classic table names below).
The same data is also in the Log Analytics workspace `log-salesbc` (tables `AppTraces`, `AppRequests`, `AppMetrics`).
All 3 queries were checked against real data on 1 Dec 2026.

Screenshots: `docs/screenshots/kql-1.png`, `kql-2.png`, `kql-3.png`.

## 1. Inferences per hour

Each processed file writes the log line `inference_done file=… duration_ms=… products=…` (worker function).

```kql
traces
| where message startswith "inference_done"
| summarize inferences = count() by bin(timestamp, 1h)
| order by timestamp asc
| render timechart
```

![KQL 1](screenshots/kql-1.png)

## 2. The 5 slowest files

```kql
traces
| where message startswith "inference_done"
| parse message with "inference_done file=" file " duration_ms=" duration_ms:double " products=" products:int
| top 5 by duration_ms desc
| project timestamp, file, duration_ms, products
```

![KQL 2](screenshots/kql-2.png)

## 3. Distribution of HTTP codes / errors (API + functions)

```kql
requests
| summarize count() by cloud_RoleName, resultCode, success
| order by count_ desc
```

`success == false` rows on `func-salesbc` are the worker's failed attempts on `batch-bad-values.csv`
(5 retries, then the message goes to `inference-requests-poison`): this is what fired the alert.

![KQL 3](screenshots/kql-3.png)

## Bonus: custom metrics of the API

```kql
customMetrics
| where cloud_RoleName == "api-salesbc"
| summarize total = sum(valueSum), calls = sum(valueCount) by name
```

`inferences` = number of product forecasts returned, `model_latency_ms` = latency of each `/predict` call.
