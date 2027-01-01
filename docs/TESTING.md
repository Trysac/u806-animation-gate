# Testing

## Running

```sh
uv run pytest --cov=animation_gate   # tests with coverage report
uv run python scripts/check.py      # every gate, as CI runs it
```

## Test files

- `tests/test_animation_gate.py`: core rules and the check pipeline on generated synthetic joint arrays and folders, including failing cases for a T-pose, a loop jump, a skating foot, an attack without a hit event and a unit without a death clip.
- `tests/test_inputs.py`: validation of the unit list, limits file, sampler JSON and events files, including bounded-size and malformed-input errors.
- `tests/test_blender.py`: the Blender sampler. It is marked `conformance` and is skipped, with the reason printed, when Blender is not available.
- `tests/synth.py`: helper that generates the synthetic joint arrays used by the tests.
- `tests/conftest.py` holds shared fixtures when present.

## Policy

- Branch coverage of `src/animation_gate` must stay at or above 85 %.
- Tests exercise the public API and assert return values, raised exceptions and their messages.
- Tests are deterministic: no network and no wall clock.

## Conformance tier

Tests that need an external tool are marked `@pytest.mark.conformance`. They are skipped locally when the tool is missing and report the skip reason.
