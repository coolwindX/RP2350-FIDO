# Pico FIDO V1 · Upgrade 与 Recovery

本包仅用于已完成 SL01 封页、使用本项目 BOOTKEY0 的 RP2350A A4 QFN60 测试板，要求 16 MiB Flash 和 GPIO22 RGB。已运行 V1 的板无需为同一版本重新烧录。请使用与当前设备镜像配套的检查脚本，重新签名后即使版本相同，文件摘要也可能变化。

**两个镜像首次启动都可能永久提升 OTP 防回滚版本。** 升级后无法使用旧 SL01、SB02 或 SB01 恢复。开始前请确认签名私钥有可用的离线备份，账户仍有其他登录方式，且供电稳定。不要擦除 Flash、重置 FIDO 或手动写 OTP。

## 只读检查

在 Windows 上完整解压 ZIP，保留两个子目录。将 picotool.exe 2.3.1 及其配套 DLL 放在 v1_check.py 旁，安装 Python 3.9 或更高版本。在脚本目录打开 PowerShell。

1. 无需接板，运行 `py -3 .\v1_check.py file` 核对包内文件和签名。
2. 只连接目标板，按住 BOOT 插入 USB，出现 RP2350 磁盘后松开。运行 `py -3 .\v1_check.py before`。
3. 仅当显示 `PRECHECK OK: sealed SL01, rollback counter empty.` 且确认接受不可逆风险时，才将 Upgrade 目录中唯一的 UF2 复制到该盘一次。保持供电，等待自动重启完成。
4. 验证原 Passkey 登录，完全断电重插再登录。再次进入 BOOTSEL，执行 `py -3 .\v1_check.py after`。预期识别 Upgrade、最低安全版本 1 和强制签名分区表。

若遇到 STOP、回读不一致或无法登录，请停止操作，保存报错。可在 BOOTSEL 下运行 `py -3 .\v1_check.py status` 只读诊断。不要重刷或发送完整 OTP 转储。

## Recovery 限制

Recovery 已离线验签，尚未完成实板恢复验证。它依赖匹配的设备密钥、启动策略、页权限及版本状态。无法回退 OTP、修复任意中断状态或找回丢失的凭据。检查脚本识别到 Recovery 会停止，只有 Upgrade 才能通过升级后检查。
