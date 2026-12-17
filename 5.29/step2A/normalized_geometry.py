"""Step 2A normalized geometry merge (arc clips + unmodified LINE/LWPOLYLINE/ARC)."""

from __future__ import annotations

import math
from typing import Any

# Angular step for ARC / bulge tessellation (degrees). Keeps chord count modest
# without needing drawing-scale medians at merge time.
_ARC_SEGMENT_DEG = 30.0
_MIN_ARC_SEGMENTS = 2


def _make_line_seg(
  handle: str,
  x0: float,
  y0: float,
  x1: float,
  y1: float,
  *,
  elevation: float = 0.0,
  layer: Any = None,
) -> dict[str, Any] | None:
  length = math.hypot(x1 - x0, y1 - y0)
  if length < 1e-8:
    return None
  seg: dict[str, Any] = {
    "handle": handle,
    "type": "LINE",
    "attributes": {
      "start": [x0, y0, elevation],
      "end": [x1, y1, elevation],
    },
  }
  if layer is not None:
    seg["layer"] = layer
  return seg


def _arc_angle_span_rad(start_angle_deg: float, end_angle_deg: float) -> tuple[float, float]:
  """DXF ARC is CCW from start_angle to end_angle; return (sa, ea) with ea > sa."""
  sa = math.radians(float(start_angle_deg))
  ea = math.radians(float(end_angle_deg))
  while ea <= sa + 1e-12:
    ea += 2.0 * math.pi
  return sa, ea


def _sample_arc_points(
  cx: float,
  cy: float,
  radius: float,
  sa: float,
  ea: float,
) -> list[tuple[float, float]]:
  """Sample CCW arc including both endpoints."""
  r = float(radius)
  if r < 1e-8:
    return []
  span = ea - sa
  n = max(_MIN_ARC_SEGMENTS, int(math.ceil(abs(span) / math.radians(_ARC_SEGMENT_DEG))))
  pts: list[tuple[float, float]] = []
  for i in range(n + 1):
    t = sa + span * (i / n)
    pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
  return pts


def _lines_from_polyline_points(
  handle: str,
  pts: list[tuple[float, float]],
  *,
  elevation: float = 0.0,
  layer: Any = None,
  handle_prefix: str | None = None,
) -> list[dict[str, Any]]:
  prefix = handle_prefix if handle_prefix is not None else handle
  segments: list[dict[str, Any]] = []
  for k in range(len(pts) - 1):
    x0, y0 = pts[k]
    x1, y1 = pts[k + 1]
    seg = _make_line_seg(
      f"{prefix}_seg{k}",
      x0, y0, x1, y1,
      elevation=elevation,
      layer=layer,
    )
    if seg is not None:
      segments.append(seg)
  return segments


def _expand_arc(row: dict[str, Any]) -> list[dict[str, Any]]:
  """Tessellate an ARC primitive into LINE chords (kept for roadway curves)."""
  attrs = row.get("attributes", {})
  center = attrs.get("center")
  radius = attrs.get("radius")
  if center is None or radius is None:
    return []
  cx, cy = float(center[0]), float(center[1])
  elevation = float(center[2]) if len(center) > 2 else float(attrs.get("elevation", 0.0))
  sa, ea = _arc_angle_span_rad(
    attrs.get("start_angle", 0.0),
    attrs.get("end_angle", 0.0),
  )
  pts = _sample_arc_points(cx, cy, float(radius), sa, ea)
  handle = str(row.get("handle", "unknown"))
  layer = row.get("layer") or attrs.get("layer")
  return _lines_from_polyline_points(
    handle, pts, elevation=elevation, layer=layer,
  )


