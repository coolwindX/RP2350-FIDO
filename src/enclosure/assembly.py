from dataclasses import dataclass

from . import buttons, interlock, pcb, shell
from .geometry import pad


@dataclass
class Model:
    config: object
    board: dict
    parts: dict
    gauge: object
    coupons: dict


def build(c, with_coupons=True):
    reference = {**pcb.board(c), **pcb.components(c)}
    parts = {
        "enclosure_bottom": shell.bottom(c),
        "enclosure_top": shell.top(c),
        "button_boot": buttons.cap(c, c.buttons.boot),
        "button_reset": buttons.cap(c, c.buttons.reset),
    }
    coupons = {}
    if with_coupons:
        k = c.buttons.boot
        size = c.manufacturing.coupon_length
        sample = pad(k.x, k.y, size, size, c.roof, c.zmax)
        for gap in c.manufacturing.coupon_gaps:
            tag = f"{gap:.2f}".replace(".", "p")
            male, socket = interlock.coupons(c, gap)
            coupons["rail_" + tag] = male
            coupons["guide_" + tag] = sample.cut(buttons.guide(c, k, gap))
        coupons["rail_socket"] = socket
        coupons["guide_cap"] = parts["button_boot"]
    return Model(c, reference, parts, pcb.insertion(c), coupons)
