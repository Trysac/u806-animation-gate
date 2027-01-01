# Project record

## Objective

Gate for skeletal animation clips that checks T-pose, loop seams, foot skating, attack events and unit coverage, and reports each clip as pass, fail or not measured. It addresses defects that were previously found only by playing the game.

## Scope

- In scope: checking the five actions of every unit (`idle`, `move`, `attack`, `damage`, `death`) for presence, static T-pose, loop seams, foot skating, bone length changes, sharp turns, unfinished curves, interpenetration (warning only), and hit events on attacks; writing a `tool-report.v1` report and local HTML contact sheets; a Python API (`run_check`) and a CLI (`python -m animation_gate check`).
- Out of scope: retargeting, motion editing, and judging whether an animation is good. No clip quality is judged by eye.

## Timeline

| Date | Event                                                 |
| ---- | ----------------------------------------------------- |
| 2026 | Repository created from the factory utility template. |

## Effort metrics

Measured values only; a value that has not been measured stays "pending measurement".

| Metric                  | Value               |
| ----------------------- | ------------------- |
| Tokens (input / output) | 431544 / 80328      |
| Hours (human)           | pending measurement |
| Cost (USD)              | 0.5521              |
