from .buttons import guide, stops
from .geometry import EPS, box, pad, shell_blank
from .interlock import capsule, rail, tongue


def bottom(c):
    p, e, a = c.pcb, c.enclosure, c.assembly
    body = shell_blank(c, False)
    # Preserve material along the radiused shoulders, behind the USB plane.
    d = e.front_locator_gap
    pocket = box(
        -c.L - d, c.L + d, -c.W - d, c.W + d, c.floor, c.seam + EPS, c.estimate.corner_radius + d
    )
    # Widen the sides behind the shoulder tangency.
    start = -c.L + c.estimate.corner_radius
    rect = box(start, c.rear, -c.side, c.side, c.floor, c.seam + EPS)
    upper = box(c.nose, c.rear, -c.side, c.side, c.floor, c.seam + EPS)
    body = body.cut(pocket.fuse(rect), upper)
    additions = []
    for s in (-1, 1):
        additions.append(
            box(
                c.L + e.rear_locator_gap,
                c.rear + EPS,
                s * e.rear_locator_y - e.rear_locator_width / 2,
                s * e.rear_locator_y + e.rear_locator_width / 2,
                0,
                p.thickness - e.xy_clearance_per_side,
            )
        )
        for i in (-1, 1):
            additions.append(
                pad(
                    i * e.foot_x,
                    s * e.foot_y,
                    e.foot_length,
                    e.foot_width,
                    c.floor,
                    0,
                    e.foot_width / 4,
                )
            )
            body = body.cut(rail(c, i * a.bead_x, s, a.gap, True))
        body = body.cut(
            capsule(
                0,
                s * (c.out + a.notch_radius - a.notch_depth),
                c.seam,
                a.notch_length,
                a.notch_radius,
            )
        )
    return body.fuse(*additions).cut(tail_relief(c)).clean()


def tail_relief(c):
    # Shared relief also clears the two cap posts. The outer wall stays closed.
    half = c.enclosure.tail_relief_half_width
    return box(
        c.rear - EPS,
        c.rear + c.estimate.connector_overhang,
        -half,
        half,
        c.pcb.thickness - c.enclosure.xy_clearance_per_side,
        c.roof,
    )


def top(c):
    a, e, p, b = c.assembly, c.enclosure, c.pcb, c.buttons
    body = shell_blank(c, True).cut(
        box(c.nose, c.rear, -c.side, c.side, c.seam - EPS, c.roof), tail_relief(c)
    )
    # This bridge belongs to the lid so the PCB can drop straight into its seat.
    r = c.estimate.corner_radius
    y = c.W - r + ((r + e.front_locator_gap) ** 2 - (r - e.front_setback) ** 2) ** 0.5 - a.gap
    features = [box(c.front, c.nose, -y, y, p.thickness + e.front_gap, c.seam)]
    for s in (-1, 1):
        features.append(tongue(c, s, a.gap, a.tongue_length, [-a.bead_x, a.bead_x]))
        for i in [-1, 1]:
            features.append(
                pad(
                    i * e.foot_x,
                    s * (c.side - a.gap - e.hold_down_width / 2),
                    e.foot_length,
                    e.hold_down_width,
                    p.thickness + e.hold_down_gap,
                    p.thickness + a.tongue_above_pcb,
                )
            )
        for x in [c.nose + a.gap + a.tongue / 2, c.rear - a.gap - a.tongue / 2]:
            features.append(
                pad(
                    x,
                    s * a.end_tongue_y,
                    a.tongue,
                    a.end_tongue_length,
                    p.thickness + a.tongue_above_pcb,
                    c.roof,
                )
            )
    for k in [b.boot, b.reset]:
        body = body.cut(guide(c, k, b.guide_gap))
        features.extend(stops(c, k))
    return body.fuse(*features).clean()
