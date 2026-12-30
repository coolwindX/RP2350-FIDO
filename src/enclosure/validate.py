"""All pass/fail decisions use geometry or files reread from disk, in mm."""

from itertools import combinations

import cadquery as cq
import numpy as np
import trimesh

from .config import require
from .geometry import compound, cyl

VOL_EPS = 1e-6


def dimensions(s):
    bb = s.BoundingBox()
    return np.array([bb.xlen, bb.ylen, bb.zlen])


def solid(name, s):
    ok = s.isValid() and len(s.Solids()) == 1 and s.Volume() > VOL_EPS
    require(ok, f"Invalid or disconnected part: {name}")
    return {"valid": ok, "mm": dimensions(s).round(5).tolist(), "mm3": round(s.Volume(), 6)}


def mesh(path, shape):
    obj = trimesh.load_mesh(path, process=True)
    edge_counts = np.bincount(obj.edges_unique_inverse)
    delta = abs(obj.extents - dimensions(shape)).max()
    checks = {
        "watertight": bool(obj.is_watertight),
        "consistent_winding": bool(obj.is_winding_consistent),
        "positive_volume": bool(obj.volume > 0),
        "non_manifold_edges": int(np.count_nonzero(edge_counts != 2)),
        "degenerate": int((~obj.nondegenerate_faces(1e-7)).sum()),
        "components": int(obj.body_count),
        "max_size_error_mm": round(float(delta), 6),
        "faces": len(obj.faces),
    }
    require(
        obj.is_volume
        and checks["non_manifold_edges"] == 0
        and checks["degenerate"] == 0
        and obj.body_count == 1
        and delta < 0.025
        and abs(obj.volume / shape.Volume() - 1) < 0.005,
        f"STL failed: {path.name} {checks}",
    )
    return checks


def no_overlap(name, x, y):
    v = sum(abs(s.Volume()) for s in x.intersect(y).Solids())
    require(v <= VOL_EPS, f"{name} interference {v:.7g} mm³")
    return round(v, 8)


def wall_checks(model):
    c = model.config
    a, b = c.assembly, c.buttons
    lo, hi = model.parts["enclosure_bottom"], model.parts["enclosure_top"]

    def probe(name, obj, p, q):
        edge = cq.Edge.makeLine(p, q)
        size = sum(line.Length() for line in edge.intersect(obj).Edges())
        require(size >= c.manufacturing.minimum_wall - 1e-6, f"{name} wall {size:.3f} mm")
        return round(size, 5)

    k = b.boot
    return {
        name: probe(name, *args)
        for name, args in {
            "bottom": (lo, (0, 0, c.base - 1), (0, 0, 0)),
            "roof": (hi, (0, 0, c.seam), (0, 0, c.zmax + 1)),
            "side": (lo, (0, c.W, 1), (0, c.out + 1, 1)),
            "groove": (lo, (a.bead_x, c.W, c.beam), (a.bead_x, c.out + 1, c.beam)),
            "tongue": (hi, (0, c.W - 2, c.beam), (0, c.out, c.beam)),
            "notch": (lo, (0, c.W, c.seam - 0.001), (0, c.out + 1, c.seam - 0.001)),
            "post_pocket": (lo, (c.L, k.y, c.stop - 0.1), (c.end + 1, k.y, c.stop - 0.1)),
            "cap_stop": (hi, (k.x + 1.6, k.y, c.key - 1), (k.x + 1.6, k.y, c.stop + 0.1)),
            "front": (hi, (c.front - 1, 0, c.beam), (c.nose + 1, 0, c.beam)),
        }.items()
    }


