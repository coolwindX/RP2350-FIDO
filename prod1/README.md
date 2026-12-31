# V1 候选构建说明

当前版本为 Pico FIDO 8.4，CTAPHID_INIT 为 8.4.4。防回滚安全版本为 1，使用 0x4E 和 0x51 开始的两组冗余行。分区布局和权限延续已验证的 SL01。分区表及应用分别使用同一 BOOTKEY0 对应的私钥签名。本次没有启用新的分区访问限制。

## 镜像职责与风险

| 角色 | 预期用途 | OTP 行为 |
|---|---|---|
| Recovery，ROLE 0 | 已完成封页、使用当前单密钥策略的同版本恢复候选 | 应用没有编程分支。Boot ROM 仍可能在启动前写入防回滚计数和强制位。只接受规定的回滚状态和 0x800 或 0xA00 策略 |
| Upgrade，ROLE 1 | 已完成 SL01 seal 的板 | 预期 Boot ROM 先应用版本 1 并设置 ROLLBACK_REQUIRED。应用核对锁定状态、设备密钥及两份签名，只在三份 BOOT_FLAGS0 均为 0x800 时写入 0xA00，回读后请求重启。已达 0xA00 时不重复编程 |
| Factory，ROLE 2 | 全新同型号板的一次部署候选 | 对符合规定空白状态的板自检、生成设备独有密钥、登记原公钥摘要、作废其余槽位、设置分区表签名要求及两页权限，最后启用安全启动、全局调试禁用和最高灵敏度毛刺检测。重启后由 Boot ROM 处理防回滚，应用只在预期终态继续 |

**Factory 可能在第一次启动时自动、永久写入，无交互确认。** 要求 ROM 版本 4、30 GPIO、JEDEC 容量码 0x18、Binding 和 Data 对应范围全为 0xFF，并检查相关 OTP 锁与空白行。设备必须来自受控供应链并在可信环境首次部署。首次启动时软件自检不能替代已建立的硬件信任根。若供电中断或状态不一致，可能停在 USB 初始化之前。当前没有自动续烧流程，不要重复尝试，更不要清除现有设备数据来满足条件。

新固件保留 BOOTSEL 升级路径，但尚未实测 V1 强制验签下的恢复。Recovery 仍依赖正确的单密钥、页面权限、版本、设备密钥及稳定供电。它无法修复任意部分写入，也无法回退 OTP。不得把它用作无副作用的启动探针。

## 已有记录和未完成工作

已完成两次独立编译，三类签名前 BIN 各自一致。picotool 2.3.1 与独立 ECDSA 校验均通过。篡改应用、分区表的副本被拒绝。主机运行了固件验签代码。Linux FIDO 模拟器从 SL01 切换至 V1 后仍能用原测试 PIN 和驻留凭据验证登录签名。模拟器没有执行 RP2350 的物理 OTP 写入或 ROM 启动流程。

实板已完成 SL01 封页和 V1 Upgrade。用户回读确认 BOOT_FLAGS0 三份均为 0xA00，最低安全版本为 1。重启后 LED 正常，原 Passkey 登录成功。详见[验收记录](../docs/validation.md)。旧 SL01 检查工具不适用于 V1。

Factory 的主机模拟覆盖写入顺序、空白检查、逐步模拟写入中断及预期终态。模拟使用替代的 ROM、随机数、签名结果和硬件，仅验证控制流程。实板恢复、拒绝旧版本、Factory 首次部署和掉电故障仍待验证。不要对真实凭据设备执行负向测试。

## 构建资料

- build.sh 调用 [prepare.sh](../tools/prepare.sh) 校验并解包 [源码快照](../vendor/)，再复制 [板级配置](../board/)。board.patch 以 SL01 为基础，脚本用 policy.inc 取代原初始化函数并按角色编译。validate.inc 验证签名，init_keys.inc 仅用于 Factory。
- inputs.sha256 依次保存 Recovery、Upgrade、Factory 签名前 BIN 摘要。工具链为 Arm GCC 14.2.1、newlib、CMake、Ninja、patch、tar、gzip、picotool 2.3.1、Python 3.12 与 cryptography。
- sign.py 要求原 SL01 镜像及现有 RP2350_SIGNING_PUBLIC_KEY_BASE64、RP2350_SIGNING_PUBLIC_KEY_SHA256 和 RP2350_SIGNING_KEY_BASE64。通过 Linux 匿名内存传递私钥。签名有随机性，实际存档文件以根目录 SHA256SUMS 为准。签名脚本不会生成替代密钥。
- test.sh、smoke.py 为 Linux FIDO 模拟器资料，依赖 fido2 2.1.1。test_image.py、test_image.c 用于主机侧验证。工作流仅构建、签名、校验和发布，不执行硬件烧录。

在已配置工具链的 Linux 环境中，从仓库根目录运行。两个目标目录均需为新路径。签名过程自带离线校验，不连接实板。

```bash
bash prod1/build.sh /tmp/pico-v1-build
python3 -B prod1/sign.py /tmp/pico-v1-build /tmp/pico-v1-out archive/SL01/*.uf2
```

参考 [RP2350 数据手册](https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf)、[Boot ROM 版本处理](https://github.com/raspberrypi/pico-bootrom-rp2350/blob/c6cdb1711f32c3e34faaebd58618a6d096dbd52e/src/main/arm/varm_launch_image.c) 和 [Boot ROM 分区验证](https://github.com/raspberrypi/pico-bootrom-rp2350/blob/c6cdb1711f32c3e34faaebd58618a6d096dbd52e/src/main/arm/varm_flash_boot.c)。

## GitHub Actions

在仓库的 Actions Secrets 中配置 `RP2350_SIGNING_PUBLIC_KEY_BASE64`、`RP2350_SIGNING_PUBLIC_KEY_SHA256` 和 `RP2350_SIGNING_KEY_BASE64`。公钥及指纹用于构建，私钥只注入签名步骤。工作流不会生成替代密钥。请限制 main 分支和发布标签的写入权限，发布前审查工作流与签名代码。

- 从 Actions 选择 **Pico FIDO firmware release → Run workflow**，选择 main，填写未使用的 `v主版本.次版本.修订号` 标签。也可将符合该格式的标签推送到 main 当前提交。普通分支推送和拉取请求不会触发签名。
- 在 Debian 13 上编译指定提交的 picotool 2.3.1 和三份固件。三个 BIN 必须与 `inputs.sha256` 完全一致。变更固件或工具链时，先独立复核构建结果，再更新基准。发布标签不会自动改变 CTAP 或 OTP 安全版本。
- 验证每份应用及分区表的签名，并检查篡改副本被拒绝。打包时只更新配套脚本中的镜像摘要，保留原签名公钥校验。解压后重新运行只读文件检查。
- Actions Artifact 仅保存两个 ZIP 和 SHA256SUMS，保留 1 天。独立的发布任务具有仓库内容写权限，校验后创建 Release，不覆盖已有版本。正式下载请使用 [Releases](https://github.com/coolwindX/RP2350-FIDO/releases)。
