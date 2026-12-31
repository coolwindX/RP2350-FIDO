# Pico FIDO 8.4 · SB01 安全启动操作单（工具修订版 r2）

> **历史阶段** · 此页仅供追溯。已启用 V1 的设备请勿执行下方烧录或 OTP 操作。请先查看 [V1 说明](../candidates/v1/)。

适用范围为已经通过 OTP01 实测的 RP2350A A4、QFN60、16 MiB、GPIO22 RGB、BOOTSEL 板。本包使用之前的固件签名密钥。**只刷入 SB01 不会开启 Secure Boot。工具默认只读。**

## 已有 SB01 固件的用户

本次只修正电脑端脚本。UF2 与原 SB01 逐字节一致。已经刷入 SB01 时，直接用本包的 `provision.py` 替换旧脚本，保留原文件名，跳到第 3 步。不要重复刷机、擦除或重置 FIDO。

picotool 2.3.1 需要将 `-c 1` 和 `-r` 或 `-e` 放在 `-n` 前面。旧参数顺序会把 `1` 当成额外的行号。原命令中出现的 `OTP_DATA_CHIPID1` 是芯片标识的一部分。修订版只报告行号范围、退出码及错误类别，不输出行内容。

## 不可逆影响

- `stage` 永久登记第 0 槽的公钥指纹并标记有效。此时仍允许未签名启动。`enable` 永久开启签名强制验证，同时永久禁用 RISC-V 核，设备以后使用 ARM。没有撤销命令，擦除或恢复 Flash 都不能回退 OTP。
- 需要保留可用的私钥离线备份、当前签名 UF2 和完整的构建资料。先在所有者控制的环境确认备份可用。不要把私钥复制到操作目录，也不要发送给他人。重要账户先确认有其他登录方式。没有可恢复的签名密钥时，先停在只读检查。
- 不会作废其余三个密钥槽，不会设置 Secure Lock、防回滚、额外的分区表签名要求、调试禁用或 BOOTSEL 禁用。保留这些入口意味着具备物理访问能力的人仍可能增加信任的密钥或使用调试接口。若需要防范这种情况，需另行规划密钥轮换和永久锁定。
- **务必先换成 SB01 并实测。** TEST01 和 OTP01 都会在检测到安全启动后停止，即使签名相同也不能作为恢复固件。原厂未签名 MicroPython 也不能再直接启动。

## Windows 操作步骤

