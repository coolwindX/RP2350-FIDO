# RP2350 Pico FIDO · 项目存档

**当前暂停在 SL01 hardened。实板尚未 seal，未升级 V1。请勿直接刷入候选镜像。** 本分支保留从首次签名到单密钥加固的源码、已签名基线和后续候选构建。没有发布正式版本。

## 实物最后一次确认

板型为 RP2350A A4、QFN60、16 MiB 外置 Flash、GPIO22 RGB。应用基线 Pico FIDO 8.4。SL01 去除了 SB02 双闪，CTAPHID_INIT 构建号为 8.4.3。

```text
SL01 flash matches. Secure boot: 1 / BOOTKEY0 OK.
OTP phase: hardened / debug enable: 0
OTP pages 1 and 2 not yet sealed.
```

原 PIN 和已有 Passkey 在加固后登录成功。只使用原有的一套固件签名密钥。槽 1–3 已作废，全局调试已禁用，毛刺检测已按最高灵敏度永久启用。第 58 页由 OTP01 初始化，SL01 在启动时检查设备密钥与保护状态。第 1、2 页的 BOOTSEL 写权限尚未封闭。SL01 的检查未核实默认防回滚计数行，不能据此假定其为空。

## 续接所需资料

| 位置 | 内容 |
|---|---|
| [开发板档案](RP2350-USB.md) 与 RP2350-USB-Codex.zip | 原始硬件、SDK 和源码基线，早期状态仅供追溯 |
| [first-test](first-test/) · [otp01](otp01/) | 首次签名及设备密钥初始化，不能作为当前设备的恢复镜像 |
| [sb01](sb01/) · [sb02](sb02/) | 可信启动登记与签名升级验证，历史命令不要重跑 |
| [sl01](sl01/) · [archive/SL01](archive/SL01/) | 当前固件构建资料、实测镜像及原配套工具。该工具含永久写入能力，默认只读 |
| [prod1](prod1/README.md) · [候选存档](candidates/v1/) | 独立签名分区表、应用签名、安全版本 1、Recovery、Upgrade 和 Factory |
| [SHA256SUMS](SHA256SUMS) | 保存的镜像和 SL01 工具的文件摘要，路径相对仓库根目录 |

**本地文件要保留。** Windows 原 SL01 目录中的 `.sl01-hardened` 是封页所需的设备与启动会话记录，未上传。保留原目录、picotool 2.3.1 及 DLL。不要创建替代记录、重跑 lock 或重置 FIDO。签名私钥及离线备份由所有者单独保管。设备密钥、Flash 备份、OTP 转储和 PIN 不属于本仓库。

## 恢复工作时

1. 按用户要求暂停所有后续测试和不可逆操作。恢复时先确认实板仍是该 SL01 状态，并复核 0x4E–0x53、签名备份和同安全版本恢复方案。
2. 计划顺序为先完成 SL01 的 seal，断电验证后再一次性部署含防回滚及签名分区表的 Upgrade。封页仅限制 BOOTSEL 对两页 OTP 的写权限，保留签名 UF2 维护路径。此顺序依赖安全态仍能更新第 1 页，实板尚未验证。
3. 在可替代开发板验证恢复路径、封页后 Boot ROM 和安全态的写入行为、掉电中断处理，再决定何时对原板执行。Factory 只面向全新同型号板，独立验证后再考虑量产。
4. **任何 V1 镜像都可能在进入应用前永久推进防回滚。** 一旦要求防回滚版本，历史 SB01、SB02 和 SL01 将无法再用于恢复。当前板不要试刷 Factory。
