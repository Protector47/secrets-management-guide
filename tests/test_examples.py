"""Sanity checks on the examples: they parse, pins are SHAs, gitleaks rules behave."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest
import yaml

import build_index
from catalog import load_controls

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
SHA_PIN = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")


def workflow_files():
    return sorted((ROOT / ".github" / "workflows").glob("*.yml")) + sorted(
        (EXAMPLES / "github-actions").glob("*.yml")
    )


def all_uses(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "uses" and isinstance(value, str):
                yield value
            else:
                yield from all_uses(value)
    elif isinstance(node, list):
        for item in node:
            yield from all_uses(item)


@pytest.mark.parametrize("path", workflow_files(), ids=lambda p: p.name)
def test_actions_pinned_to_sha(path):
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    uses = [u for u in all_uses(doc) if not u.startswith("./")]
    assert uses, f"{path} has no uses"
    unpinned = [u for u in uses if not SHA_PIN.match(u)]
    assert unpinned == []


@pytest.mark.parametrize("path", workflow_files(), ids=lambda p: p.name)
def test_workflows_set_permissions(path):
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert "permissions" in doc


def test_precommit_revs_are_shas():
    doc = yaml.safe_load((EXAMPLES / "pre-commit" / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    remote = [r for r in doc["repos"] if r["repo"] != "local"]
    assert any("gitleaks" in r["repo"] for r in remote)
    for repo in remote:
        assert re.fullmatch(r"[0-9a-f]{40}", str(repo["rev"])), repo["repo"]


def gitleaks_config():
    return tomllib.loads((EXAMPLES / "gitleaks" / ".gitleaks.toml").read_text(encoding="utf-8"))


def test_gitleaks_config_extends_defaults_and_rules_compile():
    cfg = gitleaks_config()
    assert cfg["extend"]["useDefault"] is True
    ids = [r["id"] for r in cfg["rules"]]
    assert len(ids) == len(set(ids))
    for rule in cfg["rules"]:
        assert rule["keywords"], rule["id"]
        re.compile(rule["regex"])
    for allow in cfg["allowlists"]:
        for pattern in allow.get("regexes", []) + allow.get("paths", []):
            re.compile(pattern)


def rule(rule_id):
    return next(r for r in gitleaks_config()["rules"] if r["id"] == rule_id)


def allowlisted(text):
    for allow in gitleaks_config()["allowlists"]:
        if any(re.search(p, text) for p in allow.get("regexes", [])):
            return True
    return False


def test_internal_token_rule_matches_and_placeholder_is_allowlisted():
    # Built at run time so the repo itself never contains a token shaped string.
    real = "exa_live_" + "Ab3dEf6hIj9kLm2nOp5qRs8tUv1wXy4z"
    placeholder = "exa_live_" + "0" * 32
    regex = re.compile(rule("example-internal-api-token")["regex"])
    assert regex.search(f'token = "{real}"')
    assert not regex.search("exa_live_short")
    assert not allowlisted(real)
    assert allowlisted(placeholder)


def test_db_url_rule_captures_password():
    r = rule("example-db-url-with-password")
    url = "postgres://app:" + "S3cr3tPassw0rd" + "@db.internal:5432/app"
    match = re.search(r["regex"], url)
    assert match and match.group(r["secretGroup"]) == "S3cr3tPassw0rd"
    assert allowlisted("postgres://app:changeme@localhost/app")


def test_kubernetes_examples_parse_and_use_eso_v1():
    docs = list(yaml.safe_load_all((EXAMPLES / "kubernetes" / "external-secret.yaml").read_text(encoding="utf-8")))
    kinds = {d["kind"]: d for d in docs if d}
    assert kinds["ExternalSecret"]["apiVersion"] == "external-secrets.io/v1"
    assert kinds["SecretStore"]["apiVersion"] == "external-secrets.io/v1"
    for d in docs:
        if d and d["kind"] == "Secret":
            pytest.fail("examples must not contain plain Secret manifests")
    volumes = kinds["Deployment"]["spec"]["template"]["spec"]["volumes"]
    assert volumes[0]["secret"]["defaultMode"] == 0o400
    csi = list(yaml.safe_load_all((EXAMPLES / "kubernetes" / "secret-provider-class.yaml").read_text(encoding="utf-8")))
    assert any(d and d["kind"] == "SecretProviderClass" for d in csi)


def test_sops_rules_scope_encryption():
    doc = yaml.safe_load((EXAMPLES / "sops" / ".sops.yaml").read_text(encoding="utf-8"))
    rules = doc["creation_rules"]
    assert rules
    for r in rules:
        assert r["encrypted_regex"] == "^(data|stringData)$"
        assert r["path_regex"] not in (".*", "")
        re.compile(r["path_regex"])


def test_vault_policy_has_no_wildcard_reads_across_teams():
    text = (EXAMPLES / "vault" / "payments-app.hcl").read_text(encoding="utf-8")
    paths = re.findall(r'path "([^"]+)"', text)
    assert paths
    for p in paths:
        assert not re.fullmatch(r"secret/(data/)?\*", p)
    assert '"root"' not in text


def test_generated_files_are_current():
    controls = load_controls()
    assert (ROOT / "guides" / "control-index.md").read_text(encoding="utf-8") == build_index.render_index(controls)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert build_index.updated_readme(readme, build_index.render_summary(controls)) == readme
