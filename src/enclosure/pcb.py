"""Reference envelopes. Only the dimensions in the pcb group are measured/dimensioned."""

from .geometry import EPS, box, compound, cyl, pad

# Display colors, not a BOM. Separate plungers move in the clearance check.
COLORS = {
    "board": "19232c",
    "gold": "eab34a",
    "tin": "bbc4ca",
    "chip": "333940",
    "ceramic": "ba904d",
    "white": "f5f4eb",
    "led": "fff2b0",
    "via": "866332",
    "black": "1d242a",
    "printed": "c5e8f6",
    "cap": "e4f4ff",
}


def board(c):
    p, t = c.pcb, c.estimate
    h = p.thickness
    body = box(-c.L, c.L, -c.W, c.W, 0, h, t.corner_radius)
    plug = box(-c.L - p.usb_length, 0, -p.usb_width / 2, p.usb_width / 2, 0, h, t.usb_tip_radius)
    solid = body.fuse(plug).clean()
    roots = [
        edge
        for edge in solid.Edges()
        if abs(edge.Center().x + c.L) < 1e-5
        and abs(abs(edge.Center().y) - p.usb_width / 2) < 1e-5
        and abs(edge.Length() - h) < 1e-5
    ]
    if len(roots) != 2:
        raise ValueError("USB shoulder fillets do not meet straight edges")
    solid = solid.Solids()[0].fillet(t.root_radius, roots)
    # Flush metal inlays keep the insertion thickness exact.
    holes = [(i * t.hole_pitch, s * 3 * t.hole_pitch) for i in range(-4, 5) for s in [-1, 1]]
    lands = []
    for x, y in holes:
        for z in (0, h - 0.04):
            lands.append(cyl(x, y, t.pad_radius, z, z + 0.04))
    for s in [-1, 1]:
        for offset, dist, length, width in [(1.02, 3.60, 7.6, 1.52), (2.05, 1.02, 6.54, 1.01)]:
            x = -c.L - p.usb_length + offset
            lands.append(pad(x + length / 2, s * dist, length, width, h - 0.04, h, 0.06))
    drill = compound(cyl(x, y, t.hole_radius, -EPS, h + EPS) for x, y in holes)
    metal = compound(lands)
    return {
        "substrate": (solid.cut(metal).cut(drill), "board"),
        "contacts": (metal.cut(drill), "gold"),
    }


def components(c):
    h = c.pcb.thickness
    t = c.estimate
    parts = {}

    def put(name, color, shape):
        parts[name] = (shape, color)

    put(
        "SH1_0_4P",
        "white",
        box(
            c.L - t.connector_length,
            c.L + t.connector_overhang,
            -t.connector_width / 2,
            t.connector_width / 2,
            h,
            h + c.pcb.top_component_height,
            0.14,
        ),
    )
    for key, k in (("boot", c.buttons.boot), ("reset", c.buttons.reset)):
        z = h + t.switch_frame_height
        put(key + "_frame", "tin", pad(k.x, k.y, t.switch_length, t.switch_width, h, z, 0.25))
        put(key + "_switch", "black", cyl(k.x, k.y, t.plunger_diameter / 2, z, c.key))
    put("RP2350A", "chip", pad(-0.85, 0, 7.05, 7.05, h, h + 0.95, 0.24))
    put("flash", "chip", pad(-8.65, -3.4, 5.75, 4.96, h, h + 1.06, 0.14))
    put("WS2812", "white", pad(*t.led_xy, 1.85, 1.85, h, h + 0.93, 0.13))
    put("emitter", "led", cyl(*t.led_xy, 0.65, h + 0.93, h + 1.02))
    put("crystal", "tin", pad(5.42, -2.85, 2.95, 2.42, h, h + 0.95, 0.21))
    put("regulator", "chip", pad(-8.44, 4.50, 1.62, 2.92, h, h + 1.0, 0.07))
    pads = []
    for s in [-1, 1]:
        for i in range(-7, 8):
            pads.extend(
                [
                    pad(-0.85 + 0.45 * i, s * 3.80, 0.27, 0.50, h, h + 0.13),
                    pad(-0.85 + s * 3.80, 0.45 * i, 0.50, 0.27, h, h + 0.13),
                ]
            )
        for i in range(4):
            pads.append(pad(-8.65 + s * 3.10, -5.32 + 1.27 * i, 0.43, 0.52, h, h + 0.26))
        for i in range(3):
            pads.append(pad(-8.44 + s * 1.14, 3.55 + 0.94 * i, 0.58, 0.36, h, h + 0.21))
    put("terminals", "gold", compound(pads))
    # Small parts are approximate population and keep-outs, not a circuit model.
    chips = []
    ends = []

    def passive(x, y, l, w, vertical=False):
        dx, dy = (0, 1) if vertical else (1, 0)

        def block(offset, length):
            return pad(
                x + offset * dx,
                y + offset * dy,
                w if vertical else length,
                length if vertical else w,
                h,
                h + 0.65,
            )

        chips.append(block(0, l * 0.53))
        ends.extend(block(s * l * 0.3825, l * 0.235) for s in [-1, 1])

    for i in range(4):
        passive(5.30, -0.91 + i * 1.04, 1.63, 0.56)
    for x in [-3.0, -1.1, 2.3]:
        passive(x, -5.39, 1.54, 0.51)
    for x in [-4.20, -2.98, 0.9, 2.32, 3.32, 4.47, 5.47]:
        passive(x, 5.37, 1.65, 0.52, True)
    for y in [0.48, 1.60]:
        passive(-5.85, y, 1.50, 0.53)
    for x in [-10.70, -5.85]:
        passive(x, 4.46, 2.64, 1.03, True)
    put("passives", "ceramic", compound(chips))
    put("end_caps", "tin", compound(ends))
    return parts


def insertion(c):
    """Type-A mating shell, enlarged for the PCB tongue, plus a flat panel gauge."""
    u, p = c.usb, c.pcb
    w = max(u.type_a_shell_width, p.usb_width) / 2 + u.radial_margin
    h = max(u.type_a_shell_height, p.thickness) / 2 + u.radial_margin
    span = u.panel_span / 2
    end = -c.L + u.panel_recess + c.enclosure.rear_locator_gap
    return (
        box(-c.L - p.usb_length, end, -w, w, p.thickness / 2 - h, p.thickness / 2 + h)
        .fuse(box(end - u.panel_depth, end, -span, span, -span, span))
        .clean()
    )
