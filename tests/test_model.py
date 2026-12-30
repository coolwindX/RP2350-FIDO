import numpy as np
import pytest

from enclosure.assembly import build
from enclosure.config import load
from enclosure.geometry import box, compound
from enclosure.validate import dimensions, mesh, no_overlap, solid, validate


@pytest.fixture(scope="module")
def model():
    return build(load())


def test_reference(model):
    pcb = compound(shape for shape, _ in model.board.values())
    assert np.allclose(dimensions(model.board["substrate"][0]), [38.1, 17.8, 2])
    assert pcb.BoundingBox().zmax == pytest.approx(5)
    assert model.board["boot_switch"][0].BoundingBox().zmax == pytest.approx(3.8)
    assert model.board["boot_switch"][0].Center().y < 0 < model.board["reset_switch"][0].Center().y
    for shell in ("enclosure_bottom", "enclosure_top"):
        assert model.parts[shell].BoundingBox().xmin > -12.7


def test_solid_assembly_and_travel(model):
    r = validate(model)
    assert r["envelope_mm"] == [26.55, 20.6, 7.5]
    assert r["overall_mm"] == [39.5, 20.6, 8.1]
    assert r["usb_panel_margin_mm"] > 0
    assert not any(r["intersections_mm3"].values())
    for motion in r["motion"].values():
        assert motion["samples"][0]["gap"] == 0.12
        assert motion["samples"][-1]["stroke"] == 0.24


def test_board_drop_and_contacts(model):
    base = model.parts["enclosure_bottom"]
    substrate = model.board["substrate"][0]
    for dz in [0.2, 1.9, 3.9]:
        no_overlap("drop", base, substrate.translate((0, 0, dz)))
    assert substrate.distance(base) < 1e-6
    for key in ("contacts", "RP2350A", "flash", "WS2812", "SH1_0_4P"):
        assert base.distance(model.board[key][0]) > 1e-5
    # The front and rear edge locators resist a large axial displacement.
    for dx in [-0.3, 0.3]:
        assert base.intersect(substrate.translate((dx, 0, 0))).Volume() > 0


def test_coupons(model):
    assert len(model.coupons) == 12
    for name, part in model.coupons.items():
        if name.startswith("rail_") and name != "rail_socket":
            no_overlap(name, model.coupons["rail_socket"], part)
        if name.startswith("guide_") and name != "guide_cap":
            no_overlap(name, model.coupons["guide_cap"], part)


def test_print_meshes(model, tmp_path):
    for n, s in (model.parts | model.coupons).items():
        path = tmp_path / (n + ".stl")
        m = model.config.manufacturing
        s.exportStl(str(path), m.mesh_deflection, m.mesh_angle, relative=False)
        assert mesh(path, s)["components"] == 1


def test_bad_geometry_is_rejected():
    a = box(0, 1, 0, 1, 0, 1)
    with pytest.raises(ValueError, match="interference"):
        no_overlap("bad", a, a.translate((0.9, 0, 0)))
    with pytest.raises(ValueError, match="disconnected"):
        solid("bad", compound([a, a.translate((2, 0, 0))]))
