# animation-gate

[![PyPI version](https://img.shields.io/pypi/v/trysac-animation-gate)](https://pypi.org/project/trysac-animation-gate/)
[![License: MIT](https://img.shields.io/pypi/l/trysac-animation-gate)](LICENSE)
[![CI](https://github.com/Trysac/u806-animation-gate/actions/workflows/ci.yml/badge.svg)](https://github.com/Trysac/u806-animation-gate/actions/workflows/ci.yml)

Gate for skeletal animation clips that checks T-pose, loop seams, foot skating, attack events and unit coverage, and reports each clip as pass, fail or not measured

## Problem

Describe in two or three sentences the concrete problem this utility solves, who hits it, and what
they do today without it. Replace this paragraph when the first real feature lands.

## Install

```sh
pip install trysac-animation-gate
# or
uv add trysac-animation-gate
```

Requires Python 3.11 or newer. No runtime dependencies.

## Usage

```python
import animation_gate

# normalize() trims surrounding whitespace and lower-cases the text.
print(animation_gate.normalize("  Hello World "))  # -> "hello world"

# Blank input is rejected explicitly instead of returning an empty string.
try:
    animation_gate.normalize("   ")
except ValueError as exc:
    print(f"rejected: {exc}")
```

## Documentation

- [Architecture](docs/ARCHITECTURE.md) and [decisions](docs/decisions/)
- [Testing](docs/TESTING.md) and [security](docs/SECURITY.md)
- [Project record](docs/PROJECT.md) and [stack](docs/STACK.md)
- [Changelog](CHANGELOG.md) and [contributing guide](CONTRIBUTING.md)

## How to verify

Run `make ci` from the repository root. It runs the same gate as the factory and CI, and it must pass before a pull request.

## License

[MIT](LICENSE) (c) 2026 Miguel Gomez
