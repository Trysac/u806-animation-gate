"""Pure clip rules. Each rule returns findings in the C5 shape."""

from __future__ import annotations

import itertools
import math
from typing import Any

from .quat import angle_deg

ACTIONS = ("idle", "move", "attack", "damage", "death")

Finding = dict[str, Any]


def finding(
    rule: str,
    severity: str,
    subject: str,
    value: float | str | None,
    limit: float | str | None,
    message: str,
) -> Finding:
    """Build one finding; the message is capped at 200 characters."""
    return {
        "rule": rule,
        "severity": severity,
        "subject": subject,
        "value": value,
        "limit": limit,
        "message": message[:200],
    }


def _static(
    subject: str, clip: dict[str, Any], skel: dict[str, Any], lim: dict[str, float]
) -> list[Finding]:
    worst: float | None = None
    for frame in clip["frames"]:
        for joint, rest_q in skel["rest"].items():
            if joint in frame["joints"]:
                angle = angle_deg(frame["joints"][joint]["q"], rest_q)
                worst = angle if worst is None else max(worst, angle)
    tol = lim["tpose_tolerance_deg"]
    if worst is None or worst > tol:
        return []
    msg = f"every joint stays within {tol} deg of the rest pose in all frames"
    return [finding("static-rest-pose", "error", subject, round(worst, 4), tol, msg)]


def _skate(
    subject: str,
    clip: dict[str, Any],
    skel: dict[str, Any],
    lim: dict[str, float],
    in_place: bool,
    base_speed: float | None,
) -> list[Finding]:
    if in_place and base_speed is None:
        msg = "foot-skate needs base_speed_ms for an in-place clip"
        return [finding("not-measured", "info", subject, None, None, msg)]
    # In place, the floor moves under the clip: a planted foot must move at the base speed.
    base = (base_speed or 0.0) if in_place else 0.0
    frames = clip["frames"]
    dt = 1.0 / clip["fps"]
    out = []
    for foot in skel["feet"]:
        worst = 0.0
        for a, b in itertools.pairwise(frames):
            pa = a["joints"][foot]["p"]
            pb = b["joints"][foot]["p"]
            if max(pa[2], pb[2]) - lim["floor_height_m"] > lim["skate_m"]:
                continue
            speed = math.hypot(pb[0] - pa[0], pb[1] - pa[1]) / dt
            worst = max(worst, abs(speed - base))
        if worst > lim["skate_speed_ms"]:
            msg = f"foot {foot} slides on the floor"
            out.append(
                finding("foot-skate", "error", subject, round(worst, 4), lim["skate_speed_ms"], msg)
            )
    return out


def _loop(subject: str, clip: dict[str, Any], lim: dict[str, float]) -> list[Finding]:
    frames = clip["frames"]
    dt = 1.0 / clip["fps"]
    first = frames[0]["joints"]
    last = frames[-1]["joints"]
    pose = max(angle_deg(last[j]["q"], first[j]["q"]) for j in first)
    vel = 0.0
    if len(frames) >= 2:
        prev = frames[-2]["joints"]
        nxt = frames[1]["joints"]
        for j in first:
            v_end = [(last[j]["p"][i] - prev[j]["p"][i]) / dt for i in range(3)]
            v_start = [(nxt[j]["p"][i] - first[j]["p"][i]) / dt for i in range(3)]
            vel = max(vel, math.dist(v_end, v_start))
    msg = f"seam pose {pose:.2f} deg, velocity {vel:.2f} m/s"
    if pose > lim["loop_pose_deg"]:
        return [finding("loop-jump", "error", subject, round(pose, 4), lim["loop_pose_deg"], msg)]
    if vel > lim["loop_velocity_ms"]:
        limit = lim["loop_velocity_ms"]
        return [finding("loop-jump", "error", subject, round(vel, 4), limit, msg)]
    return []


def _bones(
    subject: str, clip: dict[str, Any], skel: dict[str, Any], lim: dict[str, float]
) -> list[Finding]:
    frames = clip["frames"]
    out = []
    for a, b in skel["bones"]:
        first = math.dist(frames[0]["joints"][a]["p"], frames[0]["joints"][b]["p"])
        if first <= 0:
            continue
        pct = max(
            abs(math.dist(f["joints"][a]["p"], f["joints"][b]["p"]) - first) / first * 100.0
            for f in frames
        )
        if pct > lim["bone_len_pct"]:
            msg = f"bone {a}-{b} changes length"
            out.append(
                finding("bone-length", "error", subject, round(pct, 4), lim["bone_len_pct"], msg)
            )
    return out


def _turn(subject: str, clip: dict[str, Any], lim: dict[str, float]) -> list[Finding]:
    frames = clip["frames"]
    worst = (0.0, "", 0)
    for i in range(1, len(frames)):
        for joint, cur in frames[i]["joints"].items():
            angle = angle_deg(cur["q"], frames[i - 1]["joints"][joint]["q"])
            if angle > worst[0]:
                worst = (angle, joint, i)
    if worst[0] > lim["sharp_turn_deg"]:
        msg = f"{worst[1]} turns {worst[0]:.1f} deg at frame {worst[2]}"
        limit = lim["sharp_turn_deg"]
        return [finding("sharp-turn", "error", subject, round(worst[0], 4), limit, msg)]
    return []


def _curves(subject: str, clip: dict[str, Any]) -> list[Finding]:
    last = len(clip["frames"]) - 1
    ends = clip["curve_end_frames"]
    if ends and min(ends) < last:
        msg = f"a curve ends at frame {min(ends)} before the last frame {last}"
        return [finding("curve-unfinished", "error", subject, min(ends), last, msg)]
    return []


def _penetration(
    subject: str, clip: dict[str, Any], skel: dict[str, Any], lim: dict[str, float]
) -> list[Finding]:
    parts = skel["parts"]
    linked = {frozenset(bone) for bone in skel["bones"]}
    names = sorted(parts)
    for index, frame in enumerate(clip["frames"]):
        for i, a in enumerate(names):
            for b in names[i + 1 :]:
                if frozenset((a, b)) in linked:
                    continue
                gap = math.dist(frame["joints"][a]["p"], frame["joints"][b]["p"])
                depth = parts[a] + parts[b] - gap
                if depth > lim["penetration_m"]:
                    msg = f"frame {index}: {a} and {b} overlap"
                    limit = lim["penetration_m"]
                    return [
                        finding("interpenetration", "warning", subject, round(depth, 4), limit, msg)
                    ]
    return []


def analyze_clip(
    subject: str,
    clip: dict[str, Any],
    skel: dict[str, Any],
    lim: dict[str, float],
    *,
    loop: bool,
    in_place: bool,
    base_speed: float | None,
) -> list[Finding]:
    """Run every geometric rule on one clip and return its findings.

    Foot contact is inferred from height (within ``skate_m`` of the floor) and horizontal speed.
    """
    out: list[Finding] = []
    out += _static(subject, clip, skel, lim)
    out += _skate(subject, clip, skel, lim, in_place, base_speed)
    if loop:
        out += _loop(subject, clip, lim)
    out += _bones(subject, clip, skel, lim)
    out += _turn(subject, clip, lim)
    out += _curves(subject, clip)
    out += _penetration(subject, clip, skel, lim)
    return out
