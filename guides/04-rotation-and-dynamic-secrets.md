# 04. Rotation and dynamic secrets

Controls: SM-18, SM-19, SM-20, SM-21, SM-22, SM-23, SM-24, SM-25.

Rotation is how you limit the useful life of a secret you did not know had leaked. Teams avoid it because the last rotation caused an outage. Fix the outage problem first, then automate, then shorten intervals.

## Order of preference

1. **No secret.** Workload identity or IAM database auth (guide 03).
2. **Dynamic.** Created on demand per consumer, expires on its own (SM-23).
3. **Automatic rotation.** A static secret that the platform rotates (SM-18).
4. **Scripted rotation.** A runbook with commands, run on a schedule.
5. **Manual rotation.** Only with an exception.

## Rotation without outages (SM-19)

Single user rotation (change the password in place) breaks every consumer that has the old value cached. Use one of these instead:

- **Alternating users.** Two database users, `app_a` and `app_b`. Rotation changes the inactive one, then flips the store to point at it. AWS Secrets Manager calls this the alternating users strategy and ships Lambda templates for it.
- **Two active keys.** Most SaaS providers and cloud keys allow two at once. Create new, deploy, verify, revoke old.
- **Short lived plus re-fetch.** Consumers re-read the secret on an authentication failure and on a timer. Rotation becomes invisible.

The sequence for any of them:

```text
create new  ->  store as pending  ->  test pending  ->  promote to current
     ->  consumers pick up (re-fetch or roll)  ->  watch auth errors  ->  revoke old  ->  confirm old is rejected
```

The step people skip is the last one. If the old credential still works after "rotation", you did not rotate, you added a credential.

## Automate what the issuer supports (SM-18)

```bash
# AWS Secrets Manager: managed rotation for RDS, 30 days
aws secretsmanager rotate-secret --secret-id prod/payments/db \
  --rotation-rules '{"ScheduleExpression": "rate(30 days)", "Duration": "2h"}'

# GCP Secret Manager: schedule sends a Pub/Sub message; your function rotates
gcloud secrets update payments-db-password --project example-prod \
  --next-rotation-time="2027-01-01T03:00:00Z" --rotation-period="2592000s" \
  --topics=projects/example-prod/topics/secret-rotation

# Vault: static role, Vault owns the password of an existing DB user
vault write database/static-roles/payments-app \
  db_name=payments-postgres username=payments_app rotation_period=720h
```

GCP and Azure only send the event. The function that actually talks to the issuer is yours to write and test. Give it its own identity with write on the secret and nothing else.

## Expiry (SM-20)

Set an expiry on everything that supports one, and alert before it hits:

```bash
# Key Vault: expiry on set
az keyvault secret set --vault-name kv-orders-prod --name psp-api-key \
  --file new-key.txt --expires "$(date -u -d '+90 days' +%Y-%m-%dT%H:%M:%SZ)"

# Entra app secrets: list those expiring in 30 days
az ad app list --all --query "[].{app:displayName, creds:passwordCredentials[].endDateTime}" -o json \
  | jq -r --arg d "$(date -u -d '+30 days' +%Y-%m-%dT%H:%M:%SZ)" \
    '.[] | select(any(.creds[]?; . < $d)) | .app'
```

Key Vault emits `SecretNearExpiry` and `SecretExpired` events to Event Grid. Route them to the owner's channel, not a shared security inbox.

## Leavers (SM-21)

SSO deprovisioning removes access to systems. It does not remove a password someone read last month. For each secret marked as human readable in the inventory, rotation is part of offboarding. The store audit log tells you what the person actually read; rotate those, not everything.

## Prove it works (SM-22)

A rotation path that has not run in 90 days is not a rotation path. Report the age of each tier 1 secret and treat anything over 90 days as a finding, even if rotation is "enabled".

```bash
aws secretsmanager list-secrets --output json | jq -r '
  .SecretList[] | select(.Tags // [] | any(.Key=="tier" and .Value=="1"))
  | [.Name, (.LastRotatedDate // "never")] | @tsv'
```

## Dynamic database credentials (SM-23)

With Vault's database engine each instance gets its own user that expires:

```bash
vault write database/config/payments-postgres \
  plugin_name=postgresql-database-plugin \
  connection_url='postgresql://{{username}}:{{password}}@payments-db.internal:5432/payments?sslmode=verify-full' \
  username=vault_admin password="$INITIAL_PASSWORD" \
  allowed_roles=payments-readwrite,payments-readonly \
  password_authentication=scram-sha-256

# Vault now owns the admin password; nobody else knows it
vault write -f database/rotate-root/payments-postgres
```

The role definition is in [examples/vault/setup-payments.sh](../examples/vault/setup-payments.sh). Two things to plan for:

- **Connection pools.** The credential expires; the pool must be rebuilt before that. Vault Agent can render the credential to a file and signal the app, or the app requests new credentials at 2/3 of the TTL.
- **Object ownership.** In PostgreSQL, objects created by a dynamic user belong to that user. Grant through a group role (`IN ROLE payments_rw`) and run migrations with a separate role that owns the schema.

IAM database authentication (RDS, Cloud SQL, Azure Database with Entra auth) gets you the same result without Vault: the token is a 15 minute signature from the workload identity.

## Humans: SSH and cloud CLIs (SM-24)

Signed SSH certificates replace `authorized_keys` sprawl:

```bash
vault secrets enable -path=ssh-client-signer ssh
vault write ssh-client-signer/config/ca generate_signing_key=true
vault write ssh-client-signer/roles/ops key_type=ca allow_user_certificates=true \
  allowed_users=ops default_user=ops ttl=8h max_ttl=8h \
  default_extensions='{"permit-pty":""}'

# hosts trust the CA
vault read -field=public_key ssh-client-signer/config/ca > /etc/ssh/trusted-user-ca-keys.pem
echo 'TrustedUserCAKeys /etc/ssh/trusted-user-ca-keys.pem' >> /etc/ssh/sshd_config
```

On cloud VMs, the managed session tools (SSM Session Manager, Entra login for VMs, OS Login with IAP) remove SSH keys entirely.

## Revoking leases (SM-25)

Dynamic credentials are only short lived if leases expire or get revoked. When a deployment is removed, its leases should go with it. During an incident, revoke everything under a role in one command:

```bash
vault lease revoke -prefix database/creds/payments-readwrite
```

Practice that command in staging. It drops every connection using those credentials, which is what you want during an incident and a surprise if nobody has seen it before.
