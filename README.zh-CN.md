# RP2350-FIDO

[English](README.md) · **简体中文**

将 RP2350 USB-A 开发板用作硬件安全密钥。固件基于 [Pico FIDO 8.4](https://github.com/polhenarejos/pico-fido)，支持通过 USB 注册通行密钥（Passkey）和登录，使用板载 BOOT 键确认操作。

[下载固件](https://github.com/coolwindX/RP2350-FIDO/releases/latest) · [硬件与引脚](board/README.md) · [构建与签名](prod1/README.md)

> [!CAUTION]
> **刷入 Factory 会将开发板永久绑定到本项目的固件签名密钥。**
>
> 首次启动时，Factory 会自动写入一次性可编程存储器（OTP），**不会再次要求确认**。固件将项目签名公钥的摘要写入 BOOTKEY0，永久作废其余三个密钥槽。此后，应用和分区表都必须使用对应的私钥签名。项目不分发这把私钥。
>
> **如果你需要自行签署后续固件，请勿刷入预编译镜像。** BOOTSEL 维护入口仍然可用，但擦除 Flash 或重置 FIDO 都无法解除绑定。一旦签名私钥丢失，就无法再为这块板签发新固件。

## 功能

- **通行密钥与安全密钥**　通过 USB HID 使用 FIDO2/WebAuthn，支持存储和管理可发现凭据、设置 FIDO PIN、按 BOOT 键确认操作。用户验证策略允许时也支持传统 U2F。
- **一次性密码**　可通过 USB CCID 配合兼容的 OATH 客户端使用 HOTP 和 TOTP。
- **设备密钥**　每块板独立生成设备密钥，并将其保存在受保护的 OTP 页中。
- **安全启动**　启动 ROM 同时验证应用和分区表的签名。防回滚机制将最低安全版本设为 1。

### Passkey 签名算法

固件 **v8.4.4** 默认通过 CTAP `authenticatorGetInfo` 报告下列凭据签名算法。网站在注册通行密钥时使用 COSE ID 指定可接受的算法。

| 算法 | 签名方案 | COSE ID |
|---|---|---:|
| ES256 | ECDSA · NIST P-256 · SHA-256 | `-7` |
| ES384 | ECDSA · NIST P-384 · SHA-384 | `-35` |
| ES512 | ECDSA · NIST P-521 · SHA-512 | `-36` |
| ES256K | ECDSA · secp256k1 · SHA-256 | `-47` |
| ESB256 | ECDSA · brainpoolP256r1 · SHA-256 | `-265` |
| ESB384 | ECDSA · brainpoolP384r1 · SHA-384 | `-267` |
| ESB512 | ECDSA · brainpoolP512r1 · SHA-512 | `-268` |
| ML-DSA-44 | 后量子签名 · NIST 安全类别 2 | `-48` |
| ML-DSA-65 | 后量子签名 · NIST 安全类别 3 | `-49` |
| ML-DSA-87 | 后量子签名 · NIST 安全类别 5 | `-50` |

注册时还可以显式请求 **ESP256**（`-9`）、**ESP384**（`-51`）和 **ESP512**（`-52`），分别对应 P-256、P-384 和 P-521。这三个标识不在默认报告列表中。当前固件不支持使用 RSA 或 EdDSA（Ed25519、Ed448）创建通行密钥。

**优先考虑兼容性时，建议选用 ES256。** 设备设置可以缩小可用范围，浏览器和网站也必须支持所选算法。以上选项仅适用于通行密钥，不会改变固件签名密钥的绑定关系。

## 硬件要求

| 组件 | 规格 |
|---|---|
| 开发板 | RP2350 USB-A 直插板，RP2350A A4 步进，QFN60，30 个 GPIO |
| Flash | 16 MiB 外置 QSPI，JEDEC 容量码 `0x18` |
| 指示灯 | GPIO22，兼容 WS2812，RGB 色序，800 kHz |
| 按键 | BOOT 用于确认操作和进入 BOOTSEL，RST 用于复位 |

## RGB 指示灯

板载 GPIO22 指示灯的默认灯效如下，闪烁周期为近似值。

| 灯效 | 含义 | 建议操作 |
|---|---|---|
| 🔴 红色慢闪，每秒 1 次 | USB 接口尚未就绪 | 等待系统识别安全密钥。 |
| 🔵 蓝色慢闪，每 3 秒 1 次 | 接口挂起或空闲 | 刚插入时可能短暂出现，等待主机发起请求。 |
| 🟢 绿色慢闪，每秒 1 次 | 接口已就绪 | 可以开始注册或登录。 |
| 🟢 绿色快闪，每秒约 10 次 | 正在处理智能卡命令 | 保持设备连接。 |
| 🟡 黄色闪烁，约每 1.1 秒 1 次 | 等待按键确认 | 确认请求由本人发起后，短按并松开 **BOOT**。 |
| 🟢 绿色短闪 3 次 | 设备完成了一次无需按键的通行密钥请求 | 在浏览器中查看操作结果。 |

启动或复位时可能短暂切换颜色。仅凭灯效无法判断安全启动是否已启用。

## 在 Windows 上初始化新板

> [!WARNING]
> **仅使用全新且型号匹配的测试板。** Factory 自动初始化尚未在实板上验证。该流程会永久禁用调试接口和 RISC-V 启动，限制 BOOTSEL 对 OTP 第 1、2 页的写入，并将毛刺检测设为最高灵敏度。初始化期间断电可能导致开发板无法使用。请勿将 Factory 刷入已有凭据的设备。

### 1. 校验下载文件

从[同一个发布版本](https://github.com/coolwindX/RP2350-FIDO/releases/latest)下载 **`PicoFIDO-Factory-V1.zip`** 和 `SHA256SUMS`。运行以下命令，将结果与 `SHA256SUMS` 中 Factory 压缩包的摘要核对，一致后再解压。

```powershell
Get-FileHash .\PicoFIDO-Factory-V1.zip -Algorithm SHA256
```

安装 Python 3.9 或更高版本。将 [picotool 2.3.1](https://github.com/raspberrypi/picotool/releases/tag/2.3.1) 的 `picotool.exe` 及配套 DLL 放在 `factory_check.py` 旁。在该目录打开 PowerShell，先不接板，检查镜像及两份签名。

```powershell
py -3 .\factory_check.py file
```

### 2. 检查开发板

按住 **BOOT** 插入 USB，出现 `RP2350` 盘后松开。只连接这一块板。

```powershell
py -3 .\factory_check.py before
```

这项只读检查会核对板型、Flash 容量和部分 OTP 配置。固件还要求设备密钥区为空，Binding 和 Data 分区处于擦除状态。即使是新板，出厂预装程序也可能在这些分区留下数据。

### 3. 一次性刷入 Factory

只有在两项检查通过并接受永久签名绑定后，才将 `Factory` 目录中唯一的 `.uf2` 文件复制到 `RP2350` 盘。**只复制一次**，自动重启期间保持供电。

等待系统识别安全密钥，拔下后正常重新插入。再进入 BOOTSEL，检查已安装的固件和安全配置。

```powershell
py -3 .\factory_check.py after
```

**任何检查失败或设备无法识别时，请立即停止并保留报错。** 不要重刷、擦除开发板或手动补写 OTP。

## 注册第一个通行密钥

1. 不按 BOOT，重新插入设备。系统识别后，绿色指示灯闪烁。
2. 在支持 WebAuthn 的网站添加通行密钥，选择 **USB 安全密钥**，按提示设置或输入 FIDO PIN。
3. 浏览器提示触碰安全密钥时，短按并松开 **BOOT**。退出后使用新凭据重新登录，并保留其他账户登录方式。

## 使用PicoManager管理密钥

[PicoManager](https://github.com/coolwindX/PicoManager) 是一款管理 PICO FIDO USB 安全密钥上通行密钥和 OATH 账户的 Windows 原生应用。

## 维护与许可

请保留原始 ZIP 和包内配套的检查脚本。即使固件版本相同，重新签名也可能改变文件摘要。更新已有设备前请阅读[维护说明](docs/upgrade.md)。

固件沿用 Pico FIDO 和 [Pico Keys SDK](https://github.com/polhenarejos/pico-keys-sdk) 的 [GNU AGPL v3](LICENSE) 许可。[Pico SDK](https://github.com/raspberrypi/pico-sdk) 和其他依赖保留各自的许可声明。
