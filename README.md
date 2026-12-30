# RP2350 USB 透明外壳 · v0.1.0 Prototype

适用于 [RP2350-FIDO 项目记录](https://github.com/coolwindX/RP2350-FIDO/blob/main/RP2350-USB.md) 中的黑色直插板。四个透明件分别打印。上下壳靠四段圆筋嵌合，尾部 SH1.0-4P 封闭。BOOT、RST 各有独立的旋入式帽头。LED 透过整片上盖可见。无螺钉、胶、挂孔或装饰文字。

![由 CAD 生成的装配预览](docs/images/assembled_isometric.png)

| 尺寸，单位 mm | 长 × 宽 × 高 |
|---|---|
| PCB 主体，不含元件 | 25.40 × 17.80 × 2.00 |
| USB 金手指板 | 12.70 × 12.20 × 2.00 |
| 外壳主体 | 26.55 × 20.60 × 7.50 |
| 含 USB、帽头位于上止点 | 39.50 × 20.60 × 8.10 |

**打样前请先量按键行程、键位和板角。** 所有几何结果均对应名义尺寸。树脂保持力、原开关安全行程和实际插座兼容性尚未实测。仓库原有固件包不参与外壳构建。

| 同布局实物参考，来源 NoLogo | 爆炸预览 |
|---|---|
| ![参考板](references/nologo-board.png) | ![四件与 PCB](docs/images/exploded_view.png) |

## 获取打印件

在 GitHub 的 Actions → Transparent enclosure 选择成功的运行，下载任一系统的 artifact，解开其中的工程包。外壳专用标签 `enclosure-v0.1.0` 可触发同版本预发布。也可以本地生成全部文件。

- `output/stl/` 下的 `enclosure_bottom`、`enclosure_top`、`button_boot`、`button_reset` 各打印一件。切片单位选 mm。
- `output/stl/coupons/` 提供 5 档嵌合试样、5 档导向孔和 2 个共用配件。建议先印试样。
- `output/step/` 包含分件、独立 PCB、USB 避让量规和分层装配体。不要打印装配体或量规。
- `output/preview/` 提供七张模型图，`output/reports/` 包含 JSON 和 Markdown 验证记录。

## 无界面构建

Windows 或 Linux x86-64，Python 3.12。在仓库根目录运行 `python -m venv .venv`，Linux 执行 `source .venv/bin/activate`，Windows PowerShell 执行 `.\.venv\Scripts\Activate.ps1`。精简版 Ubuntu 可能还需安装 libgl1、libglu1-mesa 和 libxrender1。

```sh
python -m pip install -r requirements.txt
python scripts/build.py
python -m pytest -q
python scripts/package.py
```

默认构建会校验几何、导出并回读 STEP/STL、生成试样、图像及报告。打包命令生成 `output/RP2350-USB-Enclosure-v0.1.0.zip`。仅包含机械项目和参考资料。依赖锁定见 `requirements.txt`。

修改 [parameters.json](parameters.json) 的副本并选择新的输出目录，避免混入旧文件。示例命令如下。

```sh
python scripts/build.py --help
python scripts/build.py --config parameters.json --coupons --output output/review
python scripts/build.py --validate --no-coupons --output output/check
```

`--validate` 保留导出和回读，跳过渲染。默认测试中的基准包络适用于随附配置。修改板型后应同步审查元件包络和测试基准。

## 试装顺序

先确认支点落在阻焊区。PCB 平放到底壳。两帽从盖内穿出，各旋转四分之一圈，使两翼位于挡台与盖板之间。对准板肩与尾端，平行合盖，从侧面浅缺口拆开。详细步骤和停止条件见下列文档。

[尺寸依据](docs/measurements.md) · [公差与打印](docs/manufacturing.md) · [装配和拆卸](docs/assembly.md) · [验证边界](docs/validation.md) · [原始规格](docs/specification.md)
