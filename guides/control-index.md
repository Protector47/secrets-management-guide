# Control index

Generated from `controls/*.yaml` by `scripts/build_index.py`. Do not edit by hand.

| ID | Domain | Severity | Control | Guide |
| --- | --- | --- | --- | --- |
| SM-01 | Inventory and ownership | high | Keep one inventory of every secret with owner, system, store, and rotation method | [01-inventory-and-ownership.md](01-inventory-and-ownership.md) |
| SM-02 | Inventory and ownership | medium | Tag every secret in the store with owner, environment, and data classification | [01-inventory-and-ownership.md](01-inventory-and-ownership.md) |
| SM-03 | Inventory and ownership | medium | Classify secrets by blast radius and set rotation and access rules per tier | [01-inventory-and-ownership.md](01-inventory-and-ownership.md) |
| SM-04 | Inventory and ownership | high | Remove orphaned secrets and credentials unused for 90 days | [01-inventory-and-ownership.md](01-inventory-and-ownership.md) |
| SM-05 | Secret stores | critical | Store production secrets only in an approved secret store, never in code, images, or plain config | [02-secret-stores.md](02-secret-stores.md) |
| SM-06 | Secret stores | critical | Run Vault with auto unseal, integrated storage, TLS, and no long lived root token | [02-secret-stores.md](02-secret-stores.md) |
| SM-07 | Secret stores | high | Restrict AWS Secrets Manager secrets with resource policies, a customer managed KMS key, and no public access | [02-secret-stores.md](02-secret-stores.md) |
| SM-08 | Secret stores | high | Run Azure Key Vault in RBAC mode with purge protection, private endpoint, and one vault per app per environment | [02-secret-stores.md](02-secret-stores.md) |
| SM-09 | Secret stores | high | Grant GCP Secret Manager access per secret, not per project, and pin versions in production | [02-secret-stores.md](02-secret-stores.md) |
| SM-10 | Secret stores | high | Sync Kubernetes secrets from an external store with External Secrets Operator or the Secrets Store CSI driver | [02-secret-stores.md](02-secret-stores.md) |
| SM-11 | Secret stores | high | Encrypt Kubernetes Secrets at rest in etcd with a KMS provider and restrict who can read them | [02-secret-stores.md](02-secret-stores.md) |
| SM-12 | Secret stores | medium | Use SOPS with cloud KMS or age for secrets that must live in Git, with creation rules per environment | [02-secret-stores.md](02-secret-stores.md) |
| SM-13 | Access and workload identity | critical | Use workload identity instead of static cloud keys for every workload that runs on a cloud platform | [03-workload-identity-and-access.md](03-workload-identity-and-access.md) |
| SM-14 | Access and workload identity | high | Scope secret read access to one workload identity per secret path, with no wildcards in production | [03-workload-identity-and-access.md](03-workload-identity-and-access.md) |
| SM-15 | Access and workload identity | critical | Bind Vault and cloud trust to specific workload attributes, not just the issuer | [03-workload-identity-and-access.md](03-workload-identity-and-access.md) |
| SM-16 | Access and workload identity | high | Issue short lived tokens with TTLs measured in minutes or hours, and cap max TTL | [03-workload-identity-and-access.md](03-workload-identity-and-access.md) |
| SM-17 | Access and workload identity | high | Separate human access to secret values from workload access and require approval for production reads | [03-workload-identity-and-access.md](03-workload-identity-and-access.md) |
| SM-18 | Rotation and expiry | high | Automate rotation for every tier 1 secret that the issuer supports | [04-rotation-and-dynamic-secrets.md](04-rotation-and-dynamic-secrets.md) |
| SM-19 | Rotation and expiry | high | Rotate with two valid credentials so rotation never causes an outage | [04-rotation-and-dynamic-secrets.md](04-rotation-and-dynamic-secrets.md) |
| SM-20 | Rotation and expiry | medium | Set an expiry date on every secret, key, and token, and alert before it hits | [04-rotation-and-dynamic-secrets.md](04-rotation-and-dynamic-secrets.md) |
| SM-21 | Rotation and expiry | medium | Rotate shared and human known secrets when someone with access leaves the team | [04-rotation-and-dynamic-secrets.md](04-rotation-and-dynamic-secrets.md) |
| SM-22 | Rotation and expiry | medium | Prove rotation works by rotating every tier 1 secret at least once per quarter | [04-rotation-and-dynamic-secrets.md](04-rotation-and-dynamic-secrets.md) |
| SM-23 | Dynamic secrets | high | Issue database credentials on demand with Vault dynamic roles or cloud IAM database auth | [04-rotation-and-dynamic-secrets.md](04-rotation-and-dynamic-secrets.md) |
| SM-24 | Dynamic secrets | high | Replace static SSH keys and cloud keys for humans with short lived certificates and federated sessions | [04-rotation-and-dynamic-secrets.md](04-rotation-and-dynamic-secrets.md) |
| SM-25 | Dynamic secrets | medium | Revoke dynamic leases when the consumer is decommissioned and on incident | [04-rotation-and-dynamic-secrets.md](04-rotation-and-dynamic-secrets.md) |
| SM-26 | Encryption and KMS key hierarchy | high | Use envelope encryption with a documented key hierarchy from KMS or HSM root to data keys | [05-encryption-and-key-hierarchy.md](05-encryption-and-key-hierarchy.md) |
| SM-27 | Encryption and KMS key hierarchy | high | Separate KMS key administrators from key users and restrict key policies to named principals | [05-encryption-and-key-hierarchy.md](05-encryption-and-key-hierarchy.md) |
| SM-28 | Encryption and KMS key hierarchy | medium | Enable automatic rotation on customer managed keys and protect them from deletion | [05-encryption-and-key-hierarchy.md](05-encryption-and-key-hierarchy.md) |
| SM-29 | Encryption and KMS key hierarchy | medium | Use customer managed keys for secret stores that hold tier 1 secrets | [05-encryption-and-key-hierarchy.md](05-encryption-and-key-hierarchy.md) |
| SM-30 | Application handling | critical | Never write secrets to logs, traces, metrics, error messages, or crash reports | [06-application-handling.md](06-application-handling.md) |
| SM-31 | Application handling | medium | Prefer mounted files or a runtime fetch over environment variables for secrets | [06-application-handling.md](06-application-handling.md) |
| SM-32 | Application handling | critical | Keep secrets out of config files committed with the app and out of client side bundles | [06-application-handling.md](06-application-handling.md) |
| SM-33 | Application handling | medium | Limit how long secrets sit in process memory and never serialize them | [06-application-handling.md](06-application-handling.md) |
| SM-34 | Application handling | medium | Reload secrets without a restart and fail closed when the store is unavailable | [06-application-handling.md](06-application-handling.md) |
| SM-35 | Application handling | high | Do not pass secrets in URLs, query strings, or command line arguments | [06-application-handling.md](06-application-handling.md) |
| SM-36 | CI/CD secrets | critical | Use OIDC federation from CI to cloud and Vault instead of stored cloud credentials | [08-cicd-and-workstations.md](08-cicd-and-workstations.md) |
| SM-37 | CI/CD secrets | high | Scope CI secrets to protected environments with required reviewers and branch rules | [08-cicd-and-workstations.md](08-cicd-and-workstations.md) |
| SM-38 | CI/CD secrets | high | Pin third party actions and build steps to full commit SHAs in jobs that touch secrets | [08-cicd-and-workstations.md](08-cicd-and-workstations.md) |
| SM-39 | CI/CD secrets | high | Keep secrets out of build logs, artifacts, caches, and image layers | [08-cicd-and-workstations.md](08-cicd-and-workstations.md) |
| SM-40 | Developer workstations | high | No long lived production credentials on developer laptops | [08-cicd-and-workstations.md](08-cicd-and-workstations.md) |
| SM-41 | Developer workstations | medium | Load local development secrets from a password manager or the store at run time, not from plaintext files | [08-cicd-and-workstations.md](08-cicd-and-workstations.md) |
| SM-42 | Developer workstations | medium | Require full disk encryption, screen lock, and EDR on machines that access secret stores | [08-cicd-and-workstations.md](08-cicd-and-workstations.md) |
| SM-43 | Pre-commit and scanning of your own repos | high | Block secrets before commit with a gitleaks pre-commit hook in every repo you own | [09-repo-scanning-and-prevention.md](09-repo-scanning-and-prevention.md) |
| SM-44 | Pre-commit and scanning of your own repos | high | Enable push protection and run a full history scan in CI on your own repos | [09-repo-scanning-and-prevention.md](09-repo-scanning-and-prevention.md) |
| SM-45 | Pre-commit and scanning of your own repos | medium | Keep scanner allowlists narrow, reviewed, and tied to fingerprints | [09-repo-scanning-and-prevention.md](09-repo-scanning-and-prevention.md) |
| SM-46 | Monitoring and audit | high | Log every secret read and admin action, ship it centrally, and alert on human reads of tier 1 secrets | [10-monitoring-incident-response-break-glass.md](10-monitoring-incident-response-break-glass.md) |
| SM-47 | Monitoring and audit | high | Alert on secret store configuration changes, policy changes, and mass reads | [10-monitoring-incident-response-break-glass.md](10-monitoring-incident-response-break-glass.md) |
| SM-48 | Monitoring and audit | medium | Review secret store access and policies quarterly | [10-monitoring-incident-response-break-glass.md](10-monitoring-incident-response-break-glass.md) |
| SM-49 | Leaked secret incident response | critical | Revoke and rotate a leaked secret first, clean up history second | [10-monitoring-incident-response-break-glass.md](10-monitoring-incident-response-break-glass.md) |
| SM-50 | Leaked secret incident response | high | Investigate use of a leaked credential across its full validity window | [10-monitoring-incident-response-break-glass.md](10-monitoring-incident-response-break-glass.md) |
| SM-51 | Leaked secret incident response | medium | Remove leaked secrets from Git history and caches only after rotation, and record the fingerprint | [10-monitoring-incident-response-break-glass.md](10-monitoring-incident-response-break-glass.md) |
| SM-52 | Break glass | high | Keep break glass access to secret stores sealed, split, tested, and alarmed | [10-monitoring-incident-response-break-glass.md](10-monitoring-incident-response-break-glass.md) |
| SM-53 | Break glass | medium | Track every exception to these controls with an owner, compensating control, and expiry | [10-monitoring-incident-response-break-glass.md](10-monitoring-incident-response-break-glass.md) |
