"""Input validation, CLI exit codes and schema tests."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from synth import ACTIONS, write_project

from animation_gate import AnimGateError, run_check
from animation_gate.cli import main
from animation_gate.events import parse_side
from animation_gate.schema import validate

NOW = datetime(2024, 1, 1, tzinfo=UTC)
ACT = {a: {"file": "a.fbx", "clip": a} for a in ACTIONS}


def run_raw(tmp_path: Path, units: str | None = None, limits: str | None = None) -> None:
    u, lim = write_project(tmp_path / "p")
    if units is not None:
        u.write_text(units)
    if limits is not None:
        lim.write_text(limits)
    run_check(u, lim, tmp_path / "out", NOW)


def unit_doc(**changes: Any) -> str:
    unit: dict[str, Any] = {"id": "hero", "actions": dict(ACT)}
    unit.update(changes)
    return json.dumps({"units": [unit]})


def code_of(tmp_path: Path, **kwargs: Any) -> str:
    with pytest.raises(AnimGateError) as info:
        run_raw(tmp_path, **kwargs)
    return info.value.code


def test_bad_json(tmp_path: Path) -> None:
    assert code_of(tmp_path, units="{") == "bad-json"


def test_missing_units(tmp_path: Path) -> None:
    units, limits = write_project(tmp_path / "p")
    units.unlink()
    with pytest.raises(AnimGateError) as info:
        run_check(units, limits, tmp_path / "out", NOW)
    assert info.value.code == "missing-input"


def test_too_large_and_too_many(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("animation_gate.loader.MAX_JSON_BYTES", 5)
    assert code_of(tmp_path) == "too-large"
    monkeypatch.setattr("animation_gate.loader.MAX_JSON_BYTES", 10_000_000)
    monkeypatch.setattr("animation_gate.loader.MAX_UNITS", 0)
    assert code_of(tmp_path / "u", units=unit_doc()) == "bad-units"


def test_unreadable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(self: Path) -> bytes:
        raise OSError("no")

    monkeypatch.setattr(Path, "read_bytes", boom)
    assert code_of(tmp_path) == "unreadable"


BAD_UNITS = [
    unit_doc(id="Bad Id"),
    unit_doc(id="x\n"),
    unit_doc(extra=1),
    unit_doc(actions={"idle": {"exception": "r"}}),
    unit_doc(actions={**ACT, "idle": {"file": "a.fbx", "clip": "i", "exception": "r"}}),
    unit_doc(actions={**ACT, "idle": {"exception": 3}}),
    unit_doc(actions={**ACT, "idle": {"file": "../a.fbx", "clip": "i"}}),
    unit_doc(actions={**ACT, "idle": {"file": "/a.fbx", "clip": "i"}}),
    unit_doc(actions={**ACT, "idle": {"file": "a\\b.fbx", "clip": "i"}}),
    unit_doc(actions={**ACT, "fly": {"exception": "r"}}),
    json.dumps({"units": [{"id": "a", "actions": ACT}, {"id": "a", "actions": ACT}]}),
    "[]",
]


@pytest.mark.parametrize("doc", BAD_UNITS)
def test_bad_units(tmp_path: Path, doc: str) -> None:
    assert code_of(tmp_path, units=doc) == "bad-units"


BAD_LIMITS = [
    "[]",
    '{"defaults": []}',
    '{"defaults": {"nope": 1}}',
    '{"defaults": {"skate_m": "x"}}',
    '{"defaults": {"skate_m": -1}}',
    '{"action_names": {"a": "fly"}}',
    '{"action_names": []}',
    '{"hit_event_names": []}',
    '{"hit_event_names": [1]}',
    '{"clips": []}',
    '{"clips": {"f": []}}',
    '{"clips": {"f": {"c": []}}}',
    '{"clips": {"f": {"c": {"loop": 1}}}}',
    '{"clips": {"f": {"c": {"zzz": 1}}}}',
    '{"clips": {"f": {"c": {"skate_m": true}}}}',
]


@pytest.mark.parametrize("doc", BAD_LIMITS)
def test_bad_limits(tmp_path: Path, doc: str) -> None:
    assert code_of(tmp_path, limits=doc) == "bad-limits"


def test_limits_options(tmp_path: Path) -> None:
    doc = '{"hit_event_names": ["Hit"], "defaults": {"skate_m": 0.1}}'
    run_raw(tmp_path, limits=doc)


MUTATORS: list[Callable[[dict[str, Any]], Any]] = [
    lambda s: s.update(has_mesh="yes"),
    lambda s: s.update(clips=[]),
    lambda s: s.update(rest=[]),
    lambda s: s.update(rest={"root": [0, 0, 0, 0]}),
    lambda s: s.update(bones=[["root"]]),
    lambda s: s.update(bones="x"),
    lambda s: s.update(feet="foot_l"),
    lambda s: s.update(parts={"root": -1}),
    lambda s: s.update(parts={f"p{i}": 1 for i in range(65)}),
    lambda s: s.update(feet=["ghost"]),
    lambda s: s["clips"]["idle"].update(fps=0),
    lambda s: s["clips"]["idle"].update(frames=[]),
    lambda s: s["clips"]["idle"].update(frames=["x"]),
    lambda s: s["clips"]["idle"]["frames"][0].update(joints={}),
    lambda s: s["clips"]["idle"]["frames"][1]["joints"].pop("hand"),
    lambda s: s["clips"]["idle"]["frames"][0]["joints"].update(hand=5),
    lambda s: s["clips"]["idle"]["frames"][0]["joints"]["root"].update(p=[1]),
    lambda s: s["clips"]["idle"].update(curve_end_frames=["a"]),
    lambda s: s["clips"]["idle"].update(curve_end_frames=5),
    lambda s: s["clips"].update(idle=5),
]


@pytest.mark.parametrize("mutate", MUTATORS)
def test_bad_sample(tmp_path: Path, mutate: Callable[[dict[str, Any]], Any]) -> None:
    units, limits = write_project(tmp_path / "p")
    path = units.parent / "hero.fbx.sample.json"
    data = json.loads(path.read_text())
    mutate(data)
    path.write_text(json.dumps(data))
    with pytest.raises(AnimGateError) as info:
        run_check(units, limits, tmp_path / "out", NOW)
    assert info.value.code == "bad-sample"


BAD_EVENTS = [
    "{",
    "[]",
    '{"attack": "x"}',
    '{"attack": [{"name": 1, "time_s": 0}]}',
    '{"attack": [{"name": "hit", "time_s": "x"}]}',
    '{"attack": [{"name": "hit", "time_s": true}]}',
    '{"attack": [5]}',
]


@pytest.mark.parametrize("text", BAD_EVENTS)
def test_bad_events(text: str) -> None:
    with pytest.raises(AnimGateError) as info:
        parse_side(text)
    assert info.value.code == "bad-events"


def test_validator_edges() -> None:
    schema: dict[str, Any] = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "a": {"type": "string", "enum": ["x"], "maxLength": 1},
            "b": {"type": "integer"},
            "c": {"type": "array", "items": {"type": "boolean"}},
            "d": {"type": "null"},
        },
    }
    assert validate({"a": "x", "b": 1, "c": [True], "d": None}, schema) == []
    assert validate({"a": "yy"}, schema)
    assert validate({"b": True}, schema)
    assert validate({"c": [1]}, schema)
    assert validate({"z": 1}, schema)
    assert validate([], schema)


def test_cli_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    units, limits = write_project(tmp_path / "ok")
    args = ["check", "--units", str(units), "--limits", str(limits), "--out", str(tmp_path / "o1")]
    assert main(args) == 0
    assert "verdict: pass" in capsys.readouterr().out
    (units.parent / "hero.fbx.sample.json").unlink()
    args[-1] = str(tmp_path / "o2")
    assert main(args) == 3
    units, limits = write_project(tmp_path / "bad", events={})
    args = ["check", "--units", str(units), "--limits", str(limits), "--out", str(tmp_path / "o3")]
    assert main(args) == 1
    units.unlink()
    assert main(args) == 2
    assert "missing-input" in capsys.readouterr().err
