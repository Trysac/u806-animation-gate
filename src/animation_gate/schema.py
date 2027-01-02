"""A small JSON Schema subset validator and the shipped C5/C6 schemas."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any


def load_schema(name: str) -> dict[str, Any]:
    """Load ``schemas/<name>.schema.json`` shipped with the package."""
    path = Path(__file__).parent / "schemas" / f"{name}.schema.json"
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


# Every keyword that ``validate`` enforces, and the annotations it can ignore. A test keeps the
# shipped schemas inside this set, so a contract update cannot bring a rule nobody checks.
ENFORCED = frozenset(
    {
        "$ref",
        "additionalProperties",
        "enum",
        "format",
        "items",
        "maxLength",
        "minItems",
        "minLength",
        "oneOf",
        "pattern",
        "properties",
        "required",
        "type",
    }
)
ANNOTATIONS = frozenset({"$schema", "$id", "$defs", "title", "description"})


def _is_date_time(text: str) -> bool:
    """RFC 3339: a full date and time with an offset."""
    if re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)", text) is None:
        return False
    try:
        datetime.fromisoformat(text)
    except ValueError:
        return False
    return True


def _is(value: Any, kind: str) -> bool:
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, int | float) and not isinstance(value, bool)
    mapping: dict[str, type | tuple[type, ...]] = {
        "object": dict,
        "array": list,
        "string": str,
        "boolean": bool,
        "null": type(None),
    }
    return isinstance(value, mapping[kind])


def validate(
    instance: Any,
    schema: dict[str, Any],
    root: dict[str, Any] | None = None,
    path: str = "$",
) -> list[str]:
    """Return the list of violations of ``schema`` (empty when valid).

    Supports the keywords in ``ENFORCED``; ``additionalProperties`` only as ``false``, ``format``
    only as ``date-time`` and ``$ref`` only inside the same schema.
    """
    root = root if root is not None else schema
    ref = schema.get("$ref")
    if ref is not None:
        node: Any = root
        for part in ref.removeprefix("#/").split("/"):
            node = node[part]
        return validate(instance, node, root, path)
    errors: list[str] = []
    expected = schema.get("type")
    if expected is not None:
        kinds = expected if isinstance(expected, list) else [expected]
        if not any(_is(instance, k) for k in kinds):
            return [f"{path}: unexpected type"]
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: value not allowed")
    if isinstance(instance, str):
        if len(instance) > schema.get("maxLength", len(instance)):
            errors.append(f"{path}: string too long")
        if len(instance) < schema.get("minLength", 0):
            errors.append(f"{path}: string too short")
        if schema.get("format") == "date-time" and not _is_date_time(instance):
            errors.append(f"{path}: not a date-time with an offset")
        pattern = schema.get("pattern")
        if pattern is not None and re.fullmatch(pattern, instance) is None:
            errors.append(f"{path}: does not match the required pattern")
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}: missing {key}")
        props = schema.get("properties", {})
        for key, value in instance.items():
            if key in props:
                errors += validate(value, props[key], root, f"{path}.{key}")
            elif schema.get("additionalProperties") is False:
                errors.append(f"{path}: unexpected key {key}")
    if isinstance(instance, list) and len(instance) < schema.get("minItems", 0):
        errors.append(f"{path}: too few items")
    if isinstance(instance, list) and "items" in schema:
        for index, item in enumerate(instance):
            errors += validate(item, schema["items"], root, f"{path}[{index}]")
    if "oneOf" in schema:
        matches = sum(1 for sub in schema["oneOf"] if not validate(instance, sub, root, path))
        if matches != 1:
            errors.append(f"{path}: must match exactly one alternative")
    return errors
