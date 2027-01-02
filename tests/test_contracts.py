"""The shipped C5 and C6 schemas are the published contracts, and every rule in them is enforced."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pytest

from animation_gate import schema as contracts
from animation_gate.schema import load_schema, validate

ORIGINALS = {
    "c5-tool-report.v1": "f02112787ac614e62a795cd60e159a6399c6a4866e74eb1d4458455fc00cd3a2",
    "c6-unit-list.v1": "3ac8cd65fb3b5242c2235ad5aee4c8d09b9726c63fe93f08b28527a113cb072d",
}
C5 = load_schema("c5-tool-report.v1")
C6 = load_schema("c6-unit-list.v1")
HASH = "a" * 64


def report(**changes: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "tool": "anim-gate",
        "tool_version": "1",
        "date": "2024-01-01T00:00:00+00:00",
        "inputs": [{"path": "units.json", "sha256": HASH}],
        "config_sha256": HASH,
        "verdict": "fail",
        "findings": [
            {
                "rule": "r",
                "severity": "error",
                "subject": "s",
                "value": True,
                "limit": None,
                "message": "m",
            }
        ],
        "summary": "one line",
    }
    return {**base, **changes}


def units(**changes: Any) -> dict[str, Any]:
    action = {"file": "a.glb", "clip": "Idle", **changes}
    names = ("idle", "move", "attack", "damage", "death")
    return {"units": [{"id": "biped", "actions": dict.fromkeys(names, action)}]}


def _keywords(node: dict[str, Any]) -> set[str]:
    """The keywords of a schema, without mistaking property names for keywords."""
    found = set(node)
    for group in ("properties", "$defs"):
        for child in node.get(group, {}).values():
            found |= _keywords(child)
    for child in [*node.get("oneOf", []), *([node["items"]] if "items" in node else [])]:
        found |= _keywords(child)
    return found


@pytest.mark.parametrize("name", sorted(ORIGINALS))
def test_schema_is_the_published_contract(name: str) -> None:
    path = Path(contracts.__file__).parent / "schemas" / f"{name}.schema.json"
    data = path.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == ORIGINALS[name]


@pytest.mark.parametrize("name", sorted(ORIGINALS))
def test_every_keyword_of_the_contract_is_enforced(name: str) -> None:
    unknown = _keywords(load_schema(name)) - contracts.ENFORCED - contracts.ANNOTATIONS
    assert unknown == set()


def test_valid_documents_are_accepted() -> None:
    assert validate(report(), C5) == []
    assert validate(report(date="2024-01-01T00:00:00Z"), C5) == []
    assert validate(units(), C6) == []


@pytest.mark.parametrize(
    "changes",
    [
        {"date": "2024-01-01"},
        {"date": "2024-01-01T00:00:00"},
        {"date": "2024-13-01T00:00:00Z"},
        {"summary": ""},
        {"summary": "two\nlines"},
        {"summary": "x" * 201},
        {"tool": ""},
        {"config_sha256": HASH + "\n"},
    ],
)
def test_report_outside_the_contract_is_rejected(changes: dict[str, Any]) -> None:
    assert validate(report(**changes), C5) != []


@pytest.mark.parametrize("changes", [{"clip": ""}, {"clip": "x" * 121}, {"file": "x" * 301}])
def test_unit_list_outside_the_contract_is_rejected(changes: dict[str, Any]) -> None:
    assert validate(units(**changes), C6) != []


def test_unit_list_without_units_is_rejected() -> None:
    assert validate({"units": []}, C6) == ["$.units: too few items"]
