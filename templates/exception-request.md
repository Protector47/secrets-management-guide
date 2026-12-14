# Secrets control exception request

Use when a system cannot meet a control in this catalog yet. Every exception expires. Control: SM-53.

| Field | Value |
| --- | --- |
| Exception id | EXC-YYYY-NNN |
| Control(s) | for example SM-13 (static key instead of workload identity) |
| System and secret | service name, store path |
| Tier | 1, 2, or 3 |
| Requested by | |
| Owner (accountable until expiry) | |
| Approved by (security) | |
| Approved by (system owner's manager) | |
| Start date | |
| Expiry date (180 days max) | |

## Why the control cannot be met

Be specific. "The vendor only supports static API keys" is a reason. "We did not have time" is a plan, so put it in the plan section.

## Compensating controls

What reduces the risk until the exception ends. Examples:

- Key restricted by source IP at the issuer.
- Key scoped to read only.
- Rotation every 30 days by runbook instead of automatic.
- Alert on every use from outside the expected NAT gateway.

## Plan to remove the exception

| Step | Owner | Date |
| --- | --- | --- |
| | | |

## Review log

| Date | Reviewer | Decision |
| --- | --- | --- |
| | | |
