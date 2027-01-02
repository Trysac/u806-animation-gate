# trysac-animation-gate

> **Level: L1.** Tested on 2027-01-01 with Blender 5.2.3, on Windows. The clips that must fail were proven in Blender. The pass cases that the tool needs for L2, animations approved by a person, were not run. CI does not run the engine. Cases, results and limits: [evidence/2027-01-01](evidence/2027-01-01/README.md).

Gate for skeletal animation clips. It checks, for every unit of a game, that the five actions (`idle`, `move`, `attack`, `damage`, `death`) are present, that no clip is a static T-pose, that loops close, that feet do not skate, that bone lengths hold and that attacks carry a hit event. Each clip is reported as pass, fail or not measured.

## Problem

A hero shipped in T-pose, units had no reaction to damage and attacks had no gesture. Each defect was found by playing the game, because nothing checked the clips of every unit beforehand. `animation_gate` runs these checks over a unit list and writes a machine-readable report.

## Install

Install from the repository:

```
pip install git+https://github.com/Trysac/u806-animation-gate
```

The package has no runtime dependencies and requires Python 3.11 or newer. The package is imported as `animation_gate`.

## Usage

```
python -m animation_gate check --units unidades.json --limits limites.json --out salida/
```

```python
from datetime import UTC, datetime
from pathlib import Path

from animation_gate import run_check

report = run_check(Path("unidades.json"), Path("limites.json"), Path("salida"), datetime.now(UTC))
print(report["verdict"])
```

## Public API

- `animation_gate.run_check(units_path, limits_path, out_dir, now) -> dict`: checks every unit, writes `report.json` and the contact sheets into `out_dir`, and returns the report. Paths inside the unit list are relative to the folder of `units_path`. `now` is injected so that two runs differ only in `date`.
- `animation_gate.AnimGateError`: raised for invalid or oversized inputs. Its `code` attribute is a stable identifier (for example `missing-input`, `bad-json`, `bad-units`, `bad-limits`, `bad-sample`, `bad-events`).
- `animation_gate.__version__`.
- CLI exit codes: 0 pass (also advisory), 1 fail, 2 input error, 3 not measured.

Output: `report.json` follows the contract `tool-report.v1` (`tool`, `tool_version`, `date`, `inputs`, `config_sha256`, `verdict`, `findings`, `summary`). A finding has a `rule`, a `severity` (`info`, `warning` or `error`), a `subject`, a `value`, a `limit` and a `message`. The run verdict is `fail` with any `error` finding, else `not_measured` when something could not be measured, else `pass`. Each clip also gets a local HTML contact sheet in `contact/` showing the first, hit, middle and last frame, with relative image paths `../frames/<unit>/<action>/<label>.png`.

Inputs: the unit list follows `unit-list.v1`. Every threshold and clip flag (`loop`, `in_place`, `base_speed_ms`, `declared-code`) lives in `limites.json`, keyed by file and clip. Both schemas ship in `src/animation_gate/schemas/`. Files are bounded: 64 MiB per JSON file, 10000 units, 100000 frames per clip, 1024 joints and 64 interpenetration parts.

## How it measures

1. `src/animation_gate/blender/sample.py` runs inside Blender as a separate process. `sample` imports an `.fbx`, `.glb`, `.gltf` or `.blend` file and writes `<file>.sample.json` with per-frame joint positions (world space, metres) and quaternions; importer prefixes such as `Armature|` are dropped from clip names. It is the only module that imports `bpy`. A unit whose sample is missing is reported as not measured.
2. The pure rules in `src/animation_gate/core/` read that JSON. Rotation angles always come from quaternions with the sign corrected, never from Euler angles.
3. Hit events are read only from the Unity `.meta` of the file or from `<file>.events.json`, never from the FBX.
4. `check` writes `shots.json`, the list of frames each contact sheet shows. `render` makes those images in Blender; until it runs, the sheets have no pictures.

```
blender -b --factory-startup --python-exit-code 1 --python sample.py -- sample hero.fbx hero.fbx.sample.json foot_l,foot_r
python -m animation_gate check --units unidades.json --limits limites.json --out out
blender -b --factory-startup --python-exit-code 1 --python sample.py -- render out/shots.json . out
```

Foot contact is inferred, not read from the animation: a foot is in contact in a frame pair when its height is within `skate_m` of the floor (`floor_height_m`) in both frames. Its horizontal speed is compared with `skate_speed_ms`. In an in-place clip the floor moves under the feet, so the value compared is the difference, in either direction, between the foot speed and `base_speed_ms`. An in-place clip without `base_speed_ms` is reported as not measured.

## Limits you must review

The default thresholds, including the foot-skate values, are starting values that are not validated against production data. Keep them configurable and tune them in `limites.json`.

The gate does not judge whether an animation looks good, and no clip quality is judged by eye. Retargeting and motion editing are not provided.

Security notes: see [docs/SECURITY.md](docs/SECURITY.md).

## Deviations from the request

- The Python module is `animation_gate` (from the identity), not `anim_gate`.
- No console script is installed; use `python -m animation_gate`.
- The schemas live in the package, not in a top-level `schemas/` folder.
- The Blender-dependent test is marked `conformance` and builds a model, samples it, checks it and renders its sheets. It looks for Blender in `BLENDER` and then in `PATH`, and is skipped, with the reason printed, when Blender is missing. The clip-rule tests use generated synthetic joint arrays.
