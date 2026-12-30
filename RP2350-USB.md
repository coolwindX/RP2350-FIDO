# RP2350 USB · 开发板档案与 Pico FIDO 交接记录

**2026-12-30（北京时间）｜目标板 RP2350 USB，16 MiB，GPIO22 RGB｜固件基线 Pico FIDO v8.4**

## 1. 从这里继续

**当前停在首次刷入 FIDO 之前。** 用户已备份出厂 Flash，刷过 MicroPython 1.29.0，完成按键和彩灯测试，随后清除了原 MicroPython 文件系统。用户确认尚未刷入或运行 Pico FIDO。未在本项目中执行 OTP 编程、Secure Boot、Secure Lock 或防回滚配置。没有证据表明整颗芯片的 OTP 全为空。

**下一项工作是离线设计并验证自有固件签名。** 当前不需要再次擦除 Flash，也不需要连接开发板。不要把“生成签名镜像”和“让设备信任这把密钥”合并成一次操作。现有固件即使未签名，首次运行仍可能永久写入 OTP。若清理文件系统后又启动了 MicroPython，先核查是否自动重建了文件系统。

### 可直接交给 Codex 的任务说明

> 阅读本文件和包内源码，保留 RP2350 USB 的 GPIO22、RGB、BOOTSEL、16 MiB 与现有分区布局。先复现未签名基线，再规划独立的离线签名构建，核对镜像验签、预期公钥指纹、固件内状态判断与配置写入使用的指纹是否一致。检查签名分支的回滚版本，说明后续升级和签名密钥丢失时的影响。此阶段仅处理本地文件，不连接或写入设备，不刷写、不启用安全启动或锁定。正式私钥留在所有者控制的签名环境中。交付构建步骤、离线检查结果和待实机验收清单。

## 2. 实物身份与接口

| 项目 | 本板信息 | 依据与边界 |
|---|---|---|
| 板型 | 背面印有 RP2350 USB，黑色 PCB，USB-A 直插 | 照片与 NoLogo RP2350 USB 高度吻合。厂商、PCB 修订号未独立核实 |
| 主控 | RP2350A，A4 步进，QFN60 | 芯片照片、封装及 picotool 输出。A4 指芯片步进 |
| CPU | 双核 Cortex-M33 或双核 Hazard3 RISC-V，默认 ARM | 当前项目使用 ARM，目标为 `rp2350-arm-s` |
| 存储 | 520 KiB SRAM，8 KiB 芯片 OTP，外置 Flash **16 MiB** | Flash 实测 16384K，整片备份 16,777,216 字节。厂商通用页面的 4 MB 不适用这块实物 |
| 时钟与 Flash | 参考设计 12 MHz 晶振，QSPI NOR，`boot2_w25q080`，时钟分频 2 | 12 MHz 见晶振标识与原理图。boot2 名称是启动程序选项，不能据此认定 Flash 厂牌或容量 |
| USB | 板边 USB-A 金手指，原生 USB 设备接口 | BOOTSEL 和 MicroPython 通信正常，FIDO HID/CCID 尚未测 |
| BOOT | QSPI_CS 经约 1 kΩ 按键接地，按下有效 | 原理图与 5 次实测相符。运行时用 BOOTSEL 读取接口，避免把 QSPI_CS 当普通 GPIO |
| RST | RUN 拉低复位 | USB 插头朝上、元件面朝自己时，左下 BOOT、右下 RST |
| 彩灯 | GPIO22、单颗 WS2812 兼容、800 kHz、24 位，线序 RGB | 引脚及红绿互换已实测，RGB 为据此确定的配置。灯珠料号和修改后的 FIDO 灯色未实测 |
| 白色连接器 | SH1.0-4P，D = GPIO16/SDA，C = GPIO17/SCL，另有 3V3、GND | 参考图为 I²C 接口。接线前核对丝印、方向和电压。未实测外设 |

### 引脚速查

按用户提供的**背面引脚图**，USB 插头朝上。翻至元件面时左右镜像。编号均为 GPIO 编号，非芯片封装脚号。

