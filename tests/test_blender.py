"""Core purity and the Blender sampler (the sampler test needs Blender and is CI-only)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

from animation_gate.blender.sample import clip_name
from animation_gate.check import run_check
from animation_gate.loader import load_sample

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "animation_gate"


def test_core_never_imports_blender_api() -> None:
    for path in (PACKAGE / "core").glob("*.py"):
        assert "bpy" not in path.read_text(encoding="utf-8")
    others = [p for p in PACKAGE.rglob("*.py") if p.name != "sample.py"]
    for path in others:
        assert "import bpy" not in path.read_text(encoding="utf-8")


def test_clip_name_drops_importer_prefixes() -> None:
    names = ["Armature|Armature|Idle", "Armature|Idle", "Idle"]
    assert {clip_name(name) for name in names} == {"Idle"}


def _blender(script: Path, *args: str) -> None:
    exe = os.environ.get("BLENDER") or shutil.which("blender")
    if exe is None:
        pytest.skip("blender is not installed: sampler test skipped, not run")
    flags = ["-b", "--factory-startup", "--python-exit-code", "1", "--python", str(script)]
    proc = subprocess.run(
        [exe, *flags, "--", *args], capture_output=True, text=True, check=False, timeout=300
    )
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]


@pytest.mark.conformance
@pytest.mark.parametrize("suffix", ["fbx", "glb"])
def test_blender_round_trip(tmp_path: Path, suffix: str) -> None:
    _blender(Path(__file__).with_name("make_model.py"), str(tmp_path / "hero"))
    script = PACKAGE / "blender" / "sample.py"
    name = f"hero.{suffix}"
    sample_path = tmp_path / f"{name}.sample.json"
    _blender(script, "sample", str(tmp_path / name), str(sample_path), "foot_l")
    sample = load_sample(sample_path.read_bytes())
    assert sample["has_mesh"] is True
    assert sorted(sample["clips"]) == ["Idle", "Walk"]
    walk = sample["clips"]["Walk"]["frames"]
    assert len(walk) == 11
    assert walk[0]["joints"]["hip"]["p"] == pytest.approx([0.0, 0.0, 1.0], abs=1e-3)
    foot = walk[0]["joints"]["foot_l"]["p"]
    assert foot == pytest.approx([0.1, 0.0, 0.02], abs=1e-3)
    assert walk[5]["joints"]["foot_l"]["p"] != pytest.approx(foot, abs=1e-2)
    missing = {"exception": "not part of this model"}
    actions = {a: missing for a in ("attack", "damage", "death")}
    actions |= {a: {"file": name, "clip": c} for a, c in (("idle", "Idle"), ("move", "Walk"))}
    units = tmp_path / "unidades.json"
    units.write_text(json.dumps({"units": [{"id": "hero", "actions": actions}]}))
    (tmp_path / "limites.json").write_text("{}")
    out = tmp_path / "out"
    report = run_check(units, tmp_path / "limites.json", out, datetime(2024, 1, 1, tzinfo=UTC))
    assert "2 clips measured" in report["summary"]
    assert [f for f in report["findings"] if f["rule"] == "curve-unfinished"] == []
    _blender(script, "render", str(out / "shots.json"), str(tmp_path), str(out))
    shots = json.loads((out / "shots.json").read_text())["shots"]
    assert len(shots) == 8
    assert all((out / shot["path"]).read_bytes()[:4] == b"\x89PNG" for shot in shots)


@pytest.mark.conformance
def test_blender_reports_a_model_without_mesh(tmp_path: Path) -> None:
    _blender(Path(__file__).with_name("make_model.py"), str(tmp_path / "hero"))
    out = tmp_path / "bare.sample.json"
    script = PACKAGE / "blender" / "sample.py"
    _blender(script, "sample", str(tmp_path / "hero-bare.glb"), str(out), "foot_l")
    assert load_sample(out.read_bytes())["has_mesh"] is False
