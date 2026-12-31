# RP2350 Pico FIDO · V1 实板验收记录

**当前板已完成 SL01 封页和 V1 Upgrade。** 实测确认重启后 LED 正常，原 Passkey 登录成功。保留当前固件，无需再次写入 OTP。Factory 仅供另一块全新同型号测试板。

## 实板结果

RP2350A A4、QFN60、16 MiB 外置 Flash、GPIO22 RGB。应用基线 Pico FIDO 8.4。以下记录来自 Windows 上的实机操作和只读回读。

| 阶段 | 实测结果 |
|---|---|
| SL01 seal | 先封第 2 页，再封第 1 页。重启后 sealed，调试关闭，原凭据登录成功 |
| v1_check.py before | SL01 匹配，BOOT_FLAGS0 三行及默认版本六行均为零 |
| v1_check.py after | Upgrade 与 Flash 匹配。Secure Boot 开启，BOOTKEY0 匹配，调试关闭，封页保持生效 |
| OTP 0x48–0x4A | 三行均为 0x000A00。0x800 要求防回滚，0x200 要求分区表签名 |
| OTP 0x4E–0x53 | 依次为 1、1、1、0、0、0。最低安全版本为 1 |
| 功能 | LED 正常，已有 Passkey 登录成功。未逐项验证所有凭据和扩展功能 |

继续使用唯一的原签名密钥。BOOTKEY1–3 已作废，全局调试禁用，毛刺检测以最高灵敏度启用。封页限制 BOOTSEL 写入 OTP 第 1、2 页。保留 BOOTSEL 固件维护入口。没有对本板试刷旧版本或损坏的镜像。

## 后续维护

- 单独妥善保留原签名私钥的离线备份、原版签名 Upgrade 和同版本 Recovery，以及 picotool 2.3.1 和 DLL。请勿在仓库保存私钥、设备密钥、OTP 转储、PIN 或 Flash 备份。
- 当前状态可用原包的 `py -3 .\v1_check.py after` 只读复核。该工具绑定本次镜像。保留其他登录方式，避免依赖单个硬件凭据。
- 后续固件需使用原签名密钥签署应用和分区表，安全版本至少为 1。勿再刷 SB01、SB02 或 SL01。Recovery 已验签，尚未实板验证，不能恢复损坏的 OTP 或丢失的凭据。
- [Factory V1](../candidates/v1/FACTORY.md) 已完成离线校验。需另备全新同型号板验证自动初始化、重启、新凭据注册和登录。恢复、旧版本拒绝及实际掉电场景尚未在实板验证。
