# Security notes

## Threat model

`trysac-animation-gate` reads local JSON files and writes a report and HTML files. It has no network access and no runtime dependencies.

Defended:
- Oversized inputs: JSON files above 64 MiB are rejected; the unit list is capped at 10000 units, clips at 100000 frames, 1024 joints and 64 interpenetration parts.
- Malformed or hostile JSON: parse errors and recursion errors are mapped to `AnimGateError` with a stable code.
- Path escape in the unit list: file entries must be relative and may not contain `..`, and absolute paths are rejected.
- HTML injection in contact sheets: unit ids and action names are HTML-escaped.
- Non-finite numbers are rejected in samples, limits and events.

Not defended:
- The gate does not sandbox the Blender sampler, which runs as a separate process with the privileges of the user who starts it.
- Symbolic links inside the input folder are not resolved against a fixed root; the caller is trusted to provide the folder.
- The thresholds are unvalidated starting values; a wrong threshold gives wrong verdicts, not a security failure.
- No signature or integrity check is made on inputs beyond recording their SHA-256 in the report.

## Supply chain

The project has no runtime dependencies. Dependabot and pinned CI actions are used for the development tooling.

To report a vulnerability, see [SECURITY.md](../SECURITY.md).
