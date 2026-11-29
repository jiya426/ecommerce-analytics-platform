#!/usr/bin/env bash
# =============================================================================
# Azure storage foundation for the E-Commerce Analytics Platform
#
# Scripted equivalent of the Azure Portal steps performed on 2026-11-29
# (Step 1.2, Part A). Safe to re-run: existing resources are kept and
# duplicate role assignments are reported, not recreated.
#
# Run in: Azure Cloud Shell (Bash) or any shell with Azure CLI logged in.
# Requires: Owner (or User Access Administrator + Contributor) on the RG.
# Secrets: none. Storage access uses a managed identity, never account keys.
# =============================================================================
set -euo pipefail

RG="${RG:-RGDatabricks}"
LOCATION="${LOCATION:-centralus}"
STORAGE_ACCOUNT="${STORAGE_ACCOUNT:-sanvidatabricks}"
ACCESS_CONNECTOR="${ACCESS_CONNECTOR:-ac-ecommerce-analytics}"
CONTAINERS=(landing lakehouse-dev lakehouse-staging lakehouse-prod)
DATA_ROLE="Storage Blob Data Contributor"

SA_ID=$(az storage account show -n "$STORAGE_ACCOUNT" -g "$RG" --query id -o tsv)
ME=$(az ad signed-in-user show --query id -o tsv)

echo "1. Disable anonymous blob access"
az storage account update -n "$STORAGE_ACCOUNT" -g "$RG" \
  --allow-blob-public-access false --query allowBlobPublicAccess -o tsv

echo "2. Data role for the operator (container creation and data upload via Entra ID)"
az role assignment create --assignee-object-id "$ME" --assignee-principal-type User \
  --role "$DATA_ROLE" --scope "$SA_ID" --query roleDefinitionName -o tsv || true

echo "3. Access Connector with a system-assigned managed identity"
az databricks access-connector create -g "$RG" -n "$ACCESS_CONNECTOR" -l "$LOCATION" \
  --identity-type SystemAssigned --tags project=ecommerce-analytics env=shared \
  --query provisioningState -o tsv
AC_PRINCIPAL=$(az databricks access-connector show -g "$RG" -n "$ACCESS_CONNECTOR" --query identity.principalId -o tsv)

echo "4. Data role for the Access Connector (used by the Unity Catalog storage credential)"
az role assignment create --assignee-object-id "$AC_PRINCIPAL" --assignee-principal-type ServicePrincipal \
  --role "$DATA_ROLE" --scope "$SA_ID" --query roleDefinitionName -o tsv || true

echo "5. Containers (role assignments can take ~5 minutes to apply; re-run this step if denied)"
for c in "${CONTAINERS[@]}"; do
  az storage fs create -n "$c" --account-name "$STORAGE_ACCOUNT" --auth-mode login --query created -o tsv
done

echo "6. Access Connector resource ID (needed for the Databricks storage credential):"
az databricks access-connector show -g "$RG" -n "$ACCESS_CONNECTOR" --query id -o tsv
