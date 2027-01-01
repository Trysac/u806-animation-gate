"""Behavioural tests of the gate on generated projects."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from synth import ACTIONS, good_clips, make_clip, write_project

from animation_gate import AnimGateError, run_check
from animation_gate.core.quat import angle_deg
from animation_gate.events import Event, load_events, parse_meta
from animation_gate.schema import load_schema, validate

NOW = datetime(2024, 1, 1, tzinfo=UTC)
SRC = Path(__file__).resolve().parents[1] / "src"
META = """ModelImporter:
  name: ignored
  clipAnimations:
  - serializedVersion: 16
    name: attack
    events:
    - time: 0.5
      functionName: Hit
      data:
    - time: abc
      functionName: Bad
"""


def check(tmp_path: Path, **kwargs: Any) -> dict[str, Any]:
    units, limits = write_project(tmp_path / "p", **kwargs)
    return run_check(units, limits, tmp_path / "out", NOW)


def by_rule(report: dict[str, Any], rule: str) -> list[dict[str, Any]]:
    return [f for f in report["findings"] if f["rule"] == rule]


def test_good_fixture_passes_and_validates(tmp_path: Path) -> None:
    root = tmp_path / "fixtures" / "good"
    units, limits = write_project(root)
    report = run_check(units, limits, root / "salida", NOW)
    assert report["verdict"] == "pass"
    assert report["findings"] == []
    assert validate(report, load_schema("c5-tool-report.v1")) == []
    assert (root / "salida" / "report.json").is_file()


def test_cli_process(tmp_path: Path) -> None:
    root = tmp_path / "fixtures" / "good"
    write_project(root)
    env = {**os.environ, "PYTHONPATH": str(SRC)}
    cmd = [sys.executable, "-m", "animation_gate", "check", "--units", "unidades.json"]
    cmd += ["--limits", "limites.json", "--out", "salida/"]
    proc = subprocess.run(
        cmd, cwd=root, env=env, capture_output=True, text=True, check=False, timeout=120
    )
    assert proc.returncode == 0, proc.stderr
    assert "verdict: pass" in proc.stdout
    report = json.loads((root / "salida" / "report.json").read_text())
    assert validate(report, load_schema("c5-tool-report.v1")) == []


def test_deterministic_and_contact_sheet(tmp_path: Path) -> None:
    units, limits = write_project(tmp_path / "p")
    first = run_check(units, limits, tmp_path / "a", NOW)
    second = run_check(units, limits, tmp_path / "b", datetime(2030, 5, 5, tzinfo=UTC))
    assert first["date"] != second["date"]
    one = json.loads((tmp_path / "a" / "report.json").read_text())
    two = json.loads((tmp_path / "b" / "report.json").read_text())
    one.pop("date")
    two.pop("date")
    assert json.dumps(one, sort_keys=True) == json.dumps(two, sort_keys=True)
    sheet_a = (tmp_path / "a" / "contact" / "hero--attack.html").read_text()
    sheet_b = (tmp_path / "b" / "contact" / "hero--attack.html").read_text()
    assert sheet_a == sheet_b
    for label in ("first", "hit", "middle", "last"):
        assert f'src="../frames/hero/attack/{label}.png"' in sheet_a
    idle = (tmp_path / "a" / "contact" / "hero--idle.html").read_text()
    assert "no hit event" in idle


def test_missing_action(tmp_path: Path) -> None:
    actions = {"death": {"file": "hero.fbx", "clip": "gone"}}
    report = check(tmp_path, actions=actions)
    found = by_rule(report, "missing-action")
    assert found[0]["subject"] == "hero/death"
    assert found[0]["severity"] == "error"
    assert report["verdict"] == "fail"


def test_unit_without_death_exception(tmp_path: Path) -> None:
    clips = good_clips()
    del clips["death"]
    actions = {"death": {"exception": "dissolves in the game code"}}
    report = check(tmp_path, clips=clips, actions=actions)
    assert by_rule(report, "exception-for-existing") == []
    assert by_rule(report, "missing-action") == []


def test_exception_for_existing(tmp_path: Path) -> None:
    actions = {"death": {"exception": "no death needed"}}
    report = check(tmp_path, actions=actions)
    found = by_rule(report, "exception-for-existing")
    assert found[0]["subject"] == "hero/death"
    assert found[0]["severity"] == "error"
    assert check(tmp_path / "x", actions=actions, action_names={})["verdict"] == "pass"


def test_static_rest_pose(tmp_path: Path) -> None:
    clips = good_clips()
    clips["idle"] = make_clip(angles=[0, 0, 0, 0, 0])
    found = by_rule(check(tmp_path, clips=clips), "static-rest-pose")
    assert [f["subject"] for f in found] == ["hero/idle"]
    clips["idle"] = make_clip(angles=[0, 0, 6, 0, 0])
    assert by_rule(check(tmp_path / "m", clips=clips), "static-rest-pose") == []
    assert by_rule(check(tmp_path / "n"), "static-rest-pose") == []


def test_foot_skate_and_in_place(tmp_path: Path) -> None:
    clips = good_clips()
    clips["attack"] = make_clip(foot_x=[0, 0.1, 0.2, 0.3, 0.4])
    found = by_rule(check(tmp_path, clips=clips), "foot-skate")
    assert found[0]["subject"] == "hero/attack"
    assert found[0]["severity"] == "error"
    clips = good_clips()
    clips["move"] = make_clip(foot_x=[0, 0.1, 0.2, 0.3, 0.4])
    cfg = {"move": {"in_place": True}}
    loose = {"bone_len_pct": 1000}
    report = check(tmp_path / "a", clips=clips, clip_cfg=cfg, defaults=loose)
    assert report["verdict"] == "not_measured"
    assert by_rule(report, "foot-skate") == []
    assert by_rule(report, "not-measured")[0]["subject"] == "hero/move"
    cfg = {"move": {"in_place": True, "base_speed_ms": 3.0}}
    still = by_rule(check(tmp_path / "c", clips=clips, clip_cfg=cfg, defaults=loose), "foot-skate")
    assert [f["value"] for f in still] == [3.0]
    assert "foot_r" in still[0]["message"]
    clips["move"] = make_clip(foot_x=[0, 0.1, 0.2, 0.3, 0.4], foot_r_x=[0, 0.1, 0.2, 0.3, 0.4])
    report = check(tmp_path / "b", clips=clips, clip_cfg=cfg, defaults=loose)
    assert by_rule(report, "foot-skate") == []
    assert report["verdict"] == "pass"


def test_loop_jump(tmp_path: Path) -> None:
    clips = good_clips()
    clips["idle"] = make_clip(angles=[0, 10, 20, 30, 40])
    report = check(tmp_path, clips=clips, clip_cfg={"idle": {"loop": True}})
    assert by_rule(report, "loop-jump")[0]["subject"] == "hero/idle"
    assert by_rule(check(tmp_path / "n", clips=clips, clip_cfg={}), "loop-jump") == []
    clips["idle"] = make_clip(foot_x=[0, 0, 0, 0, 0.1])
    report = check(tmp_path / "v", clips=clips, clip_cfg={"idle": {"loop": True}})
    assert by_rule(report, "loop-jump")[0]["limit"] == 0.5


def test_bone_length_value(tmp_path: Path) -> None:
    clips = good_clips()
    clips["damage"] = make_clip(hand_len=[0.3, 0.31, 0.3, 0.3, 0.3])
    found = by_rule(check(tmp_path, clips=clips), "bone-length")
    assert found[0]["value"] == pytest.approx(3.3333, abs=1e-3)
    assert found[0]["limit"] == 1


def test_sharp_turn_and_curve_unfinished(tmp_path: Path) -> None:
    clips = good_clips()
    clips["damage"] = make_clip(angles=[0, 0, 170, 170, 170])
    clips["idle"] = make_clip(ends=[2])
    report = check(tmp_path, clips=clips)
    assert by_rule(report, "sharp-turn")[0]["subject"] == "hero/damage"
    assert by_rule(report, "curve-unfinished")[0]["subject"] == "hero/idle"
    clips["idle"] = make_clip(ends=[4])
    assert by_rule(check(tmp_path / "k", clips=clips), "curve-unfinished") == []


def test_attack_events(tmp_path: Path) -> None:
    report = check(tmp_path, events={})
    assert by_rule(report, "missing-event")[0]["subject"] == "hero/attack"
    outside = {"attack": [{"name": "hit", "time_s": 5.0}]}
    report = check(tmp_path / "o", events=outside)
    assert by_rule(report, "event-outside-clip")[0]["severity"] == "error"
    assert by_rule(report, "missing-event") == []
    negative = {"attack": [{"name": "hit", "time_s": -1}]}
    assert by_rule(check(tmp_path / "n", events=negative), "event-outside-clip")


def test_events_from_meta(tmp_path: Path) -> None:
    report = check(tmp_path, events={}, meta=META)
    assert by_rule(report, "missing-event") == []
    assert by_rule(report, "event-outside-clip") == []
    late = META.replace("0.5", "1.5")
    report = check(tmp_path / "late", events={}, meta=late)
    assert by_rule(report, "event-outside-clip")[0]["limit"] == 1.0


def test_meta_curve_names_are_not_clips() -> None:
    meta = """ModelImporter:
  animations:
    clipAnimations:
    - serializedVersion: 16
      name: attack
      curves:
      - name: Weight
        curve:
          m_Curve:
          - serializedVersion: 3
            time: 0
      events:
      - time: 0.5
        functionName: Hit
    - name: idle
      events: []
  humanDescription:
    skeleton:
    - name: Root
