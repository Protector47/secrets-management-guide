# Contributing

Pull requests are welcome, especially from people who run secret stores, rotation, and incident response in production.

## Good contributions

- A verify command that is faster or more reliable than the current one, tested against a real environment.
- A CLI flag, API field, or default that changed, with a link to the vendor docs.
- Rotation patterns that worked for a specific issuer (database, SaaS vendor, cloud), including what broke.
- gitleaks rules for token formats the default rules miss, with a test case.
- Corrections where a control is wrong, weak, or caused an outage you have seen.

## Adding or changing a control

1. Add it to the YAML file for its domain in `controls/`. IDs run SM-01 upward in file order with no gaps, so a new control at the end of a domain means renumbering the ones after it. Prefer adding at the end of the last file unless the domain is clearly wrong.
2. Fill every field: `id`, `title`, `severity` (critical, high, medium), `risk`, `requirement`, `verify` (at least one step someone can run), `references` (https URLs or paths in this repo).
3. Mention the control id in the guide named in the file's `guide` field. The validator checks this.
4. Run `python scripts/build_index.py` and commit the regenerated `guides/control-index.md` and README table.
5. Run the checks below.

## Out of scope

This repo is for teams protecting systems they own. Tools, rules, or steps for finding or using secrets in third party repos, packages, or infrastructure will not be merged. Scanning examples must target your own repos, build output, images, and logs.

Use placeholder values: account `111122223333`, tenant and subscription ids `00000000-0000-0000-0000-000000000000`, domain `example.com`, names starting with `example` or a type prefix like `kv-`. Never commit real secrets, even revoked ones, and never commit real ids or exported logs. Test fixtures that need a token shaped string build it at run time so scanners do not flag the repo.

## Checks

```bash
pip install -r requirements.txt
python scripts/validate_catalog.py
python scripts/build_index.py --check
python scripts/check_dashes.py
yamllint --strict -c .yamllint.yml .
python -m pytest -q
npx markdownlint-cli2 "**/*.md"
shellcheck examples/vault/*.sh
```

## Style

- Short, direct sentences. Write like notes for your own team.
- No em dashes or en dashes. Use commas, periods, colons, or parentheses. CI fails on them.
- Every control has a verify step someone can actually run, not "ensure that".
- Pin every GitHub Action in examples and workflows to a full commit SHA with the version in a comment.
