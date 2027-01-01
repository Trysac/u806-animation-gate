"""Core purity and the Blender sampler (the sampler test needs Blender and is CI-only)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "animation_gate"


def test_core_never_imports_blender_api() -> None:
    for path in (PACKAGE / "core").glob("*.py"):
        assert "bpy" not in path.read_text(encoding="utf-8")
    others = [p for p in PACKAGE.rglob("*.py") if p.name != "sample.py"]
    for path in others:
        assert "import bpy" not in path.read_text(encoding="utf-8")


@pytest.mark.conformance
def test_blender_sampler_on_empty_scene(tmp_path: Path) -> None:
    exe = shutil.which("blender")
    if exe is None:
        pytest.skip("blender is not installed: sampler test skipped, not run")
    script = PACKAGE / "blender" / "sample.py"
    out = tmp_path / "empty.sample.json"
    cmd = [exe, "-b", "--factory-startup", "--python", str(script), "--", str(out)]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=300)
    assert proc.returncode == 0
    assert json.loads(out.read_text())["clips"] == {}
