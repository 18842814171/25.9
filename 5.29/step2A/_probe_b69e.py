# -*- coding: utf-8 -*-
import json
from pathlib import Path

out = Path(__file__).resolve().parent / "output"
raw = Path(__file__).resolve().parent / "raw"

out_files = sorted(out.glob("2026.1-1-cleaned-*"))
raw_files = sorted(raw.glob("2026.1-1-cleaned-*"))
print("out", [f.name for f in out_files])
print("raw", [f.name for f in raw_files])


def load(p):
  with open(p, encoding="utf-8") as f:
    return json.load(f)


raw_geo = [f for f in raw_files if f.suffix == ".json" and "init-graph" not in f.name][0]
prims = load(raw_geo)
print("raw len", len(prims))

TARGET = (22080.0, 9663.0)
RADIUS = 800.0

b69e = None
near = []
for p in prims:
  h = str(p.get("handle", ""))
  if h.upper() == "B69E":
    b69e = p
  attrs = p.get("attributes") or {}
  pts = []
  typ = str(p.get("type", "")).upper()
  if typ == "LINE":
    s, e = attrs.get("start"), attrs.get("end")
    if s and e:
      pts = [s[:2], e[:2]]
  elif typ == "ARC":
    c = attrs.get("center")
    if c:
      pts = [c[:2]]
      # also endpoints approx via angles
      import math
      r = float(attrs.get("radius") or 0)
      sa = math.radians(float(attrs.get("start_angle") or 0))
      ea = math.radians(float(attrs.get("end_angle") or 0))
      pts.append([c[0] + r * math.cos(sa), c[1] + r * math.sin(sa)])
      pts.append([c[0] + r * math.cos(ea), c[1] + r * math.sin(ea)])
  elif typ == "LWPOLYLINE":
    for pt in attrs.get("points") or []:
      pts.append(pt[:2])
  for pt in pts:
    dx = float(pt[0]) - TARGET[0]
    dy = float(pt[1]) - TARGET[1]
    if dx * dx + dy * dy < RADIUS * RADIUS:
      near.append(p)
      break

print("B69E raw:", json.dumps(b69e, ensure_ascii=False, indent=2) if b69e else None)
print("near count", len(near))
seen = set()
for p in near:
  h = str(p.get("handle", ""))
  if h in seen:
    continue
  seen.add(h)
  typ = str(p.get("type", "")).upper()
  attrs = p.get("attributes") or {}
  if typ == "ARC":
    print(
      "  ARC", h,
      "center=", attrs.get("center"),
      "r=", attrs.get("radius"),
      "sa=", attrs.get("start_angle"),
      "ea=", attrs.get("end_angle"),
    )
  elif typ == "LINE":
    print("  LINE", h, "start=", attrs.get("start"), "end=", attrs.get("end"))
  else:
    print(" ", typ, h)

# arc_bend
arc_bend_path = [f for f in out_files if f.name.endswith("_arc_bend.json")][0]
arc_bend = load(arc_bend_path)
print("\n=== arc_bend near handles ===")
near_handles = {str(p.get("handle", "")) for p in near}
for rec in arc_bend.get("arcs") or []:
  ah = str(rec.get("arc_handle", ""))
  if ah in near_handles or ah.upper() == "B69E":
    print(json.dumps(rec, ensure_ascii=False))

# also any arc that mentions B69E as line
print("\n=== arc_bend records involving B69E as line ===")
for rec in arc_bend.get("arcs") or []:
  if "B69E" in (str(rec.get("line1")), str(rec.get("line2")), str(rec.get("arc_handle"))):
    print(json.dumps(rec, ensure_ascii=False))

# status summary
from collections import Counter
c = Counter(str(r.get("status")) for r in (arc_bend.get("arcs") or []))
print("status counts:", dict(c))
print("drawing_scale:", arc_bend.get("drawing_scale"))

# arc_line_normalize
aln = load([f for f in out_files if f.name.endswith("_arc_line_normalize.json")][0])
print("\n=== clipped lines ===")
for el in aln.get("elements") or []:
  print(el.get("handle"), el.get("attributes"))

# unmodified: B69E and nearby arcs
unmod = load([f for f in out_files if f.name.endswith("_unmodified_elements.json")][0])
print("\n=== unmodified B69E / nearby ARCs ===")
for el in unmod.get("elements") or []:
  h = str(el.get("handle", ""))
  typ = str(el.get("type", "")).upper()
  if h.upper() == "B69E" or (h in near_handles and typ == "ARC"):
    print(typ, h, el.get("attributes"))

# normalized_geometry: handles related to B69E / _seg
ng = load([f for f in out_files if f.name.endswith("_normalized_geometry.json")][0])
print("\n=== normalized geometry around target / B69E ===")
hits = []
for el in ng.get("elements") or []:
  h = str(el.get("handle", ""))
  if "B69E" in h.upper() or any(hh in h for hh in near_handles if str(el.get("type","")).upper()=="LINE" and ("_seg" in h or h in near_handles)):
    attrs = el.get("attributes") or {}
    s, e = attrs.get("start"), attrs.get("end")
    if not s or not e:
      continue
    mx = (float(s[0]) + float(e[0])) / 2
    my = (float(s[1]) + float(e[1])) / 2
    dx, dy = mx - TARGET[0], my - TARGET[1]
    if "B69E" in h.upper() or dx * dx + dy * dy < RADIUS * RADIUS:
      hits.append((h, s, e))

# also any seg whose parent arc is nearby
for el in ng.get("elements") or []:
  h = str(el.get("handle", ""))
  attrs = el.get("attributes") or {}
  s, e = attrs.get("start"), attrs.get("end")
  if not s or not e:
    continue
  for pt in (s, e):
    dx = float(pt[0]) - TARGET[0]
    dy = float(pt[1]) - TARGET[1]
    if dx * dx + dy * dy < 200 * 200:
      hits.append((h, s, e))
      break

seen_h = set()
for h, s, e in hits:
  if h in seen_h:
    continue
  seen_h.add(h)
  print(h, "start=", s, "end=", e)

print("normalized hit count", len(seen_h))
print("arc_line_normalize count", len(aln.get("elements") or []))
print("consumed arcs estimate: total ARC in raw vs unmodified")
raw_arcs = [p for p in prims if str(p.get("type","")).upper()=="ARC"]
unmod_arcs = [p for p in unmod.get("elements") or [] if str(p.get("type","")).upper()=="ARC"]
print("raw ARC", len(raw_arcs), "unmod ARC", len(unmod_arcs), "consumed", len(raw_arcs)-len(unmod_arcs))
# which arcs consumed
raw_ah = {str(p["handle"]) for p in raw_arcs}
unmod_ah = {str(p["handle"]) for p in unmod_arcs}
consumed = sorted(raw_ah - unmod_ah)
print("consumed handles", consumed)
for p in raw_arcs:
  if str(p["handle"]) in consumed:
    a = p["attributes"]
    print("  consumed ARC", p["handle"], "c=", a.get("center"), "r=", a.get("radius"))
