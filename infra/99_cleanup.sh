#!/usr/bin/env bash
# Clean-up script for the capstone "event-driven ML pipeline" project.
#
# DO NOT RUN until after the oral defence, and run it within 48 h of the defence (-1 point otherwise, PDF section 4.7).
# Run in Azure Cloud Shell (Bash) on the same subscription as infra/01_foundation.sh.
set -euo pipefail

RG=rg-projet-salesbc

echo "== Deleting resource group $RG (this deletes every resource inside it) =="
az group delete -n "$RG" --yes

echo "== Proof of deletion (screenshot both) =="
az group exists -n "$RG"           # must print false
az group list -o table             # must show no leftover DefaultResourceGroup-* either

# Note: the GitHub OIDC federated credentials/secrets on id-github-salesbc do not need to be
# revoked once the resource group is deleted (the identity itself is gone with it).
# The GHCR package (ghcr.io/brahim-chamakh/sales-forecast-pipeline/api) can be kept — it costs nothing.
