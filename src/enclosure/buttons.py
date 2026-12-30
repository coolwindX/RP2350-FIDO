"""Two opposed shelves support the wings after a quarter turn from inside."""

import cadquery as cq

from .geometry import EPS, box, cyl, pad


def cap(c, k):
    b = c.buttons
    z = c.roof - b.wing_thickness
    head = cyl(k.x, k.y, b.diameter / 2, c.roof, c.zmax + k.rise)
    head = cq.Workplane(obj=head).edges(">Z").fillet(b.edge_round).val()
    wing = pad(k.x, k.y, b.wing_length, b.wing_width, z, c.roof, b.wing_radius)
    stem = cyl(k.x, k.y, b.stem_diameter / 2, c.key + b.rest_gap, z)
    # Fill the bottom of the guide cylinder down to the wing top only.
    return wing.fuse(head, stem).clean()


def guide(c, k, gap):
    return cyl(k.x, k.y, c.buttons.diameter / 2 + gap, c.roof - EPS, c.zmax + EPS)


def stops(c, k):
    b = c.buttons
    pieces = []
    for s in [-1, 1]:

        def local(x0, x1, y0, y1, z0, z1, s=s):
            return box(
                *sorted((k.x + s * x0, k.x + s * x1)), *sorted((k.y + s * y0, k.y + s * y1)), z0, z1
            )

        outside = b.post_inner + b.post_thickness
        y = b.stop_width / 2
        foot = c.stop - b.stop_thickness
        pieces.append(local(b.post_inner, outside, -y, y, foot, c.roof))
        pieces.append(local(b.stop_inner, b.stop_outer, -y, y, foot, c.stop))
        # Wing travels from -Y to +X viewed from the component side.
        fence = b.wing_width / 2 + b.turn_gap
        pieces.append(
            local(
                b.diameter / 2 + b.guide_gap, outside, fence, fence + b.fence_width, c.stop, c.roof
            )
        )
    return pieces
