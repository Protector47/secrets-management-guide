# 06. Application handling

Controls: SM-30, SM-31, SM-32, SM-33, SM-34, SM-35.

A secret store does nothing if the application prints the value into a log line. This guide is for the people writing the services. Most of it fits into a code review checklist at the end.

## Logs, traces, errors (SM-30)

Leaks through logs are more common than leaks through Git in the incidents we see, and they are harder to clean up because logs are copied to many systems.

Where it happens:

- HTTP client debug logging that prints request headers (`Authorization: Bearer ...`).
- ORM or driver debug mode that logs the connection string.
- Exception handlers that log the whole config object or the request.
- Tracing auto instrumentation that records headers or query strings as span attributes.
- Startup logs that print the effective configuration "for debugging".

Redact at the formatter, so every call site is covered:

```python
import logging
import re

SENSITIVE_KEYS = re.compile(r"(?i)(password|passwd|secret|token|api[_-]?key|authorization|cookie|set-cookie)")
BEARER = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9\-._~+/]+=*")


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, dict):
            record.args = {
                k: "[REDACTED]" if SENSITIVE_KEYS.search(str(k)) else v
                for k, v in record.args.items()
            }
        record.msg = BEARER.sub(r"\1[REDACTED]", str(record.msg))
        return True
```

Then test it. A unit test that logs a request with an `Authorization` header and asserts `[REDACTED]` appears catches the day someone swaps the logging library.

For OpenTelemetry, configure the collector to drop or hash sensitive attributes (`http.request.header.authorization`, `db.connection_string`) with the attributes or redaction processor, so a misconfigured service cannot ship them.

Check production logs on a schedule with the same scanner you use on repos:

```bash
gitleaks dir --redact --no-banner --report-format json --report-path log-findings.json ./exported-logs/
```

## Files over environment variables (SM-31)

Environment variables are convenient and leaky:

- Every child process inherits them, including the shell your debug command spawned.
- Crash reporters and APM agents collect them by default in some languages.
- Framework debug pages print them (Django `DEBUG`, Laravel Ignition, Spring Actuator `/env`).
- `docker inspect` and `kubectl describe pod` show inline values.
- `/proc/PID/environ` is readable by the same user.

Files on a tmpfs mount, read once, do not have those problems. Kubernetes secret volumes are tmpfs. Set `defaultMode: 0400` and run as a non root user so other processes in the pod cannot read them.

If you must use env vars (some vendors' SDKs only read env):

- Use `secretKeyRef` or ECS `secrets.valueFrom`, never inline `value:` in the manifest.
- Disable `/env` style endpoints and framework debug pages in production.
- Configure the crash reporter to scrub environment.

## Config files and client bundles (SM-32)

Commit references, not values:

```yaml
# application-prod.yml
datasource:
  url: jdbc:postgresql://payments-db.internal:5432/payments
  credentials-file: /var/run/secrets/payments-db/password   # mounted by ESO
psp:
  api-key-secret: arn:aws:secretsmanager:eu-west-1:111122223333:secret:prod/payments/psp-api-key
```

Anything compiled into a frontend or mobile app is public. Build variables with `NEXT_PUBLIC_`, `VITE_`, `REACT_APP_`, or `EXPO_PUBLIC_` prefixes end up in the JavaScript bundle. Only publishable keys designed for public use (Stripe publishable key, Firebase web config, Maps keys restricted by referrer) belong there. Scan the build output, not just the source, because a server variable can leak through a shared config module.

## Memory and serialization (SM-33)

You cannot fully control memory in managed languages, but you can stop the easy leaks:

- Wrap secrets in a type that does not print. pydantic `SecretStr`, a `Secret[T]` class with `toString()` returning `***` in Java or Kotlin, a struct with a custom `String()` and `MarshalJSON()` in Go.
- Do not put secrets into caches, session objects, job payloads, or anything else that gets serialized to Redis, a queue, or disk.
- Disable core dumps in production containers (`ulimit -c 0`, or `RLIMIT_CORE` in the runtime). Treat heap dumps from production as tier 1 data: encrypted, access logged, deleted after use.

```python
from pydantic import SecretStr
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    db_password: SecretStr

settings = Settings()
print(settings)                      # db_password=SecretStr('**********')
conn = connect(password=settings.db_password.get_secret_value())
```

## Reload and fail closed (SM-34)

Apps that read secrets once at startup turn every rotation into a deploy. Make reload cheap:

- Watch the mounted file (inotify, or check mtime every 30 seconds) and rebuild clients when it changes. Kubernetes updates secret volumes in place, typically within a minute or two of the Secret changing (not for `subPath` mounts).
- On an authentication failure from a downstream, re-read the secret once and retry once. That alone handles most rotation races.

Fail closed:

- No default credential values in code. `os.getenv("DB_PASSWORD", "postgres")` ships a working password to anyone who reads your repo.
- If the store or file is missing at startup, exit non zero with a clear error. Do not start in a degraded mode that skips authentication.

## URLs and command lines (SM-35)

Query strings are logged by load balancers, proxies, CDNs, and browsers. Command line arguments are visible in `ps`, `/proc/PID/cmdline`, shell history, and CI logs.

- Send tokens in the `Authorization` header.
- For webhooks, verify an HMAC signature header. Do not put a secret in the callback URL.
- For CLIs, read secrets from a file (`--password-file`), stdin, or the store. `mysql -pPASSWORD` and `curl -u user:pass` in scripts are findings.
- Presigned URLs are bearer tokens. Keep expiry short (minutes) and do not log them.

## Code review checklist

- [ ] No secret values, default passwords, or keys in the diff.
- [ ] New config holds a reference (path, ARN, URI), not a value.
- [ ] Secrets are read from a file or the store, with reload or re-fetch on auth failure.
- [ ] Secret fields use a redacting type. Logging of request headers and config objects is not added.
- [ ] No secrets in URLs, query strings, CLI flags, cache entries, or job payloads.
- [ ] Missing secret at startup fails the process.
