# 07. Kubernetes secrets

Controls: SM-10, SM-11, SM-13, SM-14, SM-31, SM-34.

Kubernetes Secrets are base64 encoded objects in etcd. By default they are not encrypted at rest, anyone with `get` on secrets in a namespace can read them, and anyone who can create a pod in a namespace can mount any secret in it. Treat them as a delivery mechanism from a real store.

## Pick a delivery pattern (SM-10)

| Pattern | How it works | Good for | Watch out for |
| --- | --- | --- | --- |
| External Secrets Operator | Controller reads the external store and writes a Kubernetes Secret | Apps that expect a Secret, env vars, many secrets per app | The synced Secret is still in etcd; needs SM-11 |
| Secrets Store CSI driver | Pod mounts a volume; the driver fetches at mount time | Not creating a Kubernetes Secret at all | Fetch happens at pod start; rotation needs the rotation feature enabled |
| Vault Agent injector | Sidecar authenticates and renders templates to a shared volume | Vault users, dynamic secrets, templated config files | Extra container per pod |
| SOPS with Flux or Argo CD | Encrypted Secret manifests in Git, decrypted by the GitOps controller | Small teams, GitOps first | Rotation means a commit; access to decrypt is the controller's KMS role |

Pick one per cluster as the default. Mixing all four makes reviews hard.

[examples/kubernetes/external-secret.yaml](../examples/kubernetes/external-secret.yaml) and [examples/kubernetes/secret-provider-class.yaml](../examples/kubernetes/secret-provider-class.yaml) have working manifests.

### ESO: namespaced stores, not one ClusterSecretStore

A single `ClusterSecretStore` with an IAM role that can read every secret lets any team that can create an `ExternalSecret` in their namespace read any other team's secret by naming it. Use a namespaced `SecretStore` per team, each with its own identity scoped to that team's paths (SM-14). If you need a `ClusterSecretStore`, restrict which namespaces may use it with `spec.conditions`.

## Encrypt etcd and lock down reads (SM-11)

Managed clusters:

```bash
# EKS: since 2025, clusters on 1.28+ get default envelope encryption with an AWS owned key.
# Set your own KMS key so you control the key policy and can see decrypt calls.
aws eks describe-cluster --name example-prod --query 'cluster.encryptionConfig'
aws eks associate-encryption-config --cluster-name example-prod \
  --encryption-config '[{"resources":["secrets"],"provider":{"keyArn":"arn:aws:kms:eu-west-1:111122223333:key/EXAMPLE"}}]'

# AKS: KMS etcd encryption with a Key Vault key
az aks update -g rg-example -n aks-example-prod --enable-azure-keyvault-kms \
  --azure-keyvault-kms-key-id "$KEY_ID" --azure-keyvault-kms-key-vault-network-access Private \
  --azure-keyvault-kms-key-vault-resource-id "$KV_ID"

# GKE: application layer secrets encryption
gcloud container clusters update example-prod --region europe-west1 \
  --database-encryption-key projects/example-prod/locations/europe-west1/keyRings/gke/cryptoKeys/etcd
```

Self managed: an `EncryptionConfiguration` with the `kms` v2 provider first and `identity` last, then rewrite every secret so the existing ones get encrypted:

```bash
kubectl get secrets --all-namespaces -o json | kubectl replace -f -
```

RBAC: who can read secrets is usually far more than anyone thinks. These find it:

```bash
# Every subject that can list secrets cluster wide
kubectl get clusterrolebindings -o json | jq -r '
  .items[] | . as $b | .subjects[]? | "\($b.roleRef.name) \(.kind)/\(.name)"' \
  | while read -r role subject; do
      kubectl get clusterrole "$role" -o json 2>/dev/null \
        | jq -e '.rules[] | select((.resources // []) | (index("secrets") or index("*"))) | select((.verbs // []) | (index("list") or index("watch") or index("*")))' >/dev/null \
        && echo "$role $subject"
    done

# Can a workload SA read secrets?
kubectl auth can-i --list --as=system:serviceaccount:payments:payments -n payments | grep -i secrets
```

Remember that `create pods` in a namespace is effectively read on every secret in it, because the pod can mount them. Same for `create` on deployments, jobs, and cronjobs.

## Workload identity, no keys in Secrets (SM-13)

The Secret that most often should not exist is the one holding a cloud key for the app. Use EKS Pod Identity or IRSA, AKS workload identity, or GKE Workload Identity Federation. The ESO example authenticates with IRSA; the CSI example with AKS workload identity.

## Mount as files (SM-31)

```yaml
volumes:
  - name: db
    secret:
      secretName: payments-db
      defaultMode: 0400
containers:
  - name: api
    volumeMounts:
      - name: db
        mountPath: /var/run/secrets/payments-db
        readOnly: true
```

Do not use `subPath` for secret mounts. Files mounted through `subPath` are not updated when the Secret changes, which silently breaks rotation (SM-34).

Set `automountServiceAccountToken: false` on pods that do not call the Kubernetes API. The service account token is a credential too.

## Things that are not secret management

- **Sealed Secrets** solves "secret in Git" but the controller's private key decrypts everything. Back it up like a tier 1 secret and rotate it.
- **Base64 in a Helm values file** is a plaintext secret in Git.
- **Opaque Secrets created with `kubectl create secret` by hand** are untracked, unrotated, and lost when the cluster is rebuilt. Find them:

```bash
kubectl get secrets -A -o json | jq -r '
  .items[]
  | select(.type == "Opaque")
  | select(.metadata.ownerReferences == null)
  | select((.metadata.labels // {}) | has("app.kubernetes.io/managed-by") | not)
  | "\(.metadata.namespace)/\(.metadata.name) created \(.metadata.creationTimestamp)"'
```
