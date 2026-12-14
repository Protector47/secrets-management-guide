# 01. Inventory and ownership

Controls: SM-01, SM-02, SM-03, SM-04.

You cannot rotate, revoke, or review what you have not listed. Every leaked secret incident I have worked started with the same 40 minutes: what is this key, who made it, what uses it, and what breaks if we kill it. The inventory exists to make that 40 minutes into 2.

## What counts as a secret

Anything that grants access on its own when presented:

- Passwords and connection strings for databases, caches, queues, and SFTP.
- Cloud credentials: AWS access keys, GCP service account keys, Azure client secrets and certificates.
- API keys and OAuth client secrets for SaaS vendors and payment providers.
- Signing keys: JWT signing keys, webhook HMAC secrets, code signing keys, SAML certificates.
- Encryption keys that are not in a KMS (if you have these, see guide 05).
- Tokens: Vault tokens, GitHub PATs and app private keys, npm and PyPI publish tokens, Slack bot tokens.
- SSH private keys and TLS private keys.

Not secrets: KMS key ARNs, Key Vault URIs, client IDs, tenant IDs, account IDs. Treat them as configuration. Putting them in the secret store adds noise and makes people think the store is the place for everything.

## Build it from the stores, not from memory (SM-01)

Start with what the stores already know. A first pass for each platform:

```bash
# AWS, per account and region
aws secretsmanager list-secrets \
  --query 'SecretList[].[Name,KmsKeyId,RotationEnabled,LastRotatedDate,LastAccessedDate]' \
  --output text

# Azure, per vault
az keyvault secret list --vault-name kv-example-prod \
  --query '[].{name:name, expires:attributes.expires, updated:attributes.updated, tags:tags}' -o json

# GCP, per project
gcloud secrets list --format='table(name,createTime,labels,rotation.nextRotationTime)'

# Vault KV v2, per mount (walk recursively with a small script)
vault kv list -format=json secret/
```

Then add what the stores do not know: secrets in CI settings, SaaS dashboards, Kubernetes Secrets created by hand, and anything in a password manager shared vault. The [inventory template](../templates/secret-inventory.csv) has the columns we use.

The columns that matter most during an incident are `issuer` (where to revoke), `consumers` (what breaks), and `owner_person` (who to wake up). Fill those first.

## Tags on the secret itself (SM-02)

The spreadsheet drifts. Tags on the secret travel with it. Use the same four keys everywhere:

| Tag | Example | Used for |
| --- | --- | --- |
| `owner` | `payments` | Routing alerts and access reviews |
| `env` | `prod` | Policy conditions, blast radius |
| `system` | `payments-api` | Linking to the service catalog |
| `rotation` | `auto-30d`, `manual-90d` | Rotation reports |

Enforce it at creation. On AWS, an SCP that denies `secretsmanager:CreateSecret` when `aws:RequestTag/owner` is missing works. On Azure, a policy with `deny` on `Microsoft.KeyVault/vaults/secrets` without the tag (for data plane objects created through ARM). On GCP and Vault, the IaC module is the enforcement point: make `owner` a required variable.

## Tiers (SM-03)

Three tiers is enough. More than that and nobody remembers the difference.

| Tier | Examples | Rules |
| --- | --- | --- |
| 1 | Production database with customer data, payment provider keys, signing keys, IdP admin credentials, KMS admin | Automatic rotation or 90 days max, two person approval to change access, alert on every human read |
| 2 | Production access without direct customer data: monitoring API keys, internal service tokens | Rotation 180 days max, standard change |
| 3 | Non production, low value production (error tracking DSN) | Rotation yearly or on exposure |

A staging database that holds a copy of production data is tier 1. Classify by what the credential reaches, not by the environment name.

## Unused secrets (SM-04)

Every quarter we find keys for services that were turned off a year ago. They are the most dangerous ones because nobody watches them.

```bash
# Secrets not read in 90 days
cutoff=$(date -d '90 days ago' +%Y-%m-%d)
aws secretsmanager list-secrets --output json \
  | jq -r --arg c "$cutoff" '.SecretList[] | select((.LastAccessedDate // "1970-01-01") < $c) | .Name'

# IAM access keys not used in 90 days
aws iam generate-credential-report >/dev/null
aws iam get-credential-report --query Content --output text | base64 -d \
  | awk -F, -v c="$cutoff" 'NR>1 && $9=="true" && $11 < c {print $1, "key1 last used", $11}'
```

`LastAccessedDate` on Secrets Manager is rounded to the day and can lag by up to a day. Good enough for this.

The process: report goes to the owner tag. Owner confirms within 14 days or the secret is disabled (AWS: deny all in the resource policy; Azure: `az keyvault secret set-attributes --enabled false`; GCP: `gcloud secrets versions disable`). Delete after 30 more days. Disabling first means a forgotten consumer fails loudly while you can still undo it.

## Quarterly review

Put it on a calendar. One hour per store owner:

1. Diff the stores against the inventory. Add or delete rows.
2. Run the unused report. Disable what nobody claims.
3. Check five random tier 1 rows with their owners: can they explain how to rotate it?
4. File findings as tickets with due dates.
