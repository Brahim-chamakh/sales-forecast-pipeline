
# KQL Queries – Application Insights

Project: Sales Forecast Pipeline
Resource: appi-salesbc

## 1. Predictions per hour

```kql
traces
| where message startswith "inference_done"
| summarize inferences = count() by bin(timestamp, 1h)
| render timechart
```

Screenshot: `screenshots/kql-1.png`

## 2. Five slowest files

```kql
traces
| where message startswith "inference_done"
| parse message with "inference_done file=" file " duration_ms=" duration_ms:double " products=" products:int
| top 5 by duration_ms desc
| project timestamp, file, duration_ms, products
```

Screenshot: `screenshots/kql-2.png`

## 3. Successes and errors

```kql
requests
| summarize count() by resultCode, success, cloud_RoleName
| order by count_ desc
```

Screenshot: `screenshots/kql-3.png`
