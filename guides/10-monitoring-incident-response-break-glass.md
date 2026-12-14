# 10. Monitoring, leaked secret response, and break glass

Controls: SM-46, SM-47, SM-48, SM-49, SM-50, SM-51, SM-52, SM-53.

## Audit logs (SM-46)

Turn these on before you need them. You cannot investigate reads that were not logged.

| Store | Log | Notes |
| --- | --- | --- |
| Vault | Audit devices (file, socket, syslog) | Enable two. If every audit device fails, Vault stops serving requests, by design |
| AWS Secrets Manager and KMS | CloudTrail management events | `GetSecretValue` and `Decrypt` are management events, logged by default in the trail; ship the trail to a log account |
| Azure Key Vault | Diagnostic setting, `AuditEvent` category | Not on by default. Send to Log Analytics and a storage account |
| GCP Secret Manager | Data Access audit logs, `DATA_READ` | Off by default. `AccessSecretVersion` is a data read |
| Kubernetes | API server audit log at `Metadata` level for secrets | Never log secrets at `Request` or `RequestResponse` level; the log would contain the values |

```bash
vault audit enable file file_path=/vault/audit/audit.log
vault audit enable -path=socket socket address=siem-forwarder.internal:9090 socket_type=tcp

az monitor diagnostic-settings create --name kv-audit --resource "$KV_ID" \
  --workspace "$LAW_ID" --logs '[{"category":"AuditEvent","enabled":true}]'
```

GCP, add to the project or org IAM policy:

```yaml
auditConfigs:
  - service: secretmanager.googleapis.com
    auditLogConfigs:
      - logType: DATA_READ
      - logType: ADMIN_READ
```

Vault audit logs HMAC the secret values, so they are safe to ship. The HMAC lets you check whether a specific known value was returned with `vault write sys/audit-hash/file input=VALUE`.

### Human reads of tier 1 secrets

Workloads read secrets constantly. Humans should almost never read production values. Alert on human reads.

Azure (KQL):

```kusto
AzureDiagnostics
| where ResourceProvider == "MICROSOFT.KEYVAULT" and OperationName == "SecretGet"
| where isnotempty(identity_claim_upn_s)   // user principals; workloads have no UPN
| project TimeGenerated, Resource, id_s, identity_claim_upn_s, CallerIPAddress
```

GCP (Logs Explorer):

```text
protoPayload.serviceName="secretmanager.googleapis.com"
protoPayload.methodName="google.cloud.secretmanager.v1.SecretManagerService.AccessSecretVersion"
protoPayload.authenticationInfo.principalEmail!~"gserviceaccount.com$"
```

AWS (CloudTrail Lake):

```sql
SELECT eventTime, userIdentity.arn, element_at(requestParameters, 'secretId') AS secret, sourceIPAddress
FROM EVENT_DATA_STORE_ID
WHERE eventName = 'GetSecretValue'
  AND userIdentity.arn LIKE '%AWSReservedSSO%'
  AND eventTime > date_add('day', -1, now())
```

## Configuration change alerts (SM-47)

| Event | Source |
| --- | --- |
| Audit device disabled, policy written, auth method enabled or tuned, `sys/generate-root` | Vault audit log, `request.path` |
| `PutResourcePolicy`, `DeleteResourcePolicy`, `DeleteSecret`, `RestoreSecret`, `RotateSecret` failures | CloudTrail, `secretsmanager.amazonaws.com` |
| `ScheduleKeyDeletion`, `DisableKey`, `PutKeyPolicy`, `CreateGrant` | CloudTrail, `kms.amazonaws.com` |
| `Microsoft.KeyVault/vaults/write`, role assignment on a vault, `SecretPurge`, `VaultDelete` | Azure Activity Log and AuditEvent |
| `SetIamPolicy` on secrets or keys, `DestroySecretVersion`, `DestroyCryptoKeyVersion` | GCP Admin Activity |
| One identity reading more than 20 distinct secrets in 10 minutes | Any of the above, aggregated |

The last one catches a dump script. Tune the threshold to your largest legitimate consumer (usually ESO or a config service).

## Quarterly access review (SM-48)

Export, review, remove, sign off. Store the exports as evidence. AWS IAM last accessed data shows which `secretsmanager` actions a role actually used:

```bash
job=$(aws iam generate-service-last-accessed-details --arn "$ROLE_ARN" --granularity ACTION_LEVEL --query JobId --output text)
aws iam get-service-last-accessed-details --job-id "$job" \
  --query "ServicesLastAccessed[?ServiceNamespace=='secretsmanager'].TrackedActionsLastAccessed"
```

## Leaked secret response (SM-49, SM-50, SM-51)

The full checklist is [templates/leaked-secret-runbook.md](../templates/leaked-secret-runbook.md). The principles:

1. **Revoke first (SM-49).** Public GitHub leaks are picked up by automated scrapers within minutes. Every minute spent on anything else first is a minute the credential is usable.
2. **Prove it is dead.** Use the old value once against the issuer and capture the rejection.
3. **Investigate the whole validity window (SM-50).** The leak you found may not be the first exposure. Pull logs from when the credential was created.
4. **Look for persistence.** A cloud key used by an attacker usually creates another key, user, or role trust within minutes. Revoking the original does not remove those.
5. **Clean up last (SM-51).** History rewrites, ticket edits, log deletions come after containment.

For AWS keys, start the investigation with:

```bash
aws cloudtrail lookup-events \
  --lookup-attributes AttributeKey=AccessKeyId,AttributeValue=AKIA_EXAMPLE \
  --start-time 2026-01-01T00:00:00Z --max-results 50 \
  --query 'Events[].[EventTime,EventName,EventSource]' --output text

# then, for persistence, look at write events in the account in the same window
aws cloudtrail lookup-events \
  --lookup-attributes AttributeKey=EventName,AttributeValue=CreateAccessKey \
  --start-time 2026-01-01T00:00:00Z --query 'Events[].[EventTime,Username]' --output text
```

`lookup-events` covers 90 days of management events. Beyond that, query your trail in the log account.

## Break glass (SM-52)

Break glass is how you get into the secret stores when normal access is broken: IdP outage, misconfigured policy, lost admin group. Without a tested path, people improvise during an outage and create a backdoor that stays.

What to have:

| Store | Break glass |
| --- | --- |
| Vault | Recovery key shares with named holders (3 of 5), `vault operator generate-root` procedure written down |
| AWS | Break glass IAM role in the security account, assumed by a user with a hardware MFA key, credentials in a safe |
| Azure | Two emergency access accounts excluded from Conditional Access except phishing resistant MFA, as Microsoft recommends |
| GCP | A break glass super admin with a hardware key, outside the IdP federation |
| KMS | Key admin and key deletion rights in the break glass role only |

Rules:

- Every use pages the security on call and opens an incident, even a test.
- Test twice a year: can the holders actually assemble, does the procedure work, does the alert fire.
- After every use or test: revoke the generated root token, rotate the break glass password, check that nothing was changed that should not have been.

```bash
# Vault break glass, with a quorum of recovery key holders
vault operator generate-root -init            # prints a nonce and OTP
vault operator generate-root -nonce=NONCE      # each holder, with their share
vault operator generate-root -decode=ENCODED -otp=OTP
# ... do the minimum needed, then:
vault token revoke -self
```

## Exceptions (SM-53)

Not everything can meet every control on day one. A vendor only supports static keys. A legacy app cannot reload. That is fine if the exception is written down, owned, compensated, and has an end date. Use [templates/exception-request.md](../templates/exception-request.md). Review open exceptions monthly and report the expired ones.