| 焊盘或端子 | 顺序与用途 |
|---|---|
| 背面左侧大孔，自上而下 | 5V、GND、3V3、GP29、GP28、GP27、GP26、GP15、GP14 |
| 背面右侧大孔，自上而下 | GP0、GP1、GP2、GP3、GP4、GP5、GP6、GP7、GP8 |
| 背面内侧小焊盘 | GP9–13、GP18–25，GP22 已接板载彩灯 |
| 模拟输入 | GP26—29 分别对应 ADC0—3 |
| 前面端子 | GP16、GP17，见上表。图上的复用功能取决于固件，未逐脚做通断测试 |

进 BOOTSEL 可按住 BOOT 插入 USB，或按住 BOOT、点按 RST、先松 RST 再松 BOOT。Windows 显示的约 128 MB 虚拟磁盘容量不代表物理 Flash。若已加载待测试固件，复位或重新上电可能直接运行它。

## 3. 已完成的实测与备份

| 阶段 | 结果 |
|---|---|
| Boot ROM | `UF2 Bootloader v1.1`，Model 为 Raspberry Pi RP2350，Board-ID 为 RP2350。卷标 RP2350，当时盘符 D |
| 首次只读检查 | Windows x64、picotool 2.3.1。ARM、`secure boot: 0`、`debug enable: 1`、`secure debug enable: 1`。这是当时的快照，未读取全部 OTP |
| 出厂固件 | MicroPython v1.28.0，Pico SDK 2.2.0，板型 pico2，程序从 `0x10000000` 到 `0x10050198`，内置文件系统 3072 KiB |
| 出厂备份 | `factory-backup.bin`，16,777,216 字节，用户运行 `picotool save -a -v` 校验成功。文件由用户本地保存，未收入交接包 |
| MicroPython 自检 | v1.29.0，`2E8A:0005`，当时 COM7。端口和盘符均可能改变。未确认另存过 v1.29.0 备份 |
| 彩灯与按键 | 默认 GRB 驱动请求红、绿、蓝、白，实物为绿、红、蓝、白。用户最终确认按住 BOOT 为红，松开为蓝，连续五轮通过 |
| 当前进度 | 已清除原 MicroPython 文件系统。未确认清理后是否重新运行 MicroPython。无本板 FIDO 注册、PIN 或凭据记录 |

出厂备份 SHA-256（用户提供）

```text
F38690104062A6585E97204557FA7FAD75633C8A75DD4B8485E507255DA5B2C9
```

用户的备份和 picotool 当时位于 `E:\hdcll\Downloads\picotool-2.3.1-x64-win\picotool`。Flash 备份不能回退 OTP。此文档省略设备唯一 ID 和随机启动值，便于纳入仓库。

## 4. 固件与分区

本项目自定义板名为 `rp2350_usb_rgb16`。使用实际验证过的 **Pico SDK 2.3.1**。早期 Python 构建草稿指定的 2.2.0 不属于最终构建基线。

| 配置 | 值 |
|---|---|
| Pico FIDO | v8.4，`5410ea25a26a68a2752a149b009b40417c964785` |
| Pico Keys SDK | `9d7d77b640c1cc619627bdb7d819d46b88fe8762` |
| 依赖 | TinyUSB `86ad6e56c1700e85f1c5678607a762cfe3aa2f47`，Mbed TLS 3.6.8，TinyCBOR 0.6.1，mlkem-native 和 mldsa-native 2.1.0 |
| 板级头文件 | `sdk231/src/boards/include/boards/rp2350_usb_rgb16.h`，基于 pico2.h，删除标准板 GPIO25 单色灯及专用外设默认值 |
| 硬件宏 | `PICO_RP2350A=1`、`PICO_DEFAULT_WS2812_PIN=22`、`PICO_FLASH_SIZE_BYTES=16777216`。保留 A2 兼容宏不改变实际步进 |
| LED 驱动 | `pico-fido/pico-keys-sdk/src/led/led_ws2812.c` 默认从 GRB 改为 RGB。已保存的显式 PHY 色序或灯脚配置优先 |
| BOOT | `pico-fido/pico-keys-sdk/src/button.c` 保持原逻辑，在提示时短按并松开完成确认 |
| USB 预期 | VID:PID `2E8A:10FE`，HID、CCID、WebCCID 开启。构建启用 OATH、OTP 应用、Pico Vault、PQC，EdDSA 关闭。尚未验证互操作性 |
| 指示灯预期 | 未挂载红色慢闪，挂载绿色慢闪，处理时绿色快闪，等待确认黄色长亮短灭，挂起蓝色慢闪。来自 `src/led/led.h` |

