# 09. Repo scanning and prevention

Controls: SM-43, SM-44, SM-45.

This guide is about stopping secrets from entering repos you own and finding the ones already there. All commands here run against your own repositories, your own build output, and your own logs. Scanning other people's code or infrastructure for credentials is out of scope for this repo.

Three layers, each catching what the previous one missed:

| Layer | Where | Catches | Bypass |
| --- | --- | --- | --- |
| Pre-commit hook | Developer machine | Secrets before they exist in any commit | `--no-verify`, hook not installed |
| Push protection | Git server | Known token formats at push time | Bypass with a reason (logged) |
| CI scan | Pull request and scheduled | Custom formats, history, things pushed before the controls existed | None if required |

## Pre-commit with gitleaks (SM-43)

Copy [examples/pre-commit/.pre-commit-config.yaml](../examples/pre-commit/.pre-commit-config.yaml) and [examples/gitleaks/.gitleaks.toml](../examples/gitleaks/.gitleaks.toml) into the repo root.

```bash
pipx install pre-commit
pre-commit install
pre-commit run --all-files
```

The hook runs `gitleaks git --pre-commit --staged --redact`, so it only looks at what you are about to commit and never prints the value.

The custom rules are the part most teams skip and the part that matters most. The default rules know AWS, GitHub, Stripe, Slack, and hundreds of other public formats. They do not know your internal API tokens, your webhook secret format, or your database URLs. If you issue tokens, give them a prefix (`exa_live_`, `exa_test_`) so they are easy to detect, then add a rule:

```toml
[[rules]]
id = "example-internal-api-token"
description = "Internal API token issued by the platform team"
regex = '''\bexa_(?:live|test)_[A-Za-z0-9]{32}\b'''
keywords = ["exa_live_", "exa_test_"]
```

`keywords` is a fast pre-filter; gitleaks only runs the regex on content containing one of them. Always set it.

Test a rule before you rely on it:

```bash
mkdir -p /tmp/rule-test && cd /tmp/rule-test
python3 -c "print('t = \"exa_live_' + 'Ab3dEf6hIj9kLm2nOp5qRs8tUv1wXy4z' + '\"')" > sample.txt
gitleaks dir --config /path/to/.gitleaks.toml --no-banner -v .
```

Rolling out to many repos: put the config in a template repo, and open a PR per repo with a script. Track adoption with:

```bash
for r in $(gh repo list Protector47 --limit 500 --no-archived --json name -q '.[].name'); do
  if gh api "repos/Protector47/$r/contents/.pre-commit-config.yaml" --jq .content 2>/dev/null | base64 -d | grep -q gitleaks; then
    echo "yes $r"; else echo "no  $r"; fi
done
```

## Push protection and CI (SM-44)

Turn on secret scanning and push protection for every repo:

```bash
gh api -X PATCH repos/Protector47/example-app \
  -f 'security_and_analysis[secret_scanning][status]=enabled' \
  -f 'security_and_analysis[secret_scanning_push_protection][status]=enabled'
```

For organizations, set it in the org security configuration so new repos get it automatically.

Push protection can be bypassed with a reason ("false positive", "used in tests", "will fix later"). Review bypasses weekly. "Will fix later" means a live secret is in the repo now:

```bash
gh api repos/Protector47/example-app/secret-scanning/alerts \
  --jq '.[] | select(.push_protection_bypassed == true) | [.number, .secret_type, .push_protection_bypassed_by.login, .state] | @tsv'
```

In CI, [examples/github-actions/secret-scan.yml](../examples/github-actions/secret-scan.yml) runs trufflehog on each pull request and gitleaks on the full history weekly. trufflehog's verification checks whether a found credential is live by calling the issuer's API. Only use verification on your own repos, where the credentials are yours.

When you first turn on history scanning in an old repo you will get findings. Triage them in this order:

1. Live and production: follow the [leaked secret runbook](../templates/leaked-secret-runbook.md).
2. Live and non production: rotate this week.
3. Dead (revoked, expired, issuer gone): confirm it is dead, then add the fingerprint to `.gitleaksignore`.
4. False positive: add the fingerprint to `.gitleaksignore`, or tighten the rule.

Do not rewrite history for dead secrets. It breaks every clone and gains nothing.

## Keep allowlists honest (SM-45)

The way scanning programs decay is through allowlists. Someone adds `paths = ['''test''']` to stop a noisy rule and from then on nothing in any test directory is scanned, including the `test_integration.py` that holds the real staging password.

Rules:

- Prefer `.gitleaksignore` fingerprints (`commit:file:rule-id:line`) for individual findings. They ignore that exact finding and nothing else.
- Allowlist regexes match placeholder values (`changeme`, all zeros), not directories.
- Path allowlists are for generated files with high entropy that are not secrets (lock files, `go.sum`).
- `.gitleaks.toml` and `.gitleaksignore` are in CODEOWNERS for the security team.

```text
# .github/CODEOWNERS
/.gitleaks.toml      @Protector47/security
/.gitleaksignore     @Protector47/security
/.pre-commit-config.yaml @Protector47/security
```

## Beyond Git

The same scanners work on other things you own and produce:

```bash
# Your build output before publishing
gitleaks dir --redact ./dist

# Your own container image before pushing
trufflehog docker --image registry.example.com/app:1.4.2 --only-verified

# Exported logs from your own systems (SM-30)
gitleaks dir --redact ./exported-logs/
```
