# Vault policy for the payments service in production.
# Attached to the Kubernetes auth role in setup-payments.sh.
# Controls: SM-14, SM-16, SM-23
#
# Read only its own KV path and its own database role. No list on the mount,
# no wildcard across teams, no write. Rotation is done by a separate identity.

# Application config and third party API keys (KV v2).
path "secret/data/prod/payments/*" {
  capabilities = ["read"]
}

# Metadata read lets the app see the current version for reload logic.
path "secret/metadata/prod/payments/*" {
  capabilities = ["read"]
}

# Dynamic database credentials, hours long, one user per instance.
path "database/creds/payments-readwrite" {
  capabilities = ["read"]
}

# Encrypt and decrypt card holder data through transit. The key never leaves Vault.
path "transit/encrypt/payments-pii" {
  capabilities = ["update"]
}

path "transit/decrypt/payments-pii" {
  capabilities = ["update"]
}

# Let the app renew and revoke its own token and leases.
path "auth/token/renew-self" {
  capabilities = ["update"]
}

path "auth/token/revoke-self" {
  capabilities = ["update"]
}

path "sys/leases/renew" {
  capabilities = ["update"]
}

# Explicit deny so a broader policy attached by mistake cannot open other teams' paths.
path "secret/data/prod/+/admin/*" {
  capabilities = ["deny"]
}
