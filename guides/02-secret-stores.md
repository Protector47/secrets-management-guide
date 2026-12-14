# 02. Secret stores

Controls: SM-05, SM-06, SM-07, SM-08, SM-09, SM-10, SM-11, SM-12.

Pick a small number of approved stores and make everything else a finding (SM-05). Most teams end up with one cloud native store per cloud, Vault if they need dynamic secrets or run across clouds and on premises, and SOPS for GitOps. That is fine. Five stores with different access models is not.

## Choosing

| Need | Use |
| --- | --- |
| Single cloud, mostly static secrets, managed rotation | The cloud native store |
| Dynamic database credentials, SSH certificates, PKI, transit encryption | Vault |
| Several clouds plus on premises, one policy model | Vault |
| Secrets that must live next to manifests in Git | SOPS with cloud KMS |
| Kubernetes workloads | External Secrets Operator or CSI driver in front of one of the above (guide 07) |

Whatever you pick, the questions are the same: how does a workload authenticate, how narrow can access be, how does rotation work, and where do the audit logs go.

## Where secrets end up when there is no store

These are the places we find production secrets during reviews, in order of frequency:

1. Git history, usually a config file or a test.
2. CI variables at repository level, readable by every workflow.
3. Container image layers (`ENV`, `ARG`, a copied `.env`).
4. Terraform state in a bucket with broad read access.
5. Kubernetes manifests with base64 `data`.
6. Wiki pages and tickets.

Terraform deserves a note. Any secret Terraform creates or reads (a `random_password`, a `aws_secretsmanager_secret_version` resource) is in state in plain text. Protect state like a tier 1 secret: encrypted bucket with a customer managed key, access only for the pipeline role and break glass, versioning on. Better, have Terraform create the secret container and let the rotation process set the value, so the value never passes through state. Terraform 1.10+ ephemeral resources and write only arguments help here.

## Vault (SM-06)

Minimum production setup:

```hcl
# vault.hcl (excerpt)
storage "raft" {
  path    = "/vault/data"
  node_id = "vault-0"
}

seal "awskms" {
  region     = "eu-west-1"
  kms_key_id = "alias/vault-unseal-prod"
}

listener "tcp" {
  address       = "0.0.0.0:8200"
  tls_cert_file = "/vault/tls/tls.crt"
  tls_key_file  = "/vault/tls/tls.key"
  tls_min_version = "tls12"
}

ui = true
```

After `vault operator init`:

1. Distribute the recovery keys to named holders (Shamir, 3 of 5 is common). Never to one person, never in the same password manager vault.
2. Enable two audit devices before anything else (guide 10).
3. Set up an admin auth method (OIDC with your IdP, admin group bound) and an admin policy.
4. Log in through it and confirm it works.
5. `vault token revoke <initial root token>`.

From then on, a root token is generated only through `vault operator generate-root` with a quorum of recovery key holders, and only for break glass (SM-52).

Check that no root tokens are lying around:

```bash
vault list -format=json auth/token/accessors | jq -r '.[]' | while read -r a; do
  vault token lookup -format=json -accessor "$a" \
    | jq -r --arg a "$a" 'select(.data.policies | index("root")) | "ROOT TOKEN accessor=\($a) created=\(.data.creation_time)"'
done
```

## AWS Secrets Manager (SM-07)

The two common mistakes: identity policies with `"Resource": "*"` for `GetSecretValue`, and every secret using the AWS managed key. Fix both.

A resource policy that limits a payments secret to the payments role and to your organization:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DenyOutsideAllowedRoles",
      "Effect": "Deny",
      "Principal": "*",
      "Action": "secretsmanager:GetSecretValue",
      "Resource": "*",
      "Condition": {
        "StringNotLike": {
          "aws:PrincipalArn": [
            "arn:aws:iam::111122223333:role/payments-api-prod",
            "arn:aws:iam::111122223333:role/secrets-rotation-prod",
            "arn:aws:iam::111122223333:role/break-glass"
          ]
        }
      }
    },
    {
      "Sid": "DenyOutsideOrg",
      "Effect": "Deny",
      "Principal": "*",
      "Action": "secretsmanager:*",
      "Resource": "*",
      "Condition": {
        "StringNotEquals": { "aws:PrincipalOrgID": "o-exampleorgid" },
        "Bool": { "aws:PrincipalIsAWSService": "false" }
      }
    }
  ]
}
```

Use a customer managed KMS key per environment. The key policy is a second gate: a principal needs both `secretsmanager:GetSecretValue` and `kms:Decrypt` on the key (with `kms:ViaService` = `secretsmanager.eu-west-1.amazonaws.com`). That second gate is what saves you when someone attaches `SecretsManagerReadWrite` to a role.

## Azure Key Vault (SM-08)

- RBAC mode, not access policies. Access policies cannot scope to one secret and anyone with `Microsoft.KeyVault/vaults/write` (Contributor) can grant themselves access.
- One vault per application per environment. Vaults are free; the blast radius of a shared vault is not.
- Purge protection on. It cannot be turned off later, which is the point.
- Public network access disabled, private endpoint, and the firewall bypass for trusted Microsoft services only if something needs it.

```bash
az keyvault create -n kv-payments-prod -g rg-payments-prod -l westeurope \
  --enable-rbac-authorization true --enable-purge-protection true \
  --retention-days 90 --public-network-access Disabled

az role assignment create --role "Key Vault Secrets User" \
  --assignee-object-id "$APP_MI_OBJECT_ID" --assignee-principal-type ServicePrincipal \
  --scope "$(az keyvault show -n kv-payments-prod --query id -o tsv)/secrets/psp-api-key"
```

## GCP Secret Manager (SM-09)

Grant `roles/secretmanager.secretAccessor` on the secret, not on the project. Project level accessor is the GCP equivalent of `Resource: "*"`.

```bash
gcloud secrets add-iam-policy-binding payments-db-password --project example-prod \
  --member serviceAccount:payments@example-prod.iam.gserviceaccount.com \
  --role roles/secretmanager.secretAccessor
```

Pin versions in production. `latest` means a bad value written by a rotation function reaches every instance on its next read. Either reference a version number that the deploy updates, or use version aliases and move the alias after a canary check.

Use user managed replication with explicit regions when data residency matters. Automatic replication picks the locations for you.

## Kubernetes (SM-10, SM-11)

Short version: Kubernetes Secrets are a delivery mechanism, not a store. Sync them from a real store, encrypt etcd with a KMS provider, and keep `list` and `watch` on secrets away from humans and most service accounts. Guide 07 has the details and manifests.

## SOPS (SM-12)

SOPS is the right answer when GitOps needs secrets in the repo. It encrypts values, leaves keys readable, and uses KMS for the data key, so access to decrypt is controlled by IAM.

Rules that keep it safe:

- Production files encrypt to a cloud KMS key that only the GitOps controller and break glass can decrypt with. Developers edit staging, not production.
- `encrypted_regex: ^(data|stringData)$` so metadata stays readable and diffs show which key changed.
- No catch all creation rule. A new environment needs a new rule, reviewed.
- CI fails on any file under a `secrets/` path that has no `sops` metadata block.

See [examples/sops/.sops.yaml](../examples/sops/.sops.yaml).

```bash
# CI check: every file under secrets/ is SOPS encrypted
fail=0
while IFS= read -r f; do
  if ! sops filestatus "$f" | grep -q '"encrypted":true'; then
    echo "NOT ENCRYPTED: $f"; fail=1
  fi
done < <(git ls-files 'deploy/*/secrets/*')
exit $fail
```
