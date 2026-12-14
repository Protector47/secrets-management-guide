#!/usr/bin/env bash
# Configure Vault for the payments service: Kubernetes auth role, database
# dynamic role, and transit key. Run by the platform team with an admin token
# from a short lived session, never the root token.
# Controls: SM-14, SM-15, SM-16, SM-23, SM-26
#
# Usage: VAULT_ADDR=https://vault.example.com bash setup-payments.sh
set -euo pipefail

: "${VAULT_ADDR:?set VAULT_ADDR}"

vault policy write payments-app "$(dirname "$0")/payments-app.hcl"

# Bind to one service account in one namespace. Never use "*" here (SM-15).
vault write auth/kubernetes/role/payments \
  bound_service_account_names=payments \
  bound_service_account_namespaces=payments \
  audience=vault \
  token_policies=payments-app \
  token_ttl=1h \
  token_max_ttl=8h

# Dynamic Postgres users that expire. The connection was created with a
# dedicated vault_admin user whose password Vault rotated on setup.
vault write database/roles/payments-readwrite \
  db_name=payments-postgres \
  creation_statements="CREATE ROLE \"{{name}}\" WITH LOGIN PASSWORD '{{password}}' VALID UNTIL '{{expiration}}' IN ROLE payments_rw;" \
  revocation_statements="DROP ROLE IF EXISTS \"{{name}}\";" \
  default_ttl=4h \
  max_ttl=24h

# Transit key for card holder data. Not exportable, no plaintext backup.
vault write -f transit/keys/payments-pii type=aes256-gcm96
vault write transit/keys/payments-pii/config \
  exportable=false \
  allow_plaintext_backup=false \
  deletion_allowed=false \
  auto_rotate_period=2160h

echo "Configured. Verify with:"
echo "  vault read auth/kubernetes/role/payments"
echo "  vault read database/roles/payments-readwrite"
echo "  vault read transit/keys/payments-pii"