def _sample_bulge_points(
  x0: float, y0: float, x1: float, y1: float, bulge: float,
) -> list[tuple[float, float]]:
  """Sample points along a LWPOLYLINE bulge arc from start to end.

  Bulge = tan(included_angle / 4); sign >0 is CCW, <0 is CW (AutoCAD).
  Center uses Lee Mac's formula (same as ezdxf.math.bulge_center).
  """
  if abs(bulge) < 1e-12:
    return [(x0, y0), (x1, y1)]
  chord = math.hypot(x1 - x0, y1 - y0)
  if chord < 1e-8:
    return []

  # Signed radius and center (Lee Mac / ezdxf)
  r_signed = chord * (1.0 + bulge * bulge) / (4.0 * bulge)
  chord_ang = math.atan2(y1 - y0, x1 - x0)
  to_center = chord_ang + (math.pi / 2.0 - 2.0 * math.atan(bulge))
  cx = x0 + r_signed * math.cos(to_center)
  cy = y0 + r_signed * math.sin(to_center)
  r = abs(r_signed)
  if r < 1e-8:
    return [(x0, y0), (x1, y1)]

  theta = 4.0 * math.atan(bulge)  # signed sweep start to end
  a0 = math.atan2(y0 - cy, x0 - cx)
  n = max(
    _MIN_ARC_SEGMENTS,
    int(math.ceil(abs(theta) / math.radians(_ARC_SEGMENT_DEG))),
  )
  pts: list[tuple[float, float]] = []
  for i in range(n + 1):
    t = a0 + theta * (i / n)
    pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
  # Snap endpoints to exact polyline vertices (avoid float drift)
  pts[0] = (x0, y0)
  pts[-1] = (x1, y1)
  return pts


def _expand_lwpolyline(row: dict[str, Any]) -> list[dict[str, Any]]:
  """Expand a LWPOLYLINE into LINE segments.

  Straight spans become one LINE each. Non-zero bulge spans are tessellated
  into chord LINEs so curved roadway walls are not dropped at merge.
  """
  attrs = row.get("attributes", {})
  points = attrs.get("points", [])
  if not points:
    return []

  handle = str(row.get("handle", "unknown"))
  layer = row.get("layer") or attrs.get("layer")
  elevation = float(attrs.get("elevation", 0.0) or 0.0)
  closed = attrs.get("closed", False)

  pt_list = list(points)
  if closed:
    pt_list = pt_list + [pt_list[0]]

  segments: list[dict[str, Any]] = []
  seg_idx = 0
  for k in range(len(pt_list) - 1):
    p0 = pt_list[k]
    p1 = pt_list[k + 1]
    bulge = float(p0[4]) if len(p0) > 4 else 0.0
    x0, y0 = float(p0[0]), float(p0[1])
    x1, y1 = float(p1[0]), float(p1[1])

    if abs(bulge) < 1e-12:
      seg = _make_line_seg(
        f"{handle}_seg{seg_idx}",
        x0, y0, x1, y1,
        elevation=elevation,
        layer=layer,
      )
      seg_idx += 1
      if seg is not None:
        segments.append(seg)
      continue

    pts = _sample_bulge_points(x0, y0, x1, y1, bulge)
    for i in range(len(pts) - 1):
      seg = _make_line_seg(
        f"{handle}_seg{seg_idx}",
        pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
        elevation=elevation,
        layer=layer,
      )
      seg_idx += 1
      if seg is not None:
        segments.append(seg)
  return segments


def merge_normalized_elements(
  arc_lines_doc: dict[str, Any],
  unmodified_doc: dict[str, Any],
) -> list[dict[str, Any]]:
  """
  Merge arc_line_normalize and unmodified_elements into one LINE list.

  Clipped lines take precedence when the same handle appears in both inputs.
  LWPOLYLINE primitives are expanded into individual LINE segments (bulge
  spans tessellated). Retained ARC primitives are tessellated into LINE chords.
  Refuge-connection ARCs already consumed by arc_normalize never appear here.
  """
  merged: dict[str, dict[str, Any]] = {}
  for row in arc_lines_doc.get("elements") or []:
    if str(row.get("type", "")).upper() != "LINE":
      continue
    merged[str(row["handle"])] = row

  for row in unmodified_doc.get("elements") or []:
    typ = str(row.get("type", "")).upper()
    if typ == "LINE":
      handle = str(row["handle"])
      if handle not in merged:
        merged[handle] = row
    elif typ == "LWPOLYLINE":
      for seg in _expand_lwpolyline(row):
        handle = str(seg["handle"])
        if handle not in merged:
          merged[handle] = seg
    elif typ == "ARC":
      for seg in _expand_arc(row):
        handle = str(seg["handle"])
        if handle not in merged:
          merged[handle] = seg

  return [merged[h] for h in sorted(merged)]


def normalized_geometry_to_json(
  elements: list[dict[str, Any]],
  *,
  source_stem: str,
) -> dict[str, Any]:
  return {
    "kind": "normalized_geometry",
    "schema_version": 1,
    "source_stem": source_stem,
    "elements": elements,
  }
