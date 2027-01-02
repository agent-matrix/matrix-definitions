"""Offline solution contract. Validation and review never grant execution rights."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "solution-manifest-v1.schema.json"
VALIDATOR = Draft202012Validator(
    json.loads((ROOT / "schemas" / SCHEMA).read_text(encoding="utf-8"))
)
# Pin reviewed release bytes independently of a candidate's own pack metadata.
PACKS = {
    "2026.06.0": "sha256:ba66509b4e2805006af031f9298a42dffcb92405bbb7a53428368456f05ec770",
}


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def load_solution(path: Path) -> dict:
    document = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique)
    validate_solution(document)
    return document


def revision(document: dict) -> str:
    """Bind all review inputs, including array order. Exclude the detached review link."""
    body = {key: value for key, value in document.items() if key != "approval"}
    data = json.dumps(
        body, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )
    return "sha256:" + hashlib.sha256(data.encode("utf-8")).hexdigest()


def validate_solution(document: dict) -> None:
    """Check structure, cross-references and review freshness, including unapproved drafts."""
    VALIDATOR.validate(document)
    pack = document["pack"]
    if PACKS.get(pack["version"]) != pack["digest"]:
        raise ValueError("unrecognized standards pack")
    tools = {tool["id"]: tool for tool in document["tools"]}
    cases = document["acceptance_cases"]
    if len(tools) != len(document["tools"]) or len({c["id"] for c in cases}) != len(
        cases
    ):
        raise ValueError("duplicate tool or acceptance ID")
    if set(tools) != {case["tool_id"] for case in cases}:
        raise ValueError("each tool needs a case and each case must name a tool")
    scopes = {scope for tool in tools.values() for scope in tool["required_scopes"]}
    if set(document["required_scopes"]) != scopes:
        raise ValueError("required scopes differ from the tool scopes")
    paths = document["allowed_files"]
    if len({p.casefold() for p in paths}) != len(paths):
        raise ValueError("ambiguous file names")
    if document["approval"] is not None and document["approval"][
        "revision"
    ] != revision(document):
        raise ValueError("stale review revision")


def require_review(document: dict, *, trusted_review: dict) -> dict:
    """Compare with a current review supplied independently by the consumer."""
    validate_solution(document)
    link = document["approval"]
    if not link or trusted_review != {
        "solution_id": document["solution_id"],
        "decision": "approved",
        "ref": link["ref"],
        "revision": revision(document),
    }:
        raise ValueError("independent approval for this exact solution is required")
    return {
        "solution_id": document["solution_id"],
        "revision": link["revision"],
        "tool_scopes": {
            t["id"]: sorted(t["required_scopes"]) for t in document["tools"]
        },
        "acceptance_ids": sorted(c["id"] for c in document["acceptance_cases"]),
    }
