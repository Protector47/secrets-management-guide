# 03. Workload identity and access

Controls: SM-13, SM-14, SM-15, SM-16, SM-17.

The best secret is the one you never created. Every major platform can now give a workload an identity that it proves with a short lived, platform signed token. Use that instead of a static key wherever the platform supports it (SM-13). What is left after that, a much smaller set of real secrets, is what the rest of this repo is about.

## Replace static cloud keys

| Workload runs on | Use | Not |
| --- | --- | --- |
| EC2, ECS, Lambda | Instance profile, task role, execution role | IAM user access keys |
| EKS | EKS Pod Identity (or IRSA on older clusters) | Node role shared by every pod, keys in a Secret |
| AKS | AKS workload identity with a user assigned managed identity | Service principal client secret |
| Azure VMs, App Service, Functions | Managed identity | Client secret in app settings |
| GKE | Workload Identity Federation for GKE | Service account JSON key in a Secret |
| Cloud Run, Cloud Functions | Service identity | JSON key |
| GitHub Actions, GitLab CI | OIDC federation (guide 08) | Stored cloud keys |
| On premises, other clouds | AWS IAM Roles Anywhere, GCP workload identity federation, Entra workload identity federation with an external IdP | Long lived keys copied over |

Block the old way so it does not come back:

```bash
# GCP: no new service account keys anywhere in the org
gcloud resource-manager org-policies enable-enforce \
  iam.disableServiceAccountKeyCreation --organization ORG_ID

# AWS: SCP that denies creating access keys except for an exception role
# (attach at the OU level)
cat <<'JSON'
{
  "Effect": "Deny",
  "Action": ["iam:CreateAccessKey", "iam:CreateUser"],
  "Resource": "*",
  "Condition": {
    "ArnNotLike": { "aws:PrincipalArn": "arn:aws:iam::*:role/iam-exception-admin" }
  }
}
JSON
```

Existing keys need a migration plan, not a big bang. Find them, find what uses them from CloudTrail (`userIdentity.accessKeyId`), move that consumer to a role, deactivate the key, wait two weeks, delete it. Anything that truly cannot move gets an exception with an expiry ([template](../templates/exception-request.md)).

## Narrow access to secrets (SM-14)

One workload, one path. In Vault, templated policies save you from writing a policy per service:

```hcl
# Each Kubernetes namespace reads only its own subtree.
path "secret/data/prod/{{identity.entity.aliases.auth_kubernetes_1a2b3c4d.metadata.service_account_namespace}}/*" {
  capabilities = ["read"]
}
```

Replace `auth_kubernetes_1a2b3c4d` with your mount accessor from `vault auth list`. For explicit per service policies see [examples/vault/payments-app.hcl](../examples/vault/payments-app.hcl).

Test the negative, not just the positive. A policy review that only checks "can payments read its secret" misses "can payments read orders' secret":

```bash
# Vault
vault token capabilities "$PAYMENTS_TOKEN" secret/data/prod/orders/db
# expect: deny

# AWS
aws iam simulate-principal-policy \
  --policy-source-arn arn:aws:iam::111122223333:role/payments-api-prod \
  --action-names secretsmanager:GetSecretValue \
  --resource-arns arn:aws:secretsmanager:eu-west-1:111122223333:secret:prod/orders/db-AbCdEf \
  --query 'EvaluationResults[].EvalDecision'
# expect: implicitDeny or explicitDeny
```

## Bind trust to the subject (SM-15)

Federation is only as narrow as the claim checks. These are the mistakes we see:

- Vault Kubernetes auth role with `bound_service_account_names=*`. Any pod in the namespace (or cluster, if namespaces is also `*`) gets the role.
- AWS trust policy for GitHub with `StringLike` on `repo:org/*`. Any repo in the org, including a fork PR workflow in some setups, can assume the deploy role.
- GCP workload identity pool provider with no `attribute_condition`. Any repo on github.com can get a token for your pool.
- Vault JWT role for CI with only `bound_audiences`. Every repo on the CI platform with that audience gets in.

Good bindings name the exact thing:

```bash
vault write auth/jwt/role/deploy-payments \
  role_type=jwt \
  user_claim=sub \
  bound_audiences=https://github.com/Protector47 \
  bound_claims_type=string \
  bound_claims='{"repository":"Protector47/payments","environment":"production"}' \
  token_policies=deploy-payments \
  token_ttl=15m token_max_ttl=30m
```

```bash
gcloud iam workload-identity-pools providers create-oidc github \
  --workload-identity-pool=ci --location=global --project=example-prod \
  --issuer-uri=https://token.actions.githubusercontent.com \
  --attribute-mapping='google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref' \
  --attribute-condition="assertion.repository=='Protector47/payments' && assertion.ref=='refs/heads/main'"
```

## Short TTLs (SM-16)

Shorter tokens mean a stolen token is useful for less time. Defaults are long: Vault's system max TTL is 32 days.

| Credential | Target TTL |
| --- | --- |
| Vault token for a workload | 1h, max 8h to 24h |
| Vault token for CI | 15m to 30m |
| Dynamic database credential | 1h to 24h |
| Cloud session for CI | 1h |
| Cloud session for humans | 1h to 12h |
| SSH certificate | 8h or less |

Set the cap on the mount too, so a role misconfiguration cannot exceed it:

```bash
vault auth tune -max-lease-ttl=24h kubernetes/
vault secrets tune -max-lease-ttl=24h database/
```

## Humans (SM-17)

Engineers should be able to see that a secret exists, who owns it, and when it was rotated, without seeing its value. Reading a production value is a privileged action:

- Azure: PIM eligible assignment for `Key Vault Secrets User` on the vault, with approval and a 2 hour max.
- AWS: a separate `secrets-reader-prod` permission set in IAM Identity Center, assigned through an access request tool with expiry.
- GCP: Privileged Access Manager entitlements, or IAM conditions with `request.time` for temporary grants.
- Vault: control groups (Enterprise) or a separate policy granted by a short lived token from an approval workflow.

Platform admins manage policies and stores. They do not need standing read on application secrets. Split the admin role so that `secretsmanager:PutResourcePolicy` and `GetSecretValue` are not in the same everyday role.
