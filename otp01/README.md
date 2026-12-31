# Pico FIDO 8.4 · RP2350 USB · OTP01

> **历史阶段** · 此页仅供追溯。已启用 V1 的设备请勿执行下方烧录或 OTP 操作。请先查看 [V1 说明](../candidates/v1/)。

**刷入 UF2 后设备会自动重启。首次启动会在 USB 枚举前永久写入芯片 OTP。** 若暂时不接受永久写入，请留在 TEST01。单纯在电脑上下载、校验文件不会改动设备。

这版适用于刚完成 TEST01 验收的 RP2350 USB 板。沿用 16 MiB Flash、GPIO22 RGB、BOOTSEL 和原有分区。TEST01 实测插入时蓝闪，识别后绿闪，webauthn.io 使用 Direct 时读出 AAGUID `89fb94b7-06c9-3673-9b7e-30526d968145`。OTP01 保留相同 AAGUID。

## 切换前

- 先确认板上只有可丢弃的测试数据。重置会删除 FIDO 凭据、PIN 和相关存储中的数据。若绑定过正式账户，请先增加并验证其他登录方式。不要指望通过 Flash 备份回退 OTP。
- 若存入过 OATH 种子、OTP 应用数据或 Vault 内容，先单独处理，FIDO 重置不能保证清理或迁移这些数据。首次切换无需整片擦除。
- 关闭其他安全密钥管理程序，只接这块板。准备稳定供电，复制和首次初始化期间不要拔出或复位。若设备曾运行过其他写入 OTP 的固件、当前状态不明或已有旧版设备密钥，先停止刷写并核对历史。
- 本次只签署镜像。未启用 Secure Boot、Secure Lock 或防回滚。未启用 Secure Boot 时，芯片不强制只运行经此密钥签名的固件。可替换固件或使用调试接口的人仍可能接触设备密钥。重要账户应有独立的备用登录方式。

## Windows 操作

1. 将 UF2 和 picotool 2.3.1 放在同一目录。在 PowerShell 中核对下载文件。哈希比较应为 True，Program Information 中的 hash 与 signature 均应为 verified。

```powershell
$f = '.\PicoFIDO-8.4-RP2350-USB-RGB22-OTP01-signed-noSecureBoot.uf2'
(Get-FileHash -Algorithm SHA256 $f).Hash -eq '8ebae67d0e1c2f0d7ae0b6bcfbcd0e2d3c4868e4720a83cfb6d7642486165def'
.\picotool.exe info -a $f
```

2. 按住 BOOT 插入，出现 RP2350 盘后松开。运行 `.\picotool.exe info -a`（无文件名），核对芯片 RP2350、Flash 16384K、secure boot 为 0。镜像属性 ARM Secure 和 extra security 不能表示芯片已启用安全启动。设备信息无法证明全部 OTP 为空。
3. **确认接受永久写入后**，只复制本包的 UF2 到 RP2350 盘。等待系统识别 USB 设备，预期 VID/PID 为 `2E8A:10FE`，挂载后绿灯慢闪。不要手动写 OTP 或使用上游 secure_boot.json。
4. **在新版启动后执行一次 FIDO 重置。** TEST01 与 OTP01 的密钥派生方式不同，原有 PIN 和 Passkey 不可直接沿用。打开 Windows 设置 → 账户 → 登录选项 → 安全密钥 → 管理 → 重置。按系统提示重新插入，固件默认仅在上电后前 10 秒接受重置请求。需要确认时短按并松开 BOOT。RST 只重启芯片。完成后等写入结束，再拔插一次。不要反复输入旧 PIN。
5. 设置新 PIN，在 webauthn.io 用新测试用户名注册。选择外部安全密钥，Attestation 设为 Direct，可发现凭据与用户验证设为 Required。先登录一次，等灯恢复慢闪且写入完成后拔插，再登录一次。核对 AAGUID。可重新进入 BOOTSEL 复查 secure boot 仍为 0。
6. 若长时间未枚举，请勿反复刷写、强制擦除或锁定。充分等待后按住 BOOT 重新插入，先读取设备信息。安全启动已开启、旧密钥槽非空、页权限异常、写入失败或配对数据不完整都可能导致固件在 USB 启动前停止。请勿分享 OTP 转储、PIN 或设备密钥。

## 写入范围与验证记录

| 项目 | 本版行为 |
|---|---|
| 第 58 页 | DEVK 位于 0xE80–0xE8F，MKEK 材料位于 0xE90–0xE9F。空槽由芯片本地生成。后半页 0xEA0–0xEBF 存放对应的按位互补数据 |
| 第 58 页权限 | 0xFF5 设置非安全态和引导加载程序的访问限制，保留安全态固件访问能力。此权限更改不可逆。未写入任何启动公钥、启动使能位或调试锁 |
| 定制范围 | 保留 RP2350 原生 OTP 后端，限定可写行及长度，移除 Rescue 安全启动命令和上游启动密钥写入逻辑，禁止迁移或作废第 59 页旧密钥。检测到异常时停止。写入不具备断电回滚能力 |
| 构建 | Pico SDK 2.3.1，ARM-S，Release。两处独立工作目录的签名前 BIN 一致，SHA-256 为 `c2b2f0b86e525b38a8cffa06f125a7446114336e5ac84a865ba808728a1c0aae` |
| 签名 | 复用已配置 secp256k1 私钥，核对对应公钥及 SHA-256(X ∥ Y)。签名使用 Linux 匿名内存文件。picotool 和独立 ECDSA 校验通过，修改应用一个字节的副本被拒绝。重签后文件哈希可能不同 |
| UF2 | 1,041,920 字节。2034 个应用块与 BIN 相符，另有 RP2350-E10 特殊块。分区表哈希通过，Firmware 1024 KiB、Binding 8 KiB、Data 3064 KiB。无回滚版本 5 元数据 |
| 离线测试 | 模拟空白初次启动、再次启动零写入、异常槽位、已启用安全启动以及五次写入分别失败。Linux 模拟器使用模拟设备密钥，验证了 TEST01 存储切换、FIDO 重置、新 PIN、ES256 注册和重启后断言验签 |
| 待上板 | OTP 的物理写入、权限生效、实际 USB 枚举、按键和断电登录仍待验证。此次未操作开发板 |

## 复现

使用仓库的 vendor 和 board 目录，在仓库根目录运行。使用 Arm GCC 14.2.1、newlib、CMake、Ninja、patch、picotool 2.3.1、Python cryptography 和 fido2 2.1.1。下例引用当前云环境的工具链和模拟器依赖，构建和签名输出必须使用新目录。

```bash
source /workspace/rp2350/activate
root=/workspace/rp2350/otp-rebuild
bash otp01/build.sh "$root"
PYTHONPATH=/workspace/rp2350/hostpy bash otp01/test.sh "$root"
python3 otp01/sign.py "$root" /workspace/rp2350/otp-signed
```

如需模拟跨版本重置，在 test.sh 的工作目录参数后再传入 TEST01 Linux 模拟器的绝对路径。签名脚本只接受上述签名前 BIN 摘要，通过环境变量 RP2350_SIGNING_KEY_BASE64、RP2350_SIGNING_PUBLIC_KEY_BASE64、RP2350_SIGNING_PUBLIC_KEY_SHA256 获取既有配置。请勿把变量值放入脚本或日志。
