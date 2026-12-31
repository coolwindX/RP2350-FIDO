# Pico FIDO SB02 · 签名升级实板测试

> **历史阶段** · 此页仅供追溯。已启用 V1 的设备请勿执行下方烧录或 OTP 操作。请先查看 [V1 说明](../candidates/v1/)。

仅适用于目前已通过 SB01 验收的 RP2350A A4 QFN60、16 MiB、GPIO22 RGB 测试板。硬件 Secure Boot 已生效，单独信任 BOOTKEY0，第 58 页已由 OTP01 初始化。全新板不能用这个版本首次部署。

## 升级前

保留已验证的 SB01 签名 UF2，确认能使用原 PIN 和原测试 Passkey 登录。不要重置 FIDO、擦除 Flash、清理 Binding/Data 或再次运行旧版的 stage、enable。这个包没有 OTP 编程工具。

将压缩包解压到新目录，复制先前验证过的 picotool.exe 2.3.1 及其 DLL 到 verify.py 旁。在此处打开 PowerShell。仅连接这一块板，按住 BOOT 插入，出现 RP2350 磁盘后松开。执行以下只读检查。

```powershell
py -3 .\verify.py check
```

检查工具只依赖 Python 3.9 以上和 picotool。先校验本地 UF2 文件、签名及公钥，再核对实板 Secure Boot、BOOTKEY0、其余槽位和第 1、2 页的权限。不会读取第 58 页。成功时包含以下几行。

```text
SB02 file, signature and signing key OK.
Secure boot: 1 / BOOTKEY0 matches SB02 / slots 1-3 empty.
Pre-lock policy matches SB01. Secure Lock is NOT enabled.
Read-only check complete. This does not identify the running firmware.
```

如果显示 STOP，先停下。未连接设备时可用 `py -3 .\verify.py file` 单独验签。该命令不能替代实板核对。

## 刷入与验收

1. 只把目录中的 `PicoFIDO-8.4-RP2350-USB-RGB22-SB02-signed.uf2` 复制到 RP2350 磁盘。等复制完成并自动重启。无需再次烧录启动密钥。
2. 正常启动时应先出现两次紫红色短闪，每次亮约 180 ms、间隔约 150 ms。随后恢复原有运行灯效。可断电后不按 BOOT 重插，再观察一次。支持 CTAPHID_INIT 的工具可以核对构建号 8.4.2。标准 CTAP GetInfo 和镜像版本仍为 8.4。
3. 在 webauthn.io 选择原来的实体安全密钥，使用原 PIN 和原 Passkey 登录。不要重新注册来代替验证。确保浏览器没有使用其他设备或云端凭据。
4. 再次按住 BOOT 插入并运行同一条 check。确认仍为 secure boot 1，只有 BOOTKEY0 匹配。正常拔插后恢复使用。请只反馈双闪、旧凭据登录和 check 结果，勿提供 PIN、密钥、完整芯片标识或 OTP 转储。

**判据**　check 只验证本地文件和设备启动配置。SB01 与 SB02 共用签名密钥，不能凭 check 区分正在运行的固件。须同时看到双闪或 CTAPHID_INIT 构建号变化，并确认原凭据可用。

## 异常与恢复

如果写入中断、设备不能启动或版本标记不明确，停止后续锁定并保留现状。若 BOOTSEL 仍能进入且启动策略未变，可用之前验证过的原版 SB01 签名 UF2 恢复应用，再正常断电重启。其 SHA-256 为 `34c896b3e3b60d4119ec25ac6a8d5aff082fc8e9ffa7185da2bc606eec558a4f`。恢复应用不会还原已经丢失的数据。原凭据异常时不要执行重置或重复猜 PIN。TEST01、OTP01 不适合作为当前安全启动配置下的恢复固件。

## 单密钥 Secure Lock 准备

本次只核验锁定前状态。后续使用现有 BOOTKEY0，永久作废槽 1–3 的计划保留，未在本包执行。详见 SECURE-LOCK.md。SB02 启动检查要求硬件 Secure Boot 已生效、只有槽 0 的 KEY_VALID 置位、槽 0 未失效、公钥摘要匹配，且第 58 页权限和两组密钥互补数据有效。异常时会在 USB 启动前停止。
