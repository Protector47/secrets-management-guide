# Security policy

This repo is documentation, examples, and a small validator. It holds no secrets and runs no services.

## Reporting a problem

If you find something in this repo that would weaken a reader's security if they followed it (a wrong command, an example that grants too much, a rule that misses a common format), open an issue. If you think it should not be public until fixed, use GitHub private vulnerability reporting on this repository (Security tab, "Report a vulnerability") instead.

Please include the file, the control id if there is one, what is wrong, and what you think it should say.

## If you find a real secret here

There should be none. Every token shaped value is a placeholder or is built at test time. If you find something that looks real, report it privately as above and do not test it.

## Scope

Reports about third party tools (Vault, gitleaks, trufflehog, cloud providers) go to those projects. Reports about systems you do not own are out of scope.