分区依据为 `pico-fido/pico-keys-sdk/config/rp2350/pt.json` 和基线 UF2 元数据。下列是 XIP 绝对地址，区间左闭右开，配置文件本身使用相对偏移。

| 区域 | 起始 | 结束（不含） | 大小 |
|---|---|---|---:|
| 0 · PicoKeys Firmware | `0x10000000` | `0x10100000` | 1024 KiB |
| 2 · PicoKeys Binding | `0x10100000` | `0x10102000` | 8 KiB |
| 1 · PicoKeys Data | `0x10102000` | `0x10400000` | 3064 KiB |
| 分区表未分配 | `0x10400000` | `0x11000000` | 12 MiB |

原 MicroPython 文件系统覆盖 Binding 与 Data。首次迁移的清理已由用户完成，普通升级不要重复清理。16 MiB 是物理容量，当前分区合计 4 MiB。未分配区不保证全空，工具生成的 UF2 还含一个针对 RP2350 的特殊块。自定义扩容前应单独评估分区、日志、升级与迁移。

## 5. 如何复现现有基线

配套交接包根目录含 `source.tar.gz`、`rebuild.sh`、`check_image.py`、`picotool-info.txt`、板级头文件副本及许可。归档内是实际构建源码。解压后的 `pico-fido/` 与 `sdk231/` 为同级目录。编译工具需另行安装。

- 本次构建使用 Debian 13 x86-64、Arm GNU GCC 14.2.1、newlib、CMake 3.31.6、Ninja 1.12.1、Python 3.12、picotool 2.3.1。Windows 可用 WSL2，在 Linux 文件系统中操作。
- 在包根目录执行以下命令。picotool 所在目录需含配套 CMake 配置，或设置 `picotool_DIR`。
- 每次 `rebuild.sh` 都从归档重新解压到新的 `output.*/`。它会忽略其他目录里的源码修改。持续开发时另建可编辑工作树，并让新构建入口直接引用该工作树。

```bash
sha256sum -c MANIFEST.sha256
bash rebuild.sh
```

如需编辑源码，另开一个空目录，保留归档作为基线。

```bash
mkdir -p project
tar -xzf source.tar.gz -C project
```

| 未签名基线 | 记录 |
|---|---|
| 历史 UF2 名称 | `PicoFIDO-8.4-RP2350-USB-RGB22.uf2`，1,042,944 字节。交接包不附可直接刷入的镜像 |
| SHA-256 | `6c5e1e7c844336add9b505d08ad770c2f91a68c63af4bd3618eed235c544d70e` |
| 元数据 | Release，ARM Secure，`extra security: not enabled`，二进制范围 `0x10000000` 至 `0x1007F2D0`。ARM Secure 描述执行环境，不能证明镜像已签名 |
| 已验证 | 同一工具链下两个独立路径的 UF2 逐字节一致。2036 个应用块与 BIN 匹配，链接范围 16 MiB。已核对分区和 GPIO22 |
| 验证边界 | `check_image.py` 只检查基线结构。签名镜像的附加元数据可能改变布局，需独立验签。分区表哈希通过不能证明固件签名有效 |

## 6. 签名前必须分清的状态

| 机制 | 本项目状态与影响 |
|---|---|
| 芯片 OTP | 一次性可编程区。当前基线启动时先调用 `otp_init()`，之后才初始化 USB。空槽时会生成设备密钥并配置第 58 页保护。即使没有枚举 USB，也可能已写入 |
| 设备密钥 | DEVK 起始行 `0xE80`，设备根密钥材料起始行 `0xE90`，各 32 字节。页 58 覆盖 `0xE80–0xEBF`。与固件签名私钥、HOTP/TOTP 账户种子用途不同 |
| 镜像签名 | 本次 `SECURE_BOOT_PKEY` 为空。二进制含安全启动管理代码。签名只改变镜像及配套产物，离线签名不会自行配置芯片 |
| Secure Boot | 初查为 0。Boot ROM 需要可信公钥指纹和相匹配的签名镜像。现有未签名 UF2 不可作为启用后的恢复镜像 |
| Secure Lock | 本项目未执行。上游锁定操作还涉及其他启动密钥失效、禁用调试和页面权限等永久变化 |
| 防回滚 | 未核查全部芯片状态。源码在签名构建分支设置回滚版本 5。此常量不能证明芯片已经设置了版本下限 |

