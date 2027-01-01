# Separate the Blender sampler from pure clip rules

Status: accepted (generated, pending human review)

## Context

Clip checks must run deterministically in CI without Blender, but the animation data can only be read by Blender.

## Decision

A Blender-only script writes per-frame joint positions and quaternions to a sample JSON; a pure Python core measures that JSON and emits a tool-report.v1 report. Angles use sign-corrected quaternions, and events come only from Unity .meta or side files.

## Consequences

Rules are unit-testable with synthetic joint arrays and the report is byte-stable apart from the date. A unit without sampler output is reported as not measured instead of guessed. The sampler itself is only exercised in CI where Blender is installed.
