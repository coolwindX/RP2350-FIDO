# RP2350-FIDO

基于 [Pico FIDO 8.4](https://github.com/polhenarejos/pico-fido) 的 USB-A 硬件安全密钥固件，适配带 **16 MiB Flash 和 GPIO22 RGB 指示灯** 的 RP2350 USB 开发板。通过 USB HID 使用 WebAuthn 注册和登录，按板载 BOOT 键确认操作。

[硬件与引脚](board/README.md) · [固件选择](candidates/v1/README.md) · [构建与签名](prod1/README.md) · [实板验证](docs/validation.md)

> [!WARNING]
> 首次启动 V1 可能永久提高 OTP 防回滚版本。Factory 还会自动登记签名密钥并锁定安全配置，过程中没有确认提示。请勿将 Factory 刷入已有凭据的设备。

## 功能与验证状态

- **Passkey**　支持设备绑定的凭据。实板从 SL01 升级到 V1 后，原有 Passkey 可继续登录。
- **安全启动**　RP2350 Boot ROM 验证应用和分区表签名。仅保留 BOOTKEY0，禁用其他三个密钥槽、调试接口和 RISC-V 启动。
- **防回滚**　当前最低安全版本为 1。保留 BOOTSEL 维护入口，后续固件需使用同一签名密钥并满足最低版本要求。
- **硬件加固**　启用最高灵敏度毛刺检测，限制 BOOTSEL 写入 OTP 第 1、2 页。设备密钥存放在受保护的 OTP 区域。

目前已在一块开发板上验证升级、重启、LED 和原凭据登录。新板自动初始化、恢复、旧版本拒绝和掉电处理仍待实板验证。测试期间请保留其他登录方式。

## 硬件规格

| 项目 | 已验证配置 |
|---|---|
| 主控 | RP2350A，A4 步进，QFN60，双核 Arm Cortex-M33 |
| 存储 | 520 KiB SRAM，16 MiB 外置 QSPI Flash，8 KiB OTP |
| 接口 | 板载 USB-A 直插，USB 供电 |
| 指示灯 | GPIO22，单颗 WS2812 兼容灯，800 kHz，RGB 色序 |
| 按键 | BOOT 用于操作确认和进入 BOOTSEL，RST 用于复位 |
| 构建目标 | `rp2350_usb_rgb16`，`rp2350-arm-s`，Pico SDK 2.3.1 |

无需外接按键或指示灯。选板时请核对芯片步进、Flash 容量和灯脚。其他 RP2350 板型可能采用不同接线。

## 选择固件

| V1 镜像 | 适用设备 | 验证进度 |
|---|---|---|
| **Upgrade** | 已完成 SL01 封页、签名密钥匹配的设备 | 已通过实板升级与登录验证 |
| **Recovery** | 密钥、OTP 和设备数据仍完好的同版本设备 | 已离线验签，待实板恢复验证 |
| **Factory** | 符合[新板条件](candidates/v1/FACTORY.md)的全新同型号测试板 | 已离线验签和模拟测试，待实板验证 |

三份镜像均绑定项目签名公钥。自行部署前请确认后续固件签名能力。丢失唯一签名私钥后，无法再为已锁定的设备签发新固件。Recovery 无法撤销 OTP 设置，也无法找回丢失的凭据。

## 快速开始

### 使用已配置的安全密钥

1. 将设备直接插入 USB 接口，等待系统识别。实测识别完成后绿色指示灯闪烁。
2. 在支持 WebAuthn 的网站上添加通行密钥，选择 USB 安全密钥。按系统提示设置或输入 FIDO PIN。
3. 浏览器要求触碰安全密钥时，短按并松开 BOOT。退出后再次选择安全密钥登录，确认注册成功。

### 离线检查固件

在 Windows 上安装 Python 3.9 或更高版本，将 [picotool 2.3.1](https://github.com/raspberrypi/picotool/releases/tag/2.3.1) 的 `picotool.exe` 和配套 DLL 放入 `candidates/v1/`。在仓库根目录运行以下命令，无需连接开发板。

```powershell
py -3 .\candidates\v1\v1_check.py file
py -3 .\candidates\v1\factory_check.py file
```

检查工具会核对文件摘要、应用与分区表签名、签名公钥和安全版本。镜像已通过检查也不能据此判断某块板是否适用。部署前请阅读[各镜像的前置条件](prod1/README.md)。

## 下载与发布

[GitHub Releases](https://github.com/coolwindX/RP2350-FIDO/releases) 提供两个独立的签名包及 SHA256SUMS。已封页的 SL01 设备请阅读[升级说明](docs/upgrade.md)。Factory 仅适合全新测试板。请使用 ZIP 内配套的检查脚本，重新签名会改变文件摘要。

维护者可通过 [Pico FIDO firmware release](https://github.com/coolwindX/RP2350-FIDO/actions/workflows/firmware.yml) 发布，详见[发布流程](prod1/README.md#github-actions)。签名包在 Actions 中仅中转 1 天，Release 资产独立保存。

## 从源码构建

Linux 构建依赖 Arm GNU Toolchain 14.2.1、newlib、CMake、Ninja、patch、tar、gzip、支持签名的 picotool 2.3.1、Python 3.12 和 cryptography。将工具加入 PATH，按[构建说明](prod1/README.md)配置公钥及其指纹。以下命令校验存档并编译三份签名前的 BIN，不访问设备。

```bash
git clone https://github.com/coolwindX/RP2350-FIDO.git
cd RP2350-FIDO
sha256sum -c SHA256SUMS
bash prod1/build.sh /tmp/pico-v1-build
```

构建目录须为新路径。`role0`、`role1`、`role2` 分别对应 Recovery、Upgrade、Factory。签名步骤单独执行，需要原签名私钥。仓库不提供该私钥。

## 项目结构

| 路径 | 内容 |
|---|---|
| [board/](board/) | 开发板定义、引脚和 Flash 分区表 |
| [prod1/](prod1/) | V1 固件补丁、OTP 策略、镜像验证、构建与测试脚本 |
| [candidates/v1/](candidates/v1/) | 三种签名 UF2 和只读检查工具 |
| [vendor/](vendor/) · [tools/](tools/) | 离线源码依赖、构建准备及镜像检查 |
| [docs/](docs/) | 实板验收记录和维护注意事项 |
| [archive/](archive/) | 历史签名基线，供构建校验和追溯 |

`first-test`、`otp01`、`sb01`、`sb02` 和 `sl01` 保留早期开发过程。已部署 V1 的设备请勿重跑历史烧录流程。

## 许可与致谢

固件沿用 Pico FIDO 和 [Pico Keys SDK](https://github.com/polhenarejos/pico-keys-sdk) 的 [GNU AGPL v3](LICENSE)。[Raspberry Pi Pico SDK](https://github.com/raspberrypi/pico-sdk)、板级头文件及其他第三方组件保留各自的许可声明。硬件资料描述已适配的现成开发板，仓库不含该板的 PCB 设计源文件。
