# Engine evidence, 2027-01-01

- Level: **L1**
- Engine: Blender 5.2.3
- System: Windows 11
- Tool commit: `2a6d0761`, or the last commit before it for the cases run earlier that day

The level holds only for this engine and version.

| Case | Expected | Observed |
|---|---|---|
| Generated unit with five correct clips (FBX and GLB) | pass, exit 0 | pass, exit 0 |
| T-pose | fail | `static-rest-pose`, exit 1 |
| Loop that jumps | fail | loop opens by 28.6 degrees, exit 1 |
| Feet that skate | fail | foot skate and loop speed reported, exit 1 |
| Attack without a hit event | fail | `missing-event`, exit 1 |
| Unit without a death clip | rejected | unit list refused, exit 2, no report written |

## Reports

Reports written by the tool in these runs:

- [good-fbx.report.json](good-fbx.report.json)
- [good-glb.report.json](good-glb.report.json)
- [tpose-fbx.report.json](tpose-fbx.report.json)
- [tpose-glb.report.json](tpose-glb.report.json)
- [loop-jump-fbx.report.json](loop-jump-fbx.report.json)
- [loop-jump-glb.report.json](loop-jump-glb.report.json)
- [foot-skate-fbx.report.json](foot-skate-fbx.report.json)
- [foot-skate-glb.report.json](foot-skate-glb.report.json)
- [no-event-fbx.report.json](no-event-fbx.report.json)
- [no-event-glb.report.json](no-event-glb.report.json)

## Limits

- Every clip is generated. The limits have not been tuned with approved animations.
- `loop_velocity_ms` compares one frame before and after the seam, so a fast but smooth run cycle could be reported.
