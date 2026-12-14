# Leaked secret runbook

Use when a secret is found where it should not be: a commit, a log, a ticket, a chat message, a public paste, a scanner alert, or a vendor notification. Controls: SM-49, SM-50, SM-51.

Order matters. **Revoke first, investigate second, clean up last.** Rewriting Git history before the credential is dead does nothing for you.

## 0. Open the incident (5 minutes)

- [ ] Incident channel and ticket created. Incident lead named.
- [ ] Record: where it was found, who found it, first exposure time (commit time, log time), whether the location is public.
- [ ] Do not paste the secret into the ticket or chat. Use the store path or the first 4 characters.
- [ ] Find the inventory row. If there is none, that is a finding; keep going.

## 1. Contain (target: 30 minutes for tier 1)

- [ ] Revoke or rotate at the issuer. Use the rotation runbook if there is one, but skip the overlap wait if the leak is public.

| Secret type | Revoke |
| --- | --- |
| AWS access key | `aws iam update-access-key --access-key-id AKIA_EXAMPLE --status Inactive --user-name USER`, then delete after investigation |
| AWS STS session | Attach a deny policy with `aws:TokenIssueTime` condition to the role (revoke older sessions in the console) |
| GCP service account key | `gcloud iam service-accounts keys disable KEY_ID --iam-account SA_EMAIL` |
| Azure client secret | `az ad app credential delete --id APP_ID --key-id KEY_ID` |
| Vault token or lease | `vault token revoke -accessor ACCESSOR`, `vault lease revoke -prefix database/creds/ROLE` |
| GitHub token | Revoke in the token settings or via the org's PAT management. For app keys, delete the key in the app settings |
| Database password | Rotate via the store, then `SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE usename = 'USER';` |
| SaaS API key | Vendor dashboard. Ask the vendor for access logs for the key |
| Signing key (JWT, webhook) | Publish the new key, stop accepting the old `kid`, force token refresh |

- [ ] Verify the old value is rejected. Write down the command and output.
- [ ] If the secret lived in a public place, assume it was used.

## 2. Investigate (same day)

- [ ] Pull issuer logs for the credential **from its creation date** to revocation, not just from the leak time.
- [ ] Look for source IPs and ASNs you do not own, unusual regions, unusual APIs (`ListSecrets`, `GetSecretValue`, `CreateAccessKey`, `CreateUser`, `AssumeRole`).
- [ ] Look for persistence: new IAM users or keys, new OAuth apps or app credentials, SSH keys, deploy keys, webhooks, CI secrets, new federation trusts.
- [ ] Check what data the credential could reach and whether it was read. Bring in privacy and legal if customer data was reachable.
- [ ] Record the result even if nothing was found.

## 3. Clean up (after containment)

- [ ] Remove the value from the source: delete the log lines, edit the ticket, delete the chat message.
- [ ] Git, if needed: `git filter-repo --replace-text replacements.txt`, force push, ask everyone to re-clone. For GitHub, ask Support to remove cached views and PR refs.
- [ ] Add the fingerprint to `.gitleaksignore` with the incident id, only once the secret is revoked.

## 4. Fix the cause (within 2 weeks)

- [ ] Why did the secret exist in a form that could leak? Can this be replaced with workload identity or a dynamic secret (SM-13, SM-23)?
- [ ] Why did pre-commit or push protection not catch it (SM-43, SM-44)? Add a custom rule if the format was unknown.
- [ ] Update the inventory row and the rotation runbook.

## Contacts

| Role | Name | Out of hours |
| --- | --- | --- |
| Security on call | | |
| Cloud platform on call | | |
| Payments lead (PSP keys) | | |
| Identity admin | | |
