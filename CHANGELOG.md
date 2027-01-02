# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Add the results of the engine run of 2027-01-01 in `evidence/`, and state the tested level and engine in the README.
- Add `animation_gate`: a gate for skeletal animation clips with T-pose, loop, foot-skate, bone-length, event and unit-coverage rules, a `tool-report.v1` report and HTML contact sheets.
- Initial project structure from the factory utility template.
- Write `shots.json` and add a `render` mode to the Blender script, which makes the contact-sheet images.

### Fixed

- Sample `.fbx`, `.glb` and `.gltf` files: import the model, read curves through action slots (Blender 5 removed `Action.fcurves`), use world space and drop importer prefixes from clip names.
- Flag a planted foot that moves slower than `base_speed_ms` in an in-place clip, not only a faster one.
- Ignore the bone shape mesh that the glTF importer adds, which spoiled the framing and made a file without a mesh look valid.
- Keep the clip name when a Unity `.meta` file has named curves before its events.
