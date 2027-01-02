"""An example review is synthetic and carries no execution authority."""

import hashlib
import json
import sys
from pathlib import Path

import pytest
from jsonschema import ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

try:
    from solution_manifest import (
        SCHEMA,
        load_solution,
        require_review,
        revision,
        validate_solution,
    )
    from validate_schemas import load_registry, schema_for
finally:
    sys.path.pop(0)

VALID = ROOT / "examples/schemas/valid/solution-manifest-v1.json"
REVIEW = {
    "solution_id": "support-assistant",
    "decision": "approved",
    "ref": "fixture:support-001",
    "revision": "sha256:18bfec6295e870d71f3e73a8a8d6f27156be28c8610d075c358682f7a2d48cb1",
}


def test_specific_registry_mapping_and_legacy_shape():
    registry = load_registry()
    assert schema_for(VALID, registry) == SCHEMA
    assert schema_for(ROOT / "solutions/support.solution-v1.json", registry) == SCHEMA
    assert (
        schema_for(VALID.with_name("matrix-blueprint.yaml"), registry)
        == "matrix-blueprint.schema.json"
    )
    with pytest.raises(ValidationError):
        load_solution(ROOT / "examples/schemas/invalid/solution-manifest-v1.json")


def test_support_fixture():
    doc = load_solution(VALID)
    pack = ROOT / "releases/2026.06.0/combined.pack.yaml"
    assert (
        doc["pack"]["digest"]
        == "sha256:" + hashlib.sha256(pack.read_bytes()).hexdigest()
    )
    result = require_review(doc, trusted_review=REVIEW)
    assert result["tool_scopes"] == {
        "pdf_reader": ["policy.read"],
        "sql_query": ["tickets.read"],
    }
    assert result["acceptance_ids"] == ["policy-citation", "ticket-summary"]
    assert revision(dict(reversed(list(doc.items())))) == REVIEW["revision"]


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["acceptance_cases"].pop(),
        lambda d: d["acceptance_cases"][0].update(tool_id="unknown"),
        lambda d: d["acceptance_cases"][1].update(id="policy-citation"),
        lambda d: d["tools"][0].update(id="sql_query"),
        lambda d: d["pack"].update(version="2099.99.0"),
        lambda d: d["pack"].update(digest="sha256:" + "f" * 64),
        lambda d: d["tools"][0].update(version="latest"),
        lambda d: d["tools"][0].update(action="send"),
        lambda d: d["tools"][0].update(required_scopes=["tickets.write"]),
        lambda d: d["required_scopes"].append("profile.read"),
        lambda d: d["data_boundary"].update(egress="allowed"),
        lambda d: d.update(allowed_files=["/etc/config"]),
        lambda d: d.update(allowed_files=["foo/../secret"]),
        lambda d: d.update(allowed_files=["src/a.py", "src/A.py"]),
        lambda d: d.update(allowed_files=["src/**"]),
        lambda d: d.update(grant=True),
        # "$" alone also matches before a final newline in Python.
        lambda d: d.update(allowed_files=["src/support.py", "src/support.py\n"]),
        lambda d: d.update(solution_id="support-assistant\n"),
        lambda d: d.update(rollback_owner="support-owner\n"),
        lambda d: d["data_boundary"].update(tenant_id="tenant-example\n"),
        lambda d: d["tools"][0].update(version="1.0.0\n"),
        lambda d: (
            d["tools"][0].update(required_scopes=["policy.read\n"]),
            d.update(required_scopes=["policy.read\n", "tickets.read"]),
        ),
    ],
)
def test_invalid_even_as_unsigned_candidate(change):
    doc = load_solution(VALID)
    doc["approval"] = None
    change(doc)
    with pytest.raises((ValueError, ValidationError)):
        validate_solution(doc)


def test_scope_mutation_needs_independent_review():
    doc = load_solution(VALID)
    doc["tools"][0]["required_scopes"] = ["contacts.read"]
    doc["required_scopes"][0] = "contacts.read"
    with pytest.raises(ValueError, match="stale"):
        validate_solution(doc)
    doc["approval"]["revision"] = revision(doc)
    with pytest.raises(ValueError, match="independent"):
        require_review(doc, trusted_review=REVIEW)


def test_candidate_and_withdrawn_review_cannot_export():
    doc = load_solution(VALID)
    with pytest.raises(ValueError, match="independent"):
        require_review(doc, trusted_review=dict(REVIEW, decision="withdrawn"))
    doc["approval"] = None
    validate_solution(doc)
    with pytest.raises(ValueError, match="independent"):
        require_review(doc, trusted_review=REVIEW)


def test_duplicate_json_key(tmp_path):
    path = tmp_path / "ambiguous.json"
    path.write_text('{"approval": null, "approval": null}')
    with pytest.raises(ValueError, match="duplicate"):
        load_solution(path)


def test_mutated_file_set_is_stale():
    doc = json.loads(VALID.read_text())
    doc["allowed_files"].append("src/other.py")
    with pytest.raises(ValueError, match="stale"):
        validate_solution(doc)
