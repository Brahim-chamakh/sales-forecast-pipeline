# KQL queries (Application Insights / Log Analytics)

Run these in the Application Insights resource (`appi-salesbc`) → Logs. Paste a screenshot of each result next to it in the README before submission.

## 1. Inferences per hour

```kql
customEvents
| where name == "inference_completed"
| summarize count() by bin(timestamp, 1h)
| order by timestamp asc
```

## 2. 5 slowest files

```kql
customEvents
| where name == "inference_completed"
| extend durationMs = todouble(customMeasurements["durationMs"])
| top 5 by durationMs desc
| project timestamp, fileName = tostring(customDimensions["fileName"]), durationMs
```

## 3. Distribution of HTTP response codes (API requests)

```kql
requests
| where cloud_RoleName == "api"
| summarize count() by resultCode
| order by count_ desc
```

Screenshots go in `docs/screenshots/kql-1.png`, `kql-2.png`, `kql-3.png` and are linked from the README.
