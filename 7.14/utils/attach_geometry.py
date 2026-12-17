"""Point-to-centerline geometry helpers."""

from __future__ import annotations

import math
from typing import Any

import numpy as np


def point_to_segment(
    px: float,
    py: float,
    ax: float,
    ay: float,
    bx: float,
    by: float,
) -> tuple[float, float, float, float]:
    """Return (distance, foot_x, foot_y, t) for point P to segment AB.

    Parameter t is clamped to [0, 1].
    """
    a = np.asarray([ax, ay], dtype=float)
    b = np.asarray([bx, by], dtype=float)
    p = np.asarray([px, py], dtype=float)
    ab = b - a
    length_sq = float(np.dot(ab, ab))
    if length_sq <= 1e-18:
        foot = a
        t = 0.0
    else:
        t = float(np.dot(p - a, ab) / length_sq)
        t = max(0.0, min(1.0, t))
        foot = a + t * ab
    dist = float(np.linalg.norm(p - foot))
    return dist, float(foot[0]), float(foot[1]), t


def centerline_angle_deg(start: Any, end: Any) -> float:
    """Azimuth of segment start->end in degrees."""
    dx = float(end[0]) - float(start[0])
    dy = float(end[1]) - float(start[1])
    return math.degrees(math.atan2(dy, dx))


def undirected_angle_diff_deg(a: float, b: float) -> float:
    """Smallest undirected angle between two directions in [0, 90].

    Text reading direction and centerline polarity are both 180-degree
    ambiguous, so differences wrap on 180 and fold into [0, 90].
    """
    d = abs(float(a) - float(b)) % 180.0
    return min(d, 180.0 - d)


def nearest_centerline(
    px: float,
    py: float,
    centerlines: list[dict[str, Any]],
    *,
    text_rotation_deg: float | None = None,
    orientation_tol_deg: float | None = None,
) -> dict[str, Any] | None:
    """Pick the nearest centerline; optionally require orientation match.

    When ``text_rotation_deg`` and ``orientation_tol_deg`` are both set,
    only centerlines whose undirected angle to the text stays within the
    tolerance are considered. If that filter empties the set, return None
    (do not fall back to an orthogonal nearest neighbor).
    """
    require_orient = (
        text_rotation_deg is not None and orientation_tol_deg is not None
    )
    tol = float(orientation_tol_deg) if orientation_tol_deg is not None else 0.0

    best: dict[str, Any] | None = None
    best_dist = float("inf")
    for item in centerlines:
        start = item["start"]
        end = item["end"]
        cl_ang = centerline_angle_deg(start, end)
        angle_diff = None
        if require_orient:
            angle_diff = undirected_angle_diff_deg(
                float(text_rotation_deg), cl_ang
            )
            if angle_diff > tol:
                continue
        dist, fx, fy, t = point_to_segment(
            px, py, float(start[0]), float(start[1]), float(end[0]), float(end[1])
        )
        if dist < best_dist:
            best_dist = dist
            best = {
                "centerline_id": str(item["id"]),
                "distance": dist,
                "foot_x": fx,
                "foot_y": fy,
                "t": t,
                "role": item.get("role"),
                "width": item.get("width"),
                "centerline_angle_deg": cl_ang,
                "angle_diff_deg": angle_diff,
            }
    return best
