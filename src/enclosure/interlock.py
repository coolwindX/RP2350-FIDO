"""Short rounded rails, no thin cantilevers. The same profiles drive the coupons."""

import cadquery as cq

from .geometry import box, pad


def capsule(x, y, z, span, r):
    a, b = (x - span / 2, y, z), (x + span / 2, y, z)
    return (
        cq.Solid.makeCylinder(r, span, a, (1, 0, 0))
        .fuse(*(cq.Solid.makeSphere(r, pt, angleDegrees1=-90) for pt in (a, b)))
        .clean()
    )


def rail(c, x, s, gap, socket=False):
    a = c.assembly
    y = c.side - gap + a.bead_projection - a.bead_radius
    # The socket is concentric at the nominal design gap. The coupon series
    # moves the tongue only, testing reduced engagement as the gap increases.
    if socket:
        return capsule(
            x, s * (c.side + a.groove_depth - a.groove_radius), c.beam, a.bead_span, a.groove_radius
        )
    return capsule(x, s * y, c.beam, a.bead_span, a.bead_radius)


def tongue(c, s, gap, length, centers):
    a = c.assembly
    y = c.side - gap
    obj = pad(
        0, s * (y - a.tongue / 2), length, a.tongue, c.pcb.thickness + a.tongue_above_pcb, c.roof
    )
    for x in centers:
        # Trim the back of the round bead flush with the inside of the tongue.
        bead = rail(c, x, s, gap)
        limit = pad(
            x, s * y, a.bead_span + 3 * a.bead_radius, a.tongue * 2, c.pcb.thickness, c.roof
        )
        obj = obj.fuse(bead.intersect(limit))
    return obj.clean()


def coupons(c, gap):
    a, m = c.assembly, c.manufacturing
    length = m.coupon_length
    wall = box(-length / 2, length / 2, c.side, c.out, c.base, c.seam)
    floor = box(-length / 2, length / 2, c.side - length / 2, c.out, c.base, c.floor)
    socket = wall.fuse(floor).cut(rail(c, 0, 1, a.gap, True)).clean()
    roof = box(-length / 2, length / 2, c.side - length / 2, c.out, c.roof, c.zmax)
    rim = box(-length / 2, length / 2, c.side, c.out, c.seam, c.roof)
    male = roof.fuse(rim, tongue(c, 1, gap, length, [0])).clean()
    return male, socket
