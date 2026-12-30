"""Separate print parts and colored XCAF assemblies. No mesh combines print jobs."""

import json
import platform

import cadquery as cq
import numpy as np

from . import VERSION, validate
from .config import require
from .geometry import compound
from .pcb import COLORS


def step_models(model, folder):
    pcb = cq.Assembly(name="PCB")

    def color(key):
        return cq.Color(
            *(v / 255 for v in bytes.fromhex(COLORS[key])), 0.34 if key in ("cap", "printed") else 1
        )

    for label, (obj, tint) in model.board.items():
        pcb.add(obj, name=label, color=color(tint))
    asm = cq.Assembly(name="RP2350_USB")
    asm.add(pcb)
    exports = {"pcb_reference": pcb, "usb_keepout": model.gauge}
    for label, obj in model.parts.items():
        asm.add(obj, name=label, color=color("cap" if label.startswith("button") else "printed"))
        exports[label] = obj
    exports["assembly"] = asm
    summary = {}
    for name, obj in exports.items():
        path = str(folder / (name + ".step"))
        if isinstance(obj, cq.Assembly):
            obj.export(path)
            original = obj.toCompound()
        else:
            obj.exportStep(path)
            original = obj
        reread = compound(cq.importers.importStep(path).vals())
        require(
            reread.isValid()
            and len(reread.Solids()) == len(original.Solids())
            and np.allclose(validate.dimensions(original), validate.dimensions(reread), atol=1e-4)
            and np.isclose(original.Volume(), reread.Volume(), rtol=1e-5),
            f"STEP round trip failed: {name}",
        )
        summary[name] = {
            "solids": len(reread.Solids()),
            "mm": validate.dimensions(reread).round(4).tolist(),
            "mm3": round(reread.Volume(), 4),
        }
    return summary


def export(model, out, report):
    stl = out / "stl"
    (stl / "coupons").mkdir(parents=True, exist_ok=True)
    (out / "step").mkdir(exist_ok=True)
    report["step"] = step_models(model, out / "step")
    report["mesh"] = {}
    m = model.config.manufacturing
    for name, obj in (model.parts | model.coupons).items():
        path = (stl if name in model.parts else stl / "coupons") / (name + ".stl")
        obj.exportStl(str(path), m.mesh_deflection, m.mesh_angle, relative=False, parallel=False)
        report["mesh"][name] = validate.mesh(path, obj)


LIMITS = [
    "板角、USB 根部圆角、背面焊盘和板边可承力区、板厚及外形偏差需核对实物。",
    "两键中心、可动直径、壳架高度、触发及安全行程均待实测。限位检查使用假设行程。",
    "尾插尺寸及外伸、其他封装及焊脚均为估算包络。须核对焊锡凸起、元件位置和批次变化。",
    "USB 量规只检查壳体避让。插座开口、沉孔、相邻设备、触点压合和保持力需实测。",
    "不含受力、疲劳、翘曲、摩擦、树脂收缩及散差仿真。先打印公差件，再验证反复装拆及回弹。",
    "壁厚为截线抽查。在切片器逐层复核角部、翼根、挡台和槽端。检查清洗及支撑去除通道。",
]


def reports(out, summary, parameters):
    folder = out / "reports"
    folder.mkdir(exist_ok=True)
    summary.update(
        version=VERSION,
        python=platform.python_version(),
        cadquery=cq.__version__,
        parameters=parameters,
        limits=LIMITS,
        status="nominal CAD checks passed; prototype only",
    )
    (folder / "validation.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )

    def size(a):
        return " × ".join(f"{x:.3f}" for x in a)

    b = parameters["buttons"]
    lines = [
        f"# RP2350 USB · v{VERSION} 打样验证",
        "",
        f"Python {summary['python']} / CadQuery {cq.__version__}。名义几何检查通过，实物未验证。单位 mm、mm³。",
        "",
        f"主体 {size(summary['envelope_mm'])}。含插头、未按压帽头 {size(summary['overall_mm'])}。",
        f"单侧导向间隙 {b['guide_gap']}，嵌合间隙 {parameters['assembly']['gap']}。尾插顶隙 {summary['connector_top_gap_mm']}，最近距离 {summary['connector_nearest_mm']}。",
        "",
        "## 实体与 STL 回读",
        "",
        "每行均为单个有效实体。STL 封闭、绕向一致、正体积、单连通，无非流形边及退化面。",
        "",
        "|零件|包围盒|CAD 体积|三角面|最大尺寸误差|",
        "|---|---|---:|---:|---:|",
    ]
    for n, v in summary["parts"].items():
        mesh = summary["mesh"][n]
        lines.append(
            f"|{n}|{size(v['mm'])}|{v['mm3']:.3f}|{mesh['faces']}|{mesh['max_size_error_mm']:.5f}|"
        )
    lines += [
        "",
        "## 装配与 USB",
        "",
        (
            f"已回读 {len(summary['step'])} 个 STEP，核对有效性、实体数、包围盒和体积。"
            f"USB 面板量规最近距离 {summary['usb_panel_margin_mm']}。"
        ),
        "",
        "|对象对|交叠体积|",
        "|---|---:|",
    ]
    lines += [f"|{n}|{v}|" for n, v in summary["intersections_mm3"].items()]
    lines += ["", "|板上对象|距两壳最小间隙|", "|---|---:|"]
    lines += [f"|{n}|{v}|" for n, v in summary["part_gaps_mm"].items()]
    lines += [
        "",
        f"合盖时仅允许四处圆筋越过槽口，单侧名义让位 {summary['snap_deflection_per_side_mm']}。各抬升距离的接触数见下表。",
        "",
        "|抬升|接触数|",
        "|---:|---:|",
    ]
    lines += [f"|{z}|{count}|" for z, count in summary["closure_contacts_by_lift_mm"].items()]
    lines += [
        "",
        "## 按键运动（假设）",
        "",
        (
            f"空程 {b['rest_gap']}，开关触发行程 {b['trigger_travel']}，帽头下限 {b['max_travel']}。"
            "逐键检查内装、每 15° 旋转及下表位置。目标柱随压缩缩短。用限位外 0.04 mm 的虚拟探测确认上、下止挡均会阻挡。"
        ),
        "",
        "|键|帽头位移|开关位移|余隙|非预期交叠体积|",
        "|---|---:|---:|---:|---:|",
    ]
    for n, res in summary["motion"].items():
        for row in res["samples"]:
            lines.append(
                f"|{n}|{row['travel']}|{row['stroke']}|{row['gap']}|{sum(row['intersections_mm3'].values())}|"
            )
    lines += ["", "## 壁厚截线抽查", "", "|位置|厚度|", "|---|---:|"]
    lines += [f"|{n}|{v}|" for n, v in summary["walls_mm"].items()]
    lines += ["", "## 打样前复核", ""] + ["- " + v for v in LIMITS]
    (folder / "validation.md").write_text("\n".join(lines) + "\n", encoding="utf8")
