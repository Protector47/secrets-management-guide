# 08. CI/CD and developer workstations

Controls: SM-36, SM-37, SM-38, SM-39, SM-40, SM-41, SM-42.

CI systems and laptops hold more production access than most production servers. They are also the two places attackers go first: a malicious dependency in a build, or an infostealer on a developer machine. The fix in both places is the same: stop storing long lived credentials there.

## OIDC from CI to cloud and Vault (SM-36)

GitHub Actions, GitLab CI, CircleCI, Buildkite, and Azure DevOps can all issue an OIDC token per job. Exchange it for short lived credentials. Then delete the stored keys.

[examples/github-actions/deploy-aws-oidc.yml](../examples/github-actions/deploy-aws-oidc.yml) shows AWS, GCP, and Azure with SHA pinned actions. The trust side matters more than the workflow side (SM-15):

```json
{
  "Effect": "Allow",
  "Principal": { "Federated": "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com" },
  "Action": "sts:AssumeRoleWithWebIdentity",
  "Condition": {
    "StringEquals": {
      "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
      "token.actions.githubusercontent.com:sub": "repo:Protector47/example-app:environment:production"
    }
  }
}
```

Pinning `sub` to an environment means only jobs that passed the environment's protection rules get the role. Pinning to `ref:refs/heads/main` works too, but a job on main without an environment gets in.

For Vault, use the JWT auth method with `bound_claims` on `repository` and `environment` (guide 03).

Find stored keys to remove:

```bash
for repo in $(gh repo list Protector47 --limit 500 --json nameWithOwner -q '.[].nameWithOwner'); do
  gh secret list --repo "$repo" --json name -q '.[].name' 2>/dev/null \
    | grep -E 'AWS_SECRET|AWS_ACCESS|AZURE_CLIENT_SECRET|GCP_SA_KEY|GOOGLE_CREDENTIALS|SERVICE_ACCOUNT' \
    | sed "s|^|$repo |"
done
```

## Environments and untrusted code (SM-37)

Repository secrets are available to every workflow on every branch. Anyone who can push a branch can add a step that sends them to their server. Put production secrets and OIDC trust behind an environment:

- Deployment branches: `main` and release tags only.
- Required reviewers for production.
- No self review for the person who triggered the run.

`pull_request_target` and `workflow_run` run with the base repo's secrets. If such a workflow checks out the PR head and runs its code (build, test, install), the PR author gets your secrets. Either do not check out the PR code in those workflows, or split into an unprivileged job that builds and a privileged job that only consumes artifacts, treating them as untrusted data.

## Pin actions to SHAs (SM-38)

A tag can be moved. In March 2025 the `tj-actions/changed-files` tags were repointed to a commit that dumped runner memory, secrets included, into build logs. Repos that pinned to a SHA were not affected.

```yaml
- uses: aws-actions/configure-aws-credentials@dc15517bef6b1d2dbba9c6871a971c61ecfbc08e # v6.3.2
```

Let Dependabot or Renovate keep the pins current; both understand the comment. Set `permissions:` at the workflow level to `{}` or `contents: read` and grant more per job.

Check a repo:

```bash
grep -rhoE 'uses: [^ ]+' .github/workflows | grep -vE '@[0-9a-f]{40}$' | grep -v 'uses: \./'
```

## Build logs, artifacts, images (SM-39)

```dockerfile
# Wrong: the token is in the image history forever
ARG NPM_TOKEN
RUN echo "//registry.npmjs.org/:_authToken=${NPM_TOKEN}" > .npmrc && npm ci

# Right: BuildKit secret mount, not stored in any layer
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci
```

```bash
docker buildx build --secret id=npmrc,src="$HOME/.npmrc" -t app:1.4.2 .
```

In CI steps:

- Mask any value you fetch at run time: `echo "::add-mask::$value"` before anything else touches it.
- No `set -x` in steps that handle secrets. It prints expanded variables.
- Write secrets to `$RUNNER_TEMP` with `umask 077` and delete them in an `if: always()` step.
- Do not upload workspace directories as artifacts without checking for `.env`, `.npmrc`, kubeconfigs, and credential files.

## Laptops (SM-40)

What infostealers grab, and what to do instead:

| File | Replace with |
| --- | --- |
| `~/.aws/credentials` with access keys | `aws configure sso`, `sso_session` profiles, 8 to 12 hour sessions |
| `~/.config/gcloud/legacy_credentials`, SA key files | `gcloud auth login`, service account impersonation with `--impersonate-service-account` |
| `~/.azure` with SP secrets | `az login` as the user, PIM for elevation |
| `~/.kube/config` with client certs or static tokens | exec plugins (`aws eks get-token`, `kubelogin`, `gke-gcloud-auth-plugin`) |
| `.env` with production values | Local dev uses non production credentials, injected at run time |
| `~/.ssh/id_*` used for production hosts | SSH certificates (guide 04) or session manager |

An MDM script can report on these weekly. Report counts per team, not names, and follow up with teams.

## Local secrets at run time (SM-41)

```bash
# 1Password: .env holds op:// references, values are injected into the process only
cat .env
# DATABASE_URL="op://dev-payments/postgres-local/url"
op run --env-file=.env -- npm run dev

# SOPS encrypted env file for the team's dev environment
sops exec-env secrets/dev.enc.env 'npm run dev'

# AWS: no keys on disk at all
aws-vault exec payments-dev -- terraform plan
```

Pasting secrets into chat tools, tickets, and AI assistants is a leak. Share secrets through the password manager or the store, never by message.

## Device posture (SM-42)

Gate the secret stores and cloud consoles on a compliant device through Conditional Access, an identity aware proxy, or device trust in the IdP. Unmanaged devices should be blocked, not warned. Test it every quarter by trying from an unmanaged device.
