# Month-to-date cost of rg-projet-salesbc (PDF D3: cost report, read on ~14 Dec, not before).
# Run with: pwsh infra/cost-check.ps1  (or powershell.exe infra/cost-check.ps1)
# Requires: az login (done by Brahim), subscription set to "Azure for Students".

$RG = "rg-projet-salesbc"
$Tag = "projet=dscc"

Write-Host "== Month-to-date cost, resource group $RG ==" -ForegroundColor Cyan
az consumption usage list `
    --start-date (Get-Date -Day 1 -Format "yyyy-MM-dd") `
    --end-date (Get-Date -Format "yyyy-MM-dd") `
    --query "[?contains(instanceId, '$RG')].{Resource:instanceName, Service:consumedService, Cost:pretaxCost, Currency:currency}" `
    -o table

Write-Host "`n== Same thing via Cost Management (if consumption API is empty on the student subscription) ==" -ForegroundColor Cyan
az costmanagement query `
    --type ActualCost `
    --timeframe MonthToDate `
    --scope "subscriptions/$(az account show --query id -o tsv)/resourceGroups/$RG" `
    --dataset-aggregation "{\"totalCost\":{\"name\":\"PreTaxCost\",\"function\":\"Sum\"}}" `
    -o table

Write-Host "`nNext step: take the Cost Analysis screenshot in the portal (Cost Management > Cost analysis)," -ForegroundColor Yellow
Write-Host "scope = subscription, filtered on tag $Tag, save as docs/screenshots/cost-analysis.png," -ForegroundColor Yellow
Write-Host "then fill the 'Actual cost' and 'Gap explained' rows in docs/cost-report.md." -ForegroundColor Yellow