### 建议按以下顺序审查代码

相对路径以 `pico-fido/pico-keys-sdk/` 为基准，另有说明的除外。

1. **构建入口**。包根目录的 `rebuild.sh` 明确传入空的 `-DSECURE_BOOT_PKEY=`。仅设置同名环境变量不能让它签名。查看 `picokeys_sdk_import.cmake` 的签名分支，以及 `sdk231/tools/CMakeLists.txt` 中的 `pico_sign_binary`。区分生成的 `*.otp.json` 与实际写入硬件。
2. **启动信任配置**。`src/otp/otp_rp2350.c` 的 `otp_platform_is_secure_boot_enabled()` 与 `otp_platform_enable_secure_boot()` 分别使用固定的启动公钥哈希。两处和 `config/rp2350/secure_boot.json` 都要核对。上游 JSON 包含开启 Secure Boot 的设置，不能直接作为这块板的自有签名配置。更换签名参数不会自动同步这些常量。
3. **版本策略**。检查 `cmake/version.cmake` 的 `SET_VERSION` 和 Pico SDK 的 `pico_set_binary_version`。在任何设备配置前核查镜像实际回滚元数据、可信升级路径与恢复版本。
4. **设备端入口**。`src/rescue.c` 的 `cmd_secure()` 可触发不可逆操作。检查 `src/main.c`、`src/otp/otp.c`、`src/otp/otp_rp2350.c` 的首次启动调用链。上次讨论的“无 OTP 写入开发版”尚未实现。
5. **升级兼容性**。保留设备密钥布局、序列号参与的派生方式、分区和凭据格式。重点检查 `src/crypto_utils.c`、`src/fs/low_flash.c` 和 `pico-fido/src/fido/`。未来升级时应用测试凭据验证跨版本使用，不能只依赖 Flash 备份。

源码中的 `sdk231/tools/example_keys/` 是公开示例，严禁用作正式签名材料。交接包未包含用户私钥、设备备份或真实凭据。保留公钥指纹、构建来源、版本和验签记录即可。正式私钥不要写入源码、日志、交接文档或聊天。

## 7. 后续验收

- [x] 识别芯片步进和实际容量，校验出厂备份，验证 MicroPython USB、彩灯和 BOOT。
- [x] 完成定制未签名构建与静态复核。未在实机运行该构建。
- [ ] 独立签名构建可复现，离线验签成功，预期公钥指纹、配置文件和固件管理逻辑一致。
- [ ] 确认首次启动 OTP 策略、固件升级和恢复方案。明确是否另做无写入的硬件验证版本。
- [ ] 经所有者决定进入实机阶段后，验证 USB 枚举、LED、触摸确认、PIN、测试站点注册、断电登录、升级后凭据可用性。
- [ ] 按需测试 PRF、hmac-secret、OATH。单独评估 Secure Boot、Secure Lock 和防回滚，记录每次硬件状态变更。

## 8. 参考资料

- [NoLogo RP2350 USB 产品页](https://wiki.nologo.tech/product/raspberrypie/RP2350/rp2350usb/rp2350_usb1.html) · [同布局原理图](https://wiki.nologo.tech/assets/img/raspberrypie/USBRP2350/3.png) · [参考实物图](https://wiki.nologo.tech/assets/img/raspberrypie/USBRP2350/2.png)
- [RP2350 数据手册](https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf) · [picotool](https://github.com/raspberrypi/picotool) · [Pico SDK 2.3.1](https://github.com/raspberrypi/pico-sdk/tree/2.3.1)
- [Pico FIDO v8.4](https://github.com/polhenarejos/pico-fido/releases/tag/v8.4) · [本次 Pico Keys SDK 固定提交](https://github.com/polhenarejos/pico-keys-sdk/tree/9d7d77b640c1cc619627bdb7d819d46b88fe8762)
- [OTP 页面与密钥用途](https://docs.picokeys.com/production/otp-fuses/) · [防回滚说明](https://docs.picokeys.com/production/anti-rollback/) · [威胁模型](https://docs.picokeys.com/security/threat-model/)

实测依据为用户提供的开发板照片、背面引脚图、Windows PowerShell 日志及对按键灯色的最终更正。签名相关结论以本次归档版本为准，上游更新后需重新核对。