全程只连接这一块测试板。准备可信的 Windows x64 版 [picotool 2.3.1](https://github.com/raspberrypi/picotool/releases/tag/2.3.1) 及其随附 DLL、Python 3.9 以上版本。脚本只用 Python 标准库。将压缩包解压到可写目录，再把 `picotool.exe` 和随附 DLL 放到 `provision.py` 旁。在这个目录打开 PowerShell。若用 `python` 启动 Python 3，可将以下 `py -3` 换成 `python`。不要更改文件名或在两次写入之间移动目录。

### 1 · 只检查文件

```powershell
py -3 .\provision.py file
```

预期显示 `SB01 file, signature and public key OK.`。本次 UF2 的 SHA-256 为 `34c896b3e3b60d4119ec25ac6a8d5aff082fc8e9ffa7185da2bc606eec558a4f`。下方每一步均需等上一条命令成功后再继续。

### 2 · 先刷兼容固件，保持安全启动关闭

按住 BOOT 插入，出现 RP2350 盘后松开。只将 `PicoFIDO-8.4-RP2350-USB-RGB22-SB01-signed.uf2` 复制到该盘。等设备自动重启，用 OTP01 时注册的测试凭据登录，确认原 PIN、按键和断电重插登录正常。**不要重置 FIDO，不要擦除 Data 或 Binding。** 若凭据不可用或 USB 不枚举，停在这里。在尚未启用安全启动时可恢复原 OTP01 镜像排查。

### 3 · 只读核对实物

再次按住 BOOT 插入，松开后运行以下命令。

```powershell
py -3 .\provision.py check
```

首次登记前预期 `Boot key state: unprovisioned / secure boot: 0` 和 `SB01 flash readback OK`。这描述的是启动信任配置。OTP01 已经在第 58 页生成设备密钥。check 只读取所需的启动配置、权限和应用区，不读取第 58 页密钥数据，不提交 OTP 写入。

本工具按这块板的实测值核对启动配置页和公钥页。第 1、2 页 LOCK0（0xF82、0xF84）均为 0，LOCK1（0xF83、0xF85）均为 0x040404。三个字节应完全一致，每个字节的 LOCK_NS=1、LOCK_BL=0、LOCK_S=0。非安全态只读，后两项未限制 BOOTSEL 和安全态读写。参见 [RP2350 Boot ROM 权限处理](https://github.com/raspberrypi/pico-bootrom-rp2350/blob/c6cdb1711f32c3e34faaebd58618a6d096dbd52e/src/main/arm/varm_misc.S)。这些数值只是核对条件。脚本不会写权限行，切勿为匹配条件修改 OTP。若更换开发板，应先重新评估实际权限。

如果出现 `Page 58: BOOTSEL read denied`，表示主机不能直接核验相应权限值。脚本只对单独查询 0xFF4 或 0xFF5 且设备明确返回 permission failure 的情况作此标记。可读时仍要求 LOCK0 为 0、LOCK1 为 0x3C3C3C。启动槽位、标志、启动相关页权限和 Flash 回读的任何错误都将停止执行。

**拒读本身不能证明密钥或权限正确。** SB01 在启动 USB 前会检查第 58 页两项权限及两组密钥与互补数据。只有刷入这个已验签的 SB01、正常启动并实际使用 OTP01 旧凭据登录成功，才可在后面的写入命令中按提示输入 `LOGIN OK`。此项由操作者确认，脚本不能替你验证网站登录。若有 STOP 或无法确认登录成功，先停止，不要运行 stage 或 enable。

### 4 · 登记公钥指纹，首次永久写入

仅在已确认接受不可逆更改、备份可用、旧凭据可登录且供电稳定时执行。保持 BOOTSEL 连接。

```powershell
py -3 .\provision.py stage
```

按提示输入 `STAGE`。工具先写 BOOTKEY0，回读确认 ECC 数据与已签名镜像的公钥指纹一致，才写入 KEY_VALID 的 3 份冗余值。成功时显示 `Key 0 verified. Secure Boot still OFF.`。同目录生成的 `.sb01-staged` 保存文件、板号和启动随机值的哈希。请保留此文件。不要在写入或校验过程中断电。

**命令成功结束后拔下，不按 BOOT 重新插入，实际登录一次。** 登录正常后再拔下，按住 BOOT 重新插入。运行第 3 步的 check，预期显示 staged 且 secure boot 为 0。此时仍可停下。

### 5 · 永久开启，仅限同一块板

```powershell
py -3 .\provision.py enable
```

确认接受永久启用 ARM 签名启动和禁用 RISC-V 后，按提示输入 `ENABLE ARM ONLY`。工具再次确认设备身份、启动会话、签名、Flash 内容和密钥槽，然后只写入 CRIT1 的 Secure Boot 位。等待 `Enable bits verified` 后再拔下。若提示 STOP 或中途掉电，不要重复写入，按下方异常说明处理。

### 6 · 断电验证

正常插入并使用原凭据登录，确认 PIN 和按键。再按住 BOOT 拔插进入 BOOTSEL，运行以下只读命令。

```powershell
py -3 .\provision.py check
.\picotool.exe info -a
```

应看到 `Boot key state: enabled`、`secure boot: 1`，可用 CPU 为 ARM。最后正常重插，复测已有凭据。以芯片状态和实际登录共同作为完成依据。镜像文件的 `signature: verified` 或 `extra security: enabled` 不能证明硬件已经开启。无需刷入未签名镜像做反向测试。

## 遇到异常

停止写入，保留当前文件和状态，仅执行 check。若只读检查不能完成，查看 `.\picotool.exe info -a` 的设备部分，记录错误提示、secure boot、revision 和 flash size。不要公开 chipid、boot_random、OTP 转储、PIN 或密钥。遇到 key-only、部分冗余位、不匹配或断电，先核实已写入的行。**不要直接加载上游 secure_boot.json，勿尝试整片擦除。** 已启用后，如需重刷，优先使用本包已验签的 SB01，保留数据分区。

## 操作范围与证据

| 阶段 | 作用 |
|---|---|
| SB01 应用 | 第 58 页原有 DEVK、MKEK 及互补数据只读，保留运行时非安全态访问限制。保持 AAGUID、序列号派生、USB 和分区。无 OTP 编程入口 |
| stage 第一步 | 0x80–0x8F，ECC，32 字节 SHA-256(X ∥ Y)。公钥来自已签名镜像，两个坐标各 32 字节，大端。该指纹已与环境配置、固件常量及 picotool 输出核对 |
| stage 第二步 | 0x4B–0x4D，原始 24 位，每行仅 bit 0 为 1 |
| enable | 0x40–0x47，原始 24 位，每行仅 bit 0 为 1 |
| 离线结果 | 两个独立目录的 BIN 逐字节相同。UF2 有 2028 个应用块和 RP2350-E10 特殊块，picotool 和独立 ECDSA 验签通过，修改副本被拒绝。模拟写入行与 picotool 2.3.1 合成的 OTP 映射一致 |
| 验证边界 | 对模拟 OTP 和本地 FIDO 模拟器进行测试。已验证切换后旧测试凭据登录。没有连接实际开发板，未测试 Windows USB 通信、真实烧录或 Boot ROM 强制验签 |

依据为 [RP2350 数据手册](https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf)、[Pico SDK 2.3.1 OTP 寄存器定义](https://github.com/raspberrypi/pico-sdk/blob/2.3.1/src/rp2350/hardware_regs/include/hardware/regs/otp_data.h) 和 [picotool 2.3.1](https://github.com/raspberrypi/picotool/tree/2.3.1)。
