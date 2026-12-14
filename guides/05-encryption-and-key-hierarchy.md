# 05. Encryption and key hierarchy

Controls: SM-26, SM-27, SM-28, SM-29.

Secrets stores protect secrets. Encryption keys protect everything else, and they are also secrets. This guide covers how keys should be arranged so that one leaked value does not decrypt the whole system, and so you can rotate without re-encrypting terabytes.

## The hierarchy (SM-26)

```text
Root key (KMS or HSM, never leaves it)
  |
  +-- Key encryption key per system or tenant (KMS key, or Vault transit key)
        |
        +-- Data encryption key per object, file, or record batch (generated, used once or briefly)
              |
              +-- Ciphertext stored with the wrapped DEK next to it
```

This is envelope encryption. The app asks KMS to generate a data key, gets back a plaintext copy and a wrapped copy, encrypts with the plaintext copy, throws it away, and stores the wrapped copy with the ciphertext. To decrypt, it sends the wrapped key to KMS. Every decrypt is an authorized, logged KMS call.

What this buys you:

- No key material in config, env vars, or the secret store.
- Revoking the app's `kms:Decrypt` stops decryption immediately.
- Rotating the KEK in KMS does not require re-encrypting data. Old versions stay available for decrypt.
- Per tenant KEKs let you crypto shred one tenant by scheduling deletion of their key.

What to look for in code reviews:

```bash
# raw symmetric crypto with keys from config is the smell
git grep -nE 'AES\.new|Cipher\.getInstance\("AES|createCipheriv|aes\.NewCipher' -- '*.py' '*.java' '*.js' '*.ts' '*.go'
git grep -nE '(ENCRYPTION|AES|CRYPTO)_KEY' -- '*.env*' '*.yaml' '*.yml' '*.json' '*.properties'
```

Prefer a library that does envelope encryption for you and gets the details right (nonces, AEAD, key IDs in the ciphertext): Google Tink with a KMS backed keyset, the AWS Encryption SDK, or Vault transit. Do not write your own wrapper around AES-GCM unless someone on the team can explain nonce reuse limits without looking them up.

### Vault transit

Transit is envelope encryption as a service. The app sends plaintext, gets ciphertext with a key version prefix (`vault:v3:...`). The key cannot be exported if you create it that way:

```bash
vault write -f transit/keys/payments-pii type=aes256-gcm96
vault write transit/keys/payments-pii/config exportable=false allow_plaintext_backup=false \
  deletion_allowed=false auto_rotate_period=2160h

# rewrap old ciphertext to the latest key version without seeing plaintext
vault write transit/rewrap/payments-pii ciphertext="vault:v1:..."
```

Set `min_decryption_version` after rewrapping so old key versions stop working.

## Separate admins from users (SM-27)

The person who can change a key policy should not be the person who can decrypt with it. Otherwise "only the app can decrypt" really means "the app and anyone with admin".

AWS key policy shape:

```json
{
  "Statement": [
    {
      "Sid": "KeyAdmins",
      "Effect": "Allow",
      "Principal": { "AWS": "arn:aws:iam::111122223333:role/kms-admin" },
      "Action": ["kms:Create*", "kms:Describe*", "kms:Enable*", "kms:List*", "kms:Put*",
                 "kms:Update*", "kms:Revoke*", "kms:Get*", "kms:TagResource", "kms:UntagResource"],
      "Resource": "*"
    },
    {
      "Sid": "SecretsManagerUseOnly",
      "Effect": "Allow",
      "Principal": { "AWS": "arn:aws:iam::111122223333:role/payments-api-prod" },
      "Action": ["kms:Decrypt"],
      "Resource": "*",
      "Condition": {
        "StringEquals": {
          "kms:ViaService": "secretsmanager.eu-west-1.amazonaws.com",
          "kms:EncryptionContext:SecretARN": "arn:aws:secretsmanager:eu-west-1:111122223333:secret:prod/payments/db-AbCdEf"
        }
      }
    }
  ]
}
```

Notice the admin statement has no `kms:Decrypt`, `kms:ScheduleKeyDeletion`, or `kms:DisableKey`. Keep deletion and disable in a break glass role. The account root statement that AWS adds by default (`arn:aws:iam::ACCOUNT:root` with `kms:*`) delegates to IAM; if you keep it, make sure no IAM policy grants `kms:Decrypt` on `*`.

Azure: `Key Vault Crypto Officer` manages keys, `Key Vault Crypto User` or `Key Vault Crypto Service Encryption User` uses them. GCP: `roles/cloudkms.admin` versus `roles/cloudkms.cryptoKeyEncrypterDecrypter`. Check for principals holding both:

```bash
gcloud kms keys get-iam-policy secrets-key --keyring prod --location europe-west1 --format=json \
  | jq -r '[.bindings[] | {role, m: .members[]}] | group_by(.m)[] | select(length > 1) | .[0].m'
```

## Rotation and deletion protection (SM-28)

```bash
aws kms enable-key-rotation --key-id alias/example-prod-secrets --rotation-period-in-days 365
gcloud kms keys update secrets-key --keyring prod --location europe-west1 \
  --rotation-period=90d --next-rotation-time="$(date -u -d '+90 days' +%Y-%m-%dT%H:%M:%SZ)"
az keyvault key rotation-policy update --vault-name kv-example-prod --name payments-kek \
  --value '{"lifetimeActions":[{"trigger":{"timeAfterCreate":"P90D"},"action":{"type":"Rotate"}}],"attributes":{"expiryTime":"P2Y"}}'
```

Key deletion is the most destructive thing an attacker with admin can do, and it is a ransomware technique in cloud environments. The waiting period is your window. Alert on `ScheduleKeyDeletion` and `DisableKey` (AWS), `DestroyCryptoKeyVersion` (GCP), and key delete or purge (Azure) and treat every one as an incident until explained.

## Customer managed keys for tier 1 stores (SM-29)

Provider managed keys are fine for most data. For the store that holds tier 1 secrets, a customer managed key gives you: a key policy you control, the ability to cut off access during an incident by disabling the key, and CloudTrail or audit entries for every decrypt.

```bash
gcloud secrets create payments-db-password --project example-prod \
  --replication-policy=user-managed --locations=europe-west1 \
  --kms-key-name=projects/example-prod/locations/europe-west1/keyRings/secrets/cryptoKeys/sm-prod
```

The trade off: if the key is disabled or deleted, the secrets are gone too. That is why SM-28 and break glass (SM-52) matter.
