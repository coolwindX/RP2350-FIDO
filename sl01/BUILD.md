# SL01 构建与核查记录

从项目根目录使用现有 RP2350-USB-Codex.zip 基线和 sl01 目录。Linux 环境使用 Arm GCC 14.2.1、newlib、CMake、Ninja、patch、unzip、picotool 2.3.1、Python 3.12、cryptography 和 fido2 2.1.1。以下命令使用工作区已构建的 SB02 模拟器及签名镜像。输出路径须为新路径。

```bash
source /workspace/rp2350/activate
export PATH="/workspace/rp2350/sb-tools:$PATH"
root=/workspace/rp2350/sl01-rebuild
out=/workspace/rp2350/sl01-release
bash sl01/build.sh "$root"
PYTHONPATH=/workspace/rp2350/hostpy bash sl01/test.sh "$root" /workspace/rp2350/sb02-a/host/pico_fido
python3 -B sl01/sign.py "$root" "$out" /workspace/PicoFIDO-SB02/*-SB02-signed.uf2
python3 -B sl01/test_lock.py "$out" "$(command -v picotool)"
```

使用已有 RP2350_SIGNING_PUBLIC_KEY_BASE64、RP2350_SIGNING_PUBLIC_KEY_SHA256 和 RP2350_SIGNING_KEY_BASE64。私钥仅通过 Linux 匿名内存传给签名程序。签名可能具有随机性，工具绑定到同次签名的 UF2。两次独立构建的 BIN 相同，SHA-256 为 `2ac4289e5dd92ac71b5e7575d0f6755ea6b6f2f07c0c80849a2d55e7d86e3e5b`。确认与已签 SB02 同一公钥、分区布局和权限相同，2030 个应用块及原 RP2350-E10 特殊块。picotool 与独立 ECDSA 验签通过，破坏应用字节后验签未通过。

## 受控状态变化

| 操作 | OTP 行 | 每行完整原始值变化 |
|---|---|---|
| lock 第一步 | 0x4B–0x4D | 0x000001 → 0x000E01，保留槽 0，作废槽 1–3 |
| lock 第二步 | 0x40–0x47 | 0x000001 → 0x000075，保持安全启动，禁用全部调试，启用毛刺检测并设灵敏度 3 |
| seal 第一步 | 0xF85 | 0x040404 → 0x141414，第 2 页 LOCK_BL 只读 |
| seal 第二步 | 0xF83 | 0x040404 → 0x141414，第 1 页 LOCK_BL 只读 |

本表供审查，不要手工写行。每次写入均限制在精确前态，核对同一次启动会话、SL01 应用区、BOOTKEY0 和其他槽位，写后验证原始冗余值。工具模拟写入结果与 picotool 2.3.1 离线生成的映射一致，覆盖错误镜像、换板、取消、未重启、部分写入和重复调用。C 测试覆盖模拟检测器寄存器、锁定状态及冗余异常。Linux 模拟器完成 SB02 → SL01 → SB02 → SL01，原测试 PIN、驻留凭据、AAGUID 和登录签名通过。模拟器不能证明物理供电、实板 Boot ROM 或 Windows USB 实际行为。未对实物执行任何写入。

依据见 [RP2350 数据手册](https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf)、[OTP 定义](https://github.com/raspberrypi/pico-sdk/blob/2.3.1/src/rp2350/hardware_regs/include/hardware/regs/otp_data.h)、[检测器定义](https://github.com/raspberrypi/pico-sdk/blob/2.3.1/src/rp2350/hardware_regs/include/hardware/regs/glitch_detector.h) 和 [Boot ROM OTP 接口](https://github.com/raspberrypi/pico-bootrom-rp2350/blob/c6cdb1711f32c3e34faaebd58618a6d096dbd52e/src/main/arm/varm_otp.c)。
