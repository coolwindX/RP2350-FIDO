import json
from math import hypot, isfinite
from pathlib import Path
from types import SimpleNamespace

DEFAULT = Path(__file__).resolve().parents[2] / "parameters.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path=DEFAULT):
    raw = json.loads(Path(path).read_text(encoding="utf-8"))

    def parse(value, key=""):
        if isinstance(value, dict):
            return SimpleNamespace(**{k: parse(v, k) for k, v in value.items()})
        if isinstance(value, list):
            return [parse(x, key) for x in value]
        if type(value) in (float, int):
            require(
                isfinite(value)
                and (
                    key in ("x", "y", "led_xy")
                    or value > 0
                    or (key in ("bottom_component_height", "panel_recess") and value == 0)
                ),
                f"Invalid dimension {key}={value}",
            )
        return value

    c = parse(raw)
    p, e, a, b, m, t = c.pcb, c.enclosure, c.assembly, c.buttons, c.manufacturing, c.estimate
    require(
        not any(vars(c.features).values())
        and not a.use_screws
        and not a.use_adhesive
        and a.type == "removable_interlocking",
        "Unsupported assembly or feature",
    )
    require(
        p.bottom_component_height == 0
        and p.usb_width < p.width - 2 * t.corner_radius
        and t.usb_tip_radius < p.usb_width / 2
        and t.switch_frame_height < p.button_height,
        "Board outline or component heights invalid",
    )
    require(
        b.boot.y < 0 < b.reset.y
        and all(
            k.enabled
            and k.type == "independent_cap"
            and abs(k.y) + t.switch_width / 2 < p.width / 2
            and abs(k.x) + t.switch_length / 2 < p.length / 2
            for k in [b.boot, b.reset]
        ),
        "Check switch positions, type and orientation",
    )
    require(
        b.rest_gap + b.trigger_travel
        <= b.max_travel
        < p.button_height - t.switch_frame_height + b.rest_gap,
        "Travel must permit actuation and clear switch frame",
    )
    require(
        b.wing_width / 2 + b.turn_gap <= b.stop_inner < b.wing_length / 2
        and b.post_inner > hypot(b.wing_length, b.wing_width) / 2
        and b.diameter / 2 + b.guide_gap < b.wing_length / 2
        and b.diameter / 2 < b.stop_inner
        and b.edge_round < min(b.diameter / 2, b.reset.rise, b.boot.rise)
        and b.wing_radius < b.wing_width / 2,
        "Cap capture or rotation invalid",
    )
    require(
        0 < a.gap < a.bead_projection < a.bead_radius
        and a.bead_below_seam < e.seam_above_pcb - a.tongue_above_pcb
        and a.bead_span / 2 + a.bead_x + a.bead_radius < a.tongue_length / 2
        and a.bead_projection - a.gap < a.groove_depth < a.groove_radius
        and a.notch_depth < a.notch_radius,
        "Check interlock gap, bead or notch",
    )
    require(
        m.coupon_gaps
        and len(set(m.coupon_gaps)) == len(m.coupon_gaps)
        and max(m.coupon_gaps) < min(a.tongue, b.wing_length / 2 - b.diameter / 2),
        "Invalid coupon set",
    )
    c.L = p.length / 2
    c.W = p.width / 2
    c.front = -c.L + e.front_setback
    c.nose = c.front + e.front_wall
    c.side = c.W + e.xy_clearance_per_side
    c.rear = c.L + e.xy_clearance_per_side
    c.end = c.rear + e.wall_thickness
    c.out = c.side + e.wall_thickness
    c.floor = -e.bottom_clearance
    c.base = c.floor - e.bottom_thickness
    c.roof = p.thickness + p.top_component_height + e.top_clearance
    c.zmax = c.roof + e.top_thickness
    c.seam = p.thickness + e.seam_above_pcb
    c.stop = c.roof - b.wing_thickness - b.max_travel
    c.key = p.thickness + p.button_height
    c.beam = c.seam - a.bead_below_seam
    require(
        c.stop > c.key + b.rest_gap
        and c.seam < c.roof
        and e.top_clearance >= 0.3
        and e.hold_down_gap < a.tongue_above_pcb
        and e.front_setback >= e.rear_locator_gap + c.usb.panel_recess
        and e.rear_locator_gap < e.xy_clearance_per_side
        and e.front_locator_gap <= e.xy_clearance_per_side,
        "Insufficient space/clearance",
    )
    require(
        e.outer_corner_radius < min(c.out, (c.end - c.front) / 2)
        and e.edge_round < min(e.top_thickness, e.bottom_thickness, e.outer_corner_radius)
        and e.outer_corner_radius > e.edge_round
        and min(
            e.bottom_thickness,
            e.top_thickness,
            e.wall_thickness - a.notch_depth,
            e.wall_thickness - a.groove_depth,
            e.wall_thickness - t.connector_overhang,
            e.front_wall,
            a.tongue,
            b.stop_thickness,
            b.post_thickness,
            b.wing_thickness,
        )
        >= m.minimum_wall,
        "Corner radius or wall thickness invalid",
    )
    return c