"""
    assert parse_meta(meta) == {"attack": [Event("Hit", 0.5, True)], "idle": []}


def test_shot_list_names_every_sheet_image(tmp_path: Path) -> None:
    check(tmp_path)
    shots = json.loads((tmp_path / "out" / "shots.json").read_text())["shots"]
    sheets = "".join(p.read_text() for p in (tmp_path / "out" / "contact").glob("*.html"))
    assert len(shots) == sheets.count("<img")
    assert all(f'src="../{shot["path"]}"' in sheets for shot in shots)
    hit = next(s for s in shots if s["path"] == "frames/hero/attack/hit.png")
    assert (hit["file"], hit["clip"], hit["frame"]) == ("hero.fbx", "attack", 2)


def test_event_source(tmp_path: Path) -> None:
    units, _ = write_project(tmp_path / "p", events={})
    model = units.parent / "hero.fbx"
    assert model.read_bytes().count(b"hit") == 1
    reads: list[str] = []

    def read(path: Path) -> bytes | None:
        reads.append(path.name)
        return path.read_bytes() if path.is_file() and path.suffix != ".fbx" else None

    assert load_events(model, read) == {}
    assert "hero.fbx" not in reads
    assert parse_meta(META) == {"attack": [Event("Hit", 0.5, True)]}
    clips = good_clips()
    clips["attack"]["events"] = [{"name": "hit", "time_s": 0.05}]
    assert by_rule(check(tmp_path / "q", clips=clips, events={}), "missing-event")


def test_static_model_substitute(tmp_path: Path) -> None:
    report = check(tmp_path, clips={})
    found = by_rule(report, "static-model-substitute")
    assert [f["subject"] for f in found] == ["hero"]
    assert by_rule(report, "missing-action") == []
    report = check(tmp_path / "nomesh", clips={}, has_mesh=False)
    assert len(by_rule(report, "missing-action")) == 5


def test_interpenetration_warning(tmp_path: Path) -> None:
    clips = good_clips()
    clips["damage"] = make_clip(foot_r_y=0.1)
    report = check(tmp_path, clips=clips)
    found = by_rule(report, "interpenetration")
    assert found[0]["severity"] == "warning"
    assert "frame 0" in found[0]["message"]
    assert report["verdict"] == "pass"


def test_declared_code(tmp_path: Path) -> None:
    clips = good_clips()
    clips["idle"] = make_clip(angles=[0, 0, 0, 0, 0])
    cfg = {"idle": {"declared-code": True}}
    report = check(tmp_path, clips=clips, clip_cfg=cfg)
    assert by_rule(report, "declared-code")[0]["severity"] == "info"
    assert by_rule(report, "static-rest-pose") == []
    assert report["verdict"] == "pass"


def test_quat_angle() -> None:
    identity = [1.0, 0.0, 0.0, 0.0]
    quarter = [0.7071067811865476, 0.0, 0.0, 0.7071067811865476]
    assert angle_deg(identity, quarter) == pytest.approx(90.0)
    assert angle_deg(identity, [-x for x in quarter]) == pytest.approx(90.0)
    assert angle_deg(quarter, [-x for x in quarter]) == pytest.approx(0.0, abs=1e-6)
    assert angle_deg(identity, [-1.0, 0.0, 0.0, 0.0]) == pytest.approx(0.0, abs=1e-6)
    with pytest.raises(ValueError):
        angle_deg(identity, [0.0, 0.0, 0.0, 0.0])


def test_units_sorted_and_missing_sample(tmp_path: Path) -> None:
    units, limits = write_project(
        tmp_path / "p", actions={"death": {"file": "hero.fbx", "clip": "x"}}
    )
    data = json.loads(units.read_text())
    second = json.loads(json.dumps(data["units"][0]))
    second["id"] = "alpha"
    data["units"].insert(0, {**second, "id": "zeta"})
    data["units"].append(second)
    units.write_text(json.dumps(data))
    report = run_check(units, limits, tmp_path / "out", NOW)
    subjects = [f["subject"] for f in report["findings"]]
    assert subjects == sorted(subjects)
    assert subjects[0] == "alpha/death"
    (units.parent / "hero.fbx.sample.json").unlink()
    report = run_check(units, limits, tmp_path / "out2", NOW)
    assert report["verdict"] == "not_measured"


def test_acceptance_literals(tmp_path: Path) -> None:
    """Literals: anim-gate check --units unidades.json --limits limites.json --out salida/
    on fixtures/good; subject <unit id>/death; test ids quat-angle and event-source;
    side file <file>.events.json."""
    report = check(tmp_path, actions={"death": {"file": "hero.fbx", "clip": "gone"}})
    assert by_rule(report, "missing-action")[0]["subject"] == "hero/death"


def test_actions_constant() -> None:
    assert ACTIONS == ("idle", "move", "attack", "damage", "death")


def test_error_truncates_message() -> None:
    err = AnimGateError("x", "y" * 500)
    assert len(err.message) == 200
    assert err.code == "x"