def motion(model, name):
    c = model.config
    b = c.buttons
    k = getattr(b, name)
    cap = model.parts["button_" + name]
    lid = model.parts["enclosure_top"]
    base = model.parts["enclosure_bottom"]
    other = model.parts["button_" + ("reset" if name == "boot" else "boot")]
    # Bounding box rejection only trims the set of non-target parts tested by OCC.
    bb = cap.BoundingBox()
    nearby = []
    for label, (shape, _) in model.board.items():
        q = shape.BoundingBox()
        if (
            label != name + "_switch"
            and q.zmax >= bb.zmin - b.max_travel
            and q.xmax >= bb.xmin
            and q.xmin <= bb.xmax
        ):
            nearby.append(shape)
    frame = c.pcb.thickness + c.estimate.switch_frame_height
    up = cap.translate((0, 0, 0.04)).intersect(lid).Volume()
    down = cap.translate((0, 0, -b.max_travel - 0.04)).intersect(lid).Volume()
    require(min(up, down) > VOL_EPS, name + " missing positive travel stop")
    results = []
    for travel in [0, b.rest_gap / 2, b.rest_gap, b.rest_gap + b.trigger_travel, b.max_travel]:
        moved = cap.translate((0, 0, -travel))
        stroke = max(0, travel - b.rest_gap)
        plunger = cyl(k.x, k.y, c.estimate.plunger_diameter / 2, frame, c.key - stroke)
        target_gap = moved.distance(plunger)
        require(abs(target_gap - max(0, b.rest_gap - travel)) < 1e-5, name + " misses target")
        touches = {}
        for key, shape in [
            ("lid", lid),
            ("base", base),
            ("other_cap", other),
            ("plunger", plunger),
            ("non_target", compound(nearby)),
        ]:
            touches[key] = no_overlap(f"{name}@{travel:.3f} vs {key}", moved, shape)
        results.append(
            {
                "travel": round(travel, 4),
                "stroke": round(stroke, 4),
                "gap": round(target_gap, 4),
                "intersections_mm3": touches,
            }
        )
    # Check insertion from the underside and the rotation into the two saddles.
    axis = ((k.x, k.y, 0), (k.x, k.y, 1))
    for angle in range(-90, 1, 15):
        turned = cap.rotate(*axis, angle)
        no_overlap(f"{name} turn {angle}", turned, lid)
        if angle == -90:
            for dz in [-2, -1, -0.5]:
                no_overlap(name + " insertion", turned.translate((0, 0, dz)), lid)
    return {
        "assumed_travel": True,
        "turn_deg": list(range(-90, 1, 15)),
        "capture_probe_mm3": round(up, 6),
        "stop_probe_mm3": round(down, 6),
        "samples": results,
    }


def validate(model):
    c = model.config
    parts = {n: solid(n, s) for n, s in (model.parts | model.coupons).items()}
    board = compound(s for s, _ in model.board.values())
    require(board.isValid() and model.gauge.isValid(), "Invalid board or USB gauge")
    a = c.assembly
    lid = model.parts["enclosure_top"]
    base = model.parts["enclosure_bottom"]
    overlaps = {}
    for (n, s), (key, t) in combinations(model.parts.items(), 2):
        overlaps[n + "/" + key] = no_overlap(n + "/" + key, s, t)
    for n, s in model.parts.items():
        for key, t in [("board", board), ("USB", model.gauge)]:
            overlaps[n + "/" + key] = no_overlap(n + "/" + key, s, t)
    # Exclude zero-volume contacts on pads and components as well.
    separations = {}
    for label, (part, _) in model.board.items():
        if label == "substrate":
            continue
        dist = min(part.distance(lid), part.distance(base))
        require(dist > 1e-5, f"Unexpected contact on {label}")
        separations[label] = round(dist, 5)
    # The only allowed closure contact is along the four bead crests.
    contacts = {}
    for dz in [a.bead_below_seam * factor for factor in (1.65, 1, 0.75, 0.4, 0.1)]:
        hits = lid.translate((0, 0, dz)).intersect(base).Solids()
        for hit in hits:
            bb = hit.BoundingBox()
            pt = hit.Center()
            require(
                abs(abs(pt.x) - a.bead_x) < 1e-3
                and abs(pt.y) > c.side - 1e-6
                and max(abs(bb.ymin), abs(bb.ymax)) <= c.side + a.bead_projection - a.gap + 1e-5
                and bb.xlen <= a.bead_span + 2 * a.bead_radius + 1e-5,
                "Unexpected closure collision",
            )
        contacts[f"{dz:.3f}"] = len(hits)
    require(4 in contacts.values(), "No engagement on closure")
    port = model.board["SH1_0_4P"][0]
    # Vertical gap above the connector; its rear face is closer to the end wall.
    z = port.BoundingBox().zmax
    x = c.L - c.estimate.connector_length / 2
    line = cq.Edge.makeLine((x, 0, z), (x, 0, c.zmax + 1))
    gap = min(edge.BoundingBox().zmin for edge in line.intersect(lid).Edges()) - z
    no_overlap("connector overhead", port.translate((0, 0, c.enclosure.top_clearance)), lid)
    require(gap >= c.enclosure.top_clearance - 1e-6, "Connector clearance too small")
    return {
        "part_gaps_mm": separations,
        "parts": parts,
        "envelope_mm": dimensions(compound([lid, base])).round(4).tolist(),
        "overall_mm": dimensions(compound([board, *model.parts.values()])).round(4).tolist(),
        "intersections_mm3": overlaps,
        "closure_contacts_by_lift_mm": contacts,
        "snap_deflection_per_side_mm": round(a.bead_projection - a.gap, 4),
        "usb_panel_margin_mm": round(model.gauge.distance(compound([lid, base])), 5),
        "connector_top_gap_mm": round(gap, 5),
        "connector_nearest_mm": round(port.distance(lid), 5),
        "walls_mm": wall_checks(model),
        "motion": {key: motion(model, key) for key in ("boot", "reset")},
    }
