"""Orthographic CPU ray casting directly from OCC tessellation, with studio highlights.
Transmission is straight-through for legibility. No display server or GPU is needed.
"""

from pathlib import Path

import numpy as np
from embreex import mesh_construction, rtcore_scene
from PIL import Image, ImageFilter

from .geometry import box
from .pcb import COLORS


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def scene(model, mode):
    c = model.config
    entries = [(name, *item) for name, item in model.board.items()]
    entries.extend(
        (name, s, "cap" if name.startswith("button") else "printed")
        for name, s in model.parts.items()
    )
    verts, colors, materials = [], [], []
    cut = mode == "section"
    for name, obj, color in entries:
        if cut:
            plane = c.buttons.boot.y
            if obj.BoundingBox().ymax <= plane:
                continue
            if obj.BoundingBox().ymin < plane:
                obj = obj.intersect(box(-60, 60, plane, 60, -20, 20))
                if not obj.Solids():
                    continue
        v, f = obj.tessellate(0.012, 0.10)
        mesh = np.array([p.toTuple() for p in v], np.float32)[np.asarray(f)]
        if mode == "exploded":
            mesh[:, :, 2] += {
                "enclosure_bottom": -7.5,
                "enclosure_top": 11.0,
                "button_boot": 5,
                "button_reset": 5,
            }.get(name, 0)
        rgb = np.array(list(bytes.fromhex(COLORS[color])), np.float32) / 255
        shade = np.tile(rgb, (len(mesh), 1))
        mat = np.full(
            len(mesh), {"printed": 1, "cap": 2, "gold": 3, "tin": 3}.get(color, 0), np.int8
        )
        if cut:
            face = np.max(abs(mesh[:, :, 1] - plane), axis=1) < 1e-4
            if color in ("printed", "cap"):
                shade[face] = {
                    "cap": [1, 0.63, 0.22],
                    "printed": (
                        [0.20, 0.81, 0.78] if name == "enclosure_top" else [0.32, 0.64, 0.95]
                    ),
                }[color]
            elif color == "board":
                shade[face] = [0.64, 0.71, 0.62]
            mat[face] = 4
        verts.append(mesh)
        colors.append(shade)
        materials.append(mat)
    triangles = np.vstack(verts)
    world = rtcore_scene.EmbreeScene()
    mesh = mesh_construction.TriangleMesh(world, triangles)
    return world, mesh, np.vstack(colors), np.concatenate(materials), triangles


