"""Axis-aligned primitives. z0 and z1 are absolute coordinates."""

import cadquery as cq

EPS = 0.01  # cutter overrun only


def box(x0, x1, y0, y1, z0, z1, r=0):
    if min(x1 - x0, y1 - y0, z1 - z0) <= 0:
        raise ValueError(f"Invalid box {x0, x1, y0, y1, z0, z1}")
    part = cq.Workplane("XY", origin=((x0 + x1) / 2, (y0 + y1) / 2, z0)).box(
        x1 - x0, y1 - y0, z1 - z0, centered=(True, True, False)
    )
    if r:
        part = part.edges("|Z").fillet(r)
    return part.val()


def pad(x, y, length, width, z0, z1, r=0):
    return box(x - length / 2, x + length / 2, y - width / 2, y + width / 2, z0, z1, r)


def cyl(x, y, r, z0, z1):
    return cq.Solid.makeCylinder(r, z1 - z0, (x, y, z0))


def shell_blank(c, top):
    e = c.enclosure
    obj = box(
        c.front,
        c.end,
        -c.out,
        c.out,
        c.seam if top else c.base,
        c.zmax if top else c.seam,
        e.outer_corner_radius,
    )
    return cq.Workplane(obj=obj).edges(">Z" if top else "<Z").fillet(e.edge_round).val()


def compound(parts):
    return cq.Compound.makeCompound(list(parts))
