# Pico FIDO SL01 · 单密钥 Secure Lock

> **历史阶段** · 此页仅供追溯。已启用 V1 的设备请勿执行下方烧录或 OTP 操作。请先查看 [V1 说明](../candidates/v1/)。

适用于已在 SB02 实测通过的 RP2350A A4 QFN60、16 MiB、GPIO22 RGB 板。只信任原 BOOTKEY0。固件保留正常状态灯，移除紫红双闪，CTAPHID_INIT 构建号为 8.4.3。镜像及 GetInfo 主版本仍为 8.4。分区、AAGUID、PIN 和凭据格式保持不变。

**本轮先完成第 1 至 3 步。刷入 UF2 不会烧录 OTP。** 工具只在明确执行 lock 或 seal 并输入确认词时请求永久写入。只连接一块板，使用稳定供电。不要重置 FIDO、擦除 Flash、运行旧版 stage 或 enable。保留先前成功运行的 SB02 签名镜像。

## 1　检查本地文件

解压到新的可写目录，复制先前使用的 Windows x64 picotool 2.3.1 和随附 DLL 到 secure_lock.py 旁。使用 Python 3.9 以上版本。打开 PowerShell 运行以下命令。

```powershell
py -3 .\secure_lock.py file
```

成功提示为 `SL01 signed file and signer OK.`。本次签名 UF2 的 SHA-256 为 `ea14e5f2d98e653576a686e120d86e309e6d2facf364a8f66d2a256c7a629d97`。

## 2　试运行，不写 OTP

按住 BOOT 接入，出现 RP2350 磁盘后松开。只复制 `PicoFIDO-8.4-RP2350-USB-RGB22-SL01-signed.uf2` 到该盘。等待重启。

SL01 在 USB 和凭据存储初始化前核验 Secure Boot、槽 0、公钥摘要以及第 58 页权限和密钥互补数据。试运行阶段通过易失寄存器将四个毛刺检测器设为灵敏度 3，启用并锁定本次运行的检测配置。此阶段彻底断电可清除临时设置，重新启动 SL01 会再次应用。没有写入永久检测位。检测器异常或启动检查失败时可能无法枚举。

建议至少做 5 次正常冷启动，每次完全断电后不按 BOOT 重插。使用常用 USB 接口和计划使用的集线器，观察一段时间，测试正常按键和多次登录。用 webauthn.io 原有 Passkey 和原 PIN 验证，确认没有异常断连、重启、凭据丢失或需要重新注册。若不稳定，停止后续步骤。在未写入 OTP 时可以彻底断电后按住 BOOT，刷回之前通过的 SB02 排查。

**验证边界**　临时设置从应用启动后才生效，不能覆盖永久使能后的芯片上电和 Boot ROM 阶段。即使试运行稳定，也无法排除永久最高灵敏度导致重启甚至无法进入 BOOTSEL 的风险。不要在不接受该风险时执行 lock。

## 3　只读核对实板

按住 BOOT 插入，松开后运行以下命令。工具会核对本地签名、启动公钥、OTP 策略并回读 SL01 应用区，不读取第 58 页密钥、Binding 或 Data 分区。

```powershell
py -3 .\secure_lock.py check
```

本轮预期输出如下。

```text
SL01 signed file and signer OK.
SL01 flash matches. Secure boot: 1 / BOOTKEY0 OK.
OTP phase: trial / debug enable: 1
Read-only check complete. No writes requested.
```

trial 表示永久锁尚未写入。check 不能替代实际登录和稳定性观察。若出现 STOP、回读权限错误、闪存不一致或中间状态，不要执行任何写入或自行修改脚本跳过核验。先确认当前板和文件，保留终端提示。无需发送 OTP 转储、芯片 ID、PIN 或私钥。

## 4　不可逆操作一，作废备用槽、禁用调试并永久启用毛刺检测

只有前述实板验证全部通过，且确认接受不可逆影响时才执行。确保同一把签名私钥有可用的离线备份并验证过恢复能力，重要账户有独立备用登录方式。单密钥配置永久作废其他槽位，不能再登记替代公钥。失去全部私钥副本将无法签署新更新。关闭调试后失去 SWD 调试恢复途径。此步骤不要求把私钥放到 Windows 目录。

```powershell
py -3 .\secure_lock.py lock
```

按提示依次输入 `BACKUP AND TESTS OK` 和 `LOCK KEY0 ONLY`。工具先作废槽 1–3 并回读，再写全局调试禁用和最高灵敏度的毛刺检测配置。等待 `Hardening verified`。保留同目录的 .sl01-hardened 记录，不移动目录。

完成后彻底断电，正常重插，复测稳定性和旧凭据。再进入 BOOTSEL 执行 check。需显示 `OTP phase: hardened / debug enable: 0` 且没有 STOP。picotool 2.3.1 另有 secure debug enable 字段，它只显示独立的安全调试位，可能仍显示 1。本策略采用上游的全局 DEBUG_DISABLE，按全局状态与八份原始位共同核验。

## 5　不可逆操作二，限制 BOOTSEL 的 OTP 写入

**检查维护计划。** 本版保持 BOOTSEL 签名 UF2 升级通道，不启用防回滚、不强制分区表独立签名，也不关闭 USB 接口。第 1 页含这些启动策略位。若计划通过 BOOTSEL 更改这些策略，先停在 hardened。seal 后无法再通过 BOOTSEL 修改第 1、2 页。此限制仅针对 Bootloader，安全态页权限保持不变。

已确认上一步重启、登录、只读检查均通过，接受上述限制后才执行以下命令。

```powershell
py -3 .\secure_lock.py seal
```

按提示输入 `LOGIN OK` 和 `SEAL PAGES 2 AND 1`。先限制第 2 页，回读通过后才限制第 1 页。保留 .sl01-sealed。等待 `Page protection verified`，完全断电后正常重插，再用旧 Passkey 登录。返回 BOOTSEL 运行 check，应显示 `OTP phase: sealed / debug enable: 0` 及 `Secure Lock OTP policy verified after restart.`。这时才完成本版 Secure Lock 验收。后续升级到其他镜像时本工具的 SL01 回读检查将不再匹配。

## 写入异常

写入过程中保持供电，等待命令退出。若出现 STOP、掉电、硬件失联或回读失败，不要重复 lock 或 seal。只运行 check 诊断。slots-only、page2-only、冗余不一致或缺失本地记录均需单独核实。恢复旧固件不能撤销 OTP。脚本不会自动补写。检查工具会比对设备和启动会话的摘要，但不能证明人已完成登录或备份确认。