def studio(scene_data, view, up, focus, width, height, span):
    world, _, colors, material, tri = scene_data
    view = unit(np.array(view, np.float32))
    right = unit(np.cross(up, view)).astype(np.float32)
    up = np.cross(view, right)
    center = np.array(focus, np.float32)
    # A diffuse contact shadow on the virtual table, projected from CAD vertices.
    shadow = Image.new("L", (width, height))
    xy = tri.reshape(-1, 3) - center
    ground = xy.copy()
    ground[:, 2] = xy[:, 2].min()
    if abs(view[2]) > 0.1:
        ground[:, 0] += 0.085 * (xy[:, 2] - ground[:, 2])
        coords = np.int32(
            ground @ np.stack([right, -up], axis=1) * (width / span) + [width / 2, height / 2]
        )
        from PIL import ImageDraw

        ImageDraw.Draw(shadow).polygon(hull(coords), fill=155)
    shadow = np.asarray(shadow.filter(ImageFilter.GaussianBlur(width * 0.026)), np.float32) / 255
    img = np.empty((height, width, 3), np.uint8)
    light = unit(np.array([-0.42, -0.46, 0.88], np.float32))
    for start in range(0, height, 96):
        end = min(height, start + 96)
        y, x = np.mgrid[start:end, :width].astype(np.float32).reshape(2, -1)
        u, v = (x + 0.5 - width / 2) / width, (height / 2 - y - 0.5) / width
        rays = center + view * 80 + span * (u[:, None] * right + v[:, None] * up)
        glow = np.clip(1 - 2.1 * ((u + 0.20) ** 2 + (v - 0.29) ** 2), 0, 1)[:, None]
        bg = np.array([0.052, 0.086, 0.134], np.float32) + glow * [0.11, 0.15, 0.18]
        bg *= 1 - shadow[start:end].reshape(-1, 1)
        out = np.zeros_like(rays)
        power = np.ones_like(out)
        idx = np.arange(len(x))
        for _bounce in range(22):
            if not idx.size:
                break
            result = world.run(rays[idx], np.tile(-view, (idx.size, 1)), output=1)
            hits = result["primID"] >= 0
            idx = idx[hits]
            if not len(idx):
                break
            ids = result["primID"][hits]
            n = unit(result["Ng"][hits])
            mu = np.abs(n @ view)[:, None]
            n = np.where((n @ view)[:, None] < 0, -n, n)
            diffuse = np.maximum(n @ light, 0)[:, None]
            r = 2 * n * mu - view
            # Wide overhead strip, softbox at left, white horizon.
            shine = (
                0.85 * np.exp(-(((r[:, 2] - 0.68) / 0.115) ** 2))
                + 0.70 * np.exp(-(((r[:, 0] + 0.73) / 0.10) ** 2))
                + 0.40 * np.exp(-(((r[:, 1] - 0.45) / 0.16) ** 2))
            )[:, None]
            mat = material[ids, None]
            clear = (mat == 1) | (mat == 2)
            rgb = colors[ids]
            solid = rgb * (0.62 + 0.49 * diffuse) + shine * np.where(mat == 3, 0.23, 0.058)
            solid = np.where(mat == 4, rgb, solid)
            fresnel = (1 - mu) ** 3
            reflectance = np.minimum(0.93, 0.03 + fresnel * 0.77 + shine * (0.065 + 0.48 * fresnel))
            opacity = np.where(mat == 2, 0.125, 0.048) + 0.15 * fresnel
            reflected = reflectance * ([0.77, 0.92, 1.0] + 0.15 * shine)
            glass = reflected + opacity * rgb * (0.35 + 0.5 * diffuse)
            out[idx] += power[idx] * np.where(clear, glass, solid)
            power[idx] *= np.where(
                clear, (1 - opacity) * (1 - reflectance) * [0.976, 0.995, 1.0], 0
            )
            rays[idx] -= view * (result["tfar"][hits, None] + 0.0003)
            idx = idx[clear.ravel() & (power[idx, 2] > 0.008)]
        img[start:end] = (
            np.clip(255 * (out + bg * power), 0, 255).astype("uint8").reshape(end - start, width, 3)
        )
    return Image.fromarray(img)


def hull(coords):
    from scipy.spatial import ConvexHull

    return [tuple(map(int, p)) for p in coords[ConvexHull(coords).vertices]]


def render(model, folder, width=1600):
    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    c = model.config
    k = c.buttons.boot
    left = -c.L - c.pcb.usb_length
    mid = (left + c.end) / 2
    length = c.end - left
    views = [
        (
            "assembled_isometric",
            "normal",
            (-0.46, -0.83, 0.91),
            (0, 0, 1),
            (mid + 0.9, 0, 2.45),
            length * 1.22,
            0.74,
        ),
        ("assembled_front", "normal", (0, 0, 1), (0, 1, 0), (mid, 0, 2), length * 1.15, 0.60),
        ("assembled_back", "normal", (0, 0, -1), (0, -1, 0), (mid, 0, 2), length * 1.15, 0.60),
        (
            "pcb_reference",
            "bare",
            (0, 0, 1),
            (0, 1, 0),
            (-c.pcb.usb_length / 2, 0, 1),
            length * 1.08,
            0.54,
        ),
        (
            "exploded_view",
            "exploded",
            (0.46, -1, 0.60),
            (0, 0, 1),
            (mid + 0.4, 0, 4.1),
            length * 1.26,
            0.94,
        ),
        ("cross_section", "section", (0, -1, 0), (0, 0, 1), (mid, 0, 2.7), length * 1.12, 0.31),
        ("button_detail", "section", (0, -1, 0), (0, 0, 1), (k.x - 0.25, 0, 3.15), 10.6, 0.92),
    ]
    last = None
    for name, mode, direction, up, focus, span, aspect in views:
        if mode != last:
            if mode == "bare":
                from dataclasses import replace

                data = scene(replace(model, parts={}), mode)
            else:
                data = scene(model, mode)
            last = mode
        print("Rendering", name, flush=True)
        img = studio(data, direction, up, focus, width, round(width * aspect), span)
        img.save(folder / (name + ".png"))
