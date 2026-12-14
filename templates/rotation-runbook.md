# Rotation runbook: SECRET_NAME

Copy this file per secret that cannot rotate automatically, or per class of secret (for example "Postgres app users"). Link it from the inventory row. Controls: SM-18, SM-19, SM-22.

## Facts

| Field | Value |
| --- | --- |
| Secret | `prod/payments/psp-api-key` |
| Store and path | AWS Secrets Manager, `eu-west-1` |
| Tier | 1 |
| Owner | payments team, `a.khan@example.com` |
| Second approver | `s.ali@example.com` |
| Issuer | Payment service provider dashboard, API key settings |
| Who can issue a new value | Payments leads with the PSP admin role (2 people) |
| Consumers | `payments-api` (ECS), `payments-worker` (ECS) |
| How consumers read it | Fetch at start, re-fetch on HTTP 401 from the PSP |
| Overlap supported | Yes, the PSP allows two active keys |
| Interval | 90 days, plus on any suspected exposure |

## Before you start

- [ ] Change ticket open and approved by the second approver.
- [ ] Check the dashboards for `payments-api` error rate and PSP 401 count. Note the baseline.
- [ ] Confirm you can roll back: the old key stays active until step 6.

## Steps

1. Create the new key at the issuer. Name it with the date, for example `prod-2026-12-14`. Do not paste it anywhere except the store.
2. Write it as a new version without moving the current label yet:

   ```bash
   aws secretsmanager put-secret-value --secret-id prod/payments/psp-api-key \
     --secret-string file://new-key.json --version-stages AWSPENDING
   shred -u new-key.json
   ```

3. Test the pending version from a staging task or a one off task in prod that only calls the PSP health endpoint.
4. Promote it:

   ```bash
   aws secretsmanager update-secret-version-stage --secret-id prod/payments/psp-api-key \
     --version-stage AWSCURRENT --move-to-version-id NEW_VERSION_ID \
     --remove-from-version-id OLD_VERSION_ID
   ```

5. Roll the consumers (`aws ecs update-service --force-new-deployment`) or wait for the re-fetch. Watch the PSP 401 count for 15 minutes. It must stay at baseline.
6. Revoke the old key at the issuer.
7. Prove it is dead: a request signed with the old key returns 401.
8. Update the inventory row: `last_rotated`, `expires`.

## Rollback

Before step 6: move `AWSCURRENT` back to the old version id and roll consumers. After step 6 there is no rollback; issue another key and repeat from step 2.

## Notes from previous runs

- 2026-10-02: `payments-worker` cached the key for the process lifetime. Fixed to re-fetch on 401 (SM-34).
