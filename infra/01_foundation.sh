#!/usr/bin/env bash
# Foundation script for the capstone "event-driven ML pipeline" project.
# Run in Azure Cloud Shell (Bash) on the INTEGRATION subscription (the one paying the $25 budget).
#
# STEP 0 - before running anything, pick a region that appears in BOTH lists below.
#   az policy assignment list --disable-scope-strict-match \
#     --query "[?contains(displayName,'region') || contains(displayName,'location')].parameters" -o json
#   az functionapp list-flexconsumption-locations -o table
# Set LOC= to that region. EQ= is your team short name (lowercase, no hyphen for storage).
set -euo pipefail

EQ=salesbc
LOC=<chosen-region>
RG=rg-projet-$EQ
ST=st${EQ}pipe
COSMOS=cosmos-$EQ
ENV=cae-$EQ
FUNC=func-$EQ
ID=id-github-$EQ
LAW=log-$EQ
AI=appi-$EQ
GH_REPO=<account>/<repo>

echo "== Registering resource providers (once per subscription) =="
for p in Microsoft.Web Microsoft.App Microsoft.EventGrid Microsoft.DocumentDB \
         Microsoft.OperationalInsights Microsoft.Insights Microsoft.ManagedIdentity; do
  az provider register --namespace "$p"
done

echo "== Resource group (tagged for cost tracking and clean-up) =="
az group create -n "$RG" -l "$LOC" --tags projet=dscc equipe=$EQ

echo "== Cosmos DB FIRST: most likely to be refused for capacity, fail fast =="
az cosmosdb create -n "$COSMOS" -g "$RG" --enable-free-tier true \
  --locations regionName="$LOC" failoverPriority=0 isZoneRedundant=False
az cosmosdb sql database create -a "$COSMOS" -g "$RG" -n pipeline --throughput 400
az cosmosdb sql container create -a "$COSMOS" -g "$RG" -d pipeline -n inferences --partition-key-path /fileName

echo "== Storage: input/output/rejected/models containers, queue, static website =="
az storage account create -n "$ST" -g "$RG" -l "$LOC" --sku Standard_LRS --kind StorageV2 \
  --min-tls-version TLS1_2 --allow-blob-public-access false
for c in input output rejected models; do
  az storage container create --account-name "$ST" -n "$c" --auth-mode login
done
az storage queue create --account-name "$ST" -n inference-requests --auth-mode login
az storage blob service-properties update --account-name "$ST" --static-website --index-document index.html

echo "== Monitoring FIRST (capped workspace), before Container Apps / Functions =="
az monitor log-analytics workspace create -g "$RG" -n "$LAW" -l "$LOC" --quota 0.2
LAW_ID=$(az monitor log-analytics workspace show -g "$RG" -n "$LAW" --query id -o tsv)
az monitor app-insights component create --app "$AI" -g "$RG" -l "$LOC" --workspace "$LAW_ID"

echo "== Container Apps: ONE environment, API scales to 0 when idle =="
LAW_CUSTOMER_ID=$(az monitor log-analytics workspace show -g "$RG" -n "$LAW" --query customerId -o tsv)
LAW_KEY=$(az monitor log-analytics workspace get-shared-keys -g "$RG" -n "$LAW" --query primarySharedKey -o tsv)
az containerapp env create -n "$ENV" -g "$RG" -l "$LOC" \
  --logs-workspace-id "$LAW_CUSTOMER_ID" --logs-workspace-key "$LAW_KEY"

az containerapp create -n api-$EQ -g "$RG" --environment "$ENV" \
  --image "ghcr.io/$GH_REPO/api:1.0.0" --target-port 8000 --ingress external \
  --cpu 0.25 --memory 0.5Gi --min-replicas 0 --max-replicas 2

echo "== Flex Consumption Function App (Python 3.12, 512 MB) =="
az functionapp create -n "$FUNC" -g "$RG" --storage-account "$ST" --app-insights "$AI" \
  --flexconsumption-location "$LOC" --runtime python --runtime-version 3.12 --instance-memory 512

echo "== Identity-based connections: role assignments made ONCE by the subscription owner =="
az functionapp identity assign -n "$FUNC" -g "$RG"
PID=$(az functionapp identity show -n "$FUNC" -g "$RG" --query principalId -o tsv)
ST_ID=$(az storage account show -n "$ST" -g "$RG" --query id -o tsv)
for r in "Storage Blob Data Owner" "Storage Queue Data Contributor"; do
  az role assignment create --role "$r" --assignee-object-id "$PID" \
    --assignee-principal-type ServicePrincipal --scope "$ST_ID"
done
az cosmosdb sql role assignment create -a "$COSMOS" -g "$RG" --scope / \
  --principal-id "$PID" --role-definition-id 00000000-0000-0000-0000-000000000002

echo "== Event Grid -> dispatcher (run AFTER the first Functions code deployment) =="
# az eventgrid event-subscription create -n blob-to-dispatcher \
#   --source-resource-id "$ST_ID" --endpoint-type azurefunction \
#   --endpoint "$(az functionapp show -n $FUNC -g $RG --query id -o tsv)/functions/dispatcher" \
#   --included-event-types Microsoft.Storage.BlobCreated \
#   --subject-begins-with /blobServices/default/containers/input/

echo "== Managed identity for GitHub Actions OIDC (no Entra ID admin rights needed) =="
az identity create -n "$ID" -g "$RG"
az identity federated-credential create -n github-main --identity-name "$ID" -g "$RG" \
  --issuer https://token.actions.githubusercontent.com \
  --subject "repo:$GH_REPO:environment:production" \
  --audiences api://AzureADTokenExchange
az role assignment create --role Contributor \
  --assignee-object-id "$(az identity show -n $ID -g $RG --query principalId -o tsv)" \
  --assignee-principal-type ServicePrincipal \
  --scope "$(az group show -n $RG --query id -o tsv)"

echo "== Budget: set up manually in the portal (not yet idempotent via CLI for this scope) =="
echo "Portal: Cost Management -> Budgets -> \$25 on resource group $RG, alerts at 20/50/80%."

echo "== Done. Record the region and any errors encountered in docs/time-log.md. =="
echo "Client ID for GitHub secrets (AZURE_CLIENT_ID):"
az identity show -n "$ID" -g "$RG" --query clientId -o tsv
echo "Tenant ID (AZURE_TENANT_ID):"
az account show --query tenantId -o tsv
echo "Subscription ID (AZURE_SUBSCRIPTION_ID):"
az account show --query id -o tsv
