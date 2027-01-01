# Architecture

`animation_gate` is split in three layers.

- `core/` holds the pure rules (`rules.py`) and quaternion maths (`quat.py`). No I/O, no Blender import.
- `loader.py`, `events.py`, `schema.py`, `check.py` and `cli.py` read bounded inputs, validate them (C6 unit list, limits file, sampler JSON), run the rules and write the C5 report and contact sheets.
- `blender/sample.py` is the only file that imports `bpy`; it runs as a separate process and writes the per-frame JSON that the gate measures.

## Decisions

- Findings carry a severity only. The run verdict is `fail` with any `error`, else `not_measured` when a `not-measured` finding exists, else `pass`. `interpenetration` is a warning and `declared-code` is an info.
- Limits: JSON files are capped at 64 MiB, 10000 units, 100000 frames per clip, 1024 joints and 64 interpenetration parts. Every failure raises `AnimGateError` with a stable `code`.
- Reports are sorted and written with sorted keys, so two runs differ only in `date`.
- Hit events come only from `.meta` or `<file>.events.json`.
