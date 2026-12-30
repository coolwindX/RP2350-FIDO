import json

import pytest

from enclosure.config import DEFAULT, load


@pytest.mark.parametrize(
    "field,value",
    [
        ("pcb.thickness", -1),
        ("pcb.bottom_component_height", 1),
        ("pcb.usb_width", 17.8),
        ("buttons.max_travel", 0.15),
        ("buttons.trigger_travel", 0.4),
        ("buttons.stop_inner", 1.02),
        ("buttons.guide_gap", 0.9),
        ("buttons.boot.enabled", False),
        ("assembly.gap", 0.32),
        ("assembly.use_screws", True),
        ("features.connector_access", True),
        ("enclosure.outer_corner_radius", 20),
        ("enclosure.top_clearance", 0.1),
        ("enclosure.front_setback", 0.05),
        ("manufacturing.coupon_gaps", []),
    ],
)
def test_invalid(tmp_path, field, value):
    raw = json.loads(DEFAULT.read_text(encoding="utf8"))
    obj = raw
    *path, key = field.split(".")
    for section in path:
        obj = obj[section]
    obj[key] = value
    config = tmp_path / "bad.json"
    config.write_text(json.dumps(raw), encoding="utf8")
    with pytest.raises(ValueError):
        load(config)
