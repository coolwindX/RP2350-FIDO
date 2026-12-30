# SB02 离线构建和验证

使用项目中的 RP2350-USB-Codex.zip 源码基线、原 SB01 签名 UF2 与此目录。将 sb02 放在源码基线压缩包旁。从仓库根目录运行。示例使用本次工作区中现有工具、SB01 模拟器和原始签名镜像。新构建目录、输出目录应事先不存在。

```bash
source /workspace/rp2350/activate
export PATH="/workspace/rp2350/sb-tools:$PATH"
root=/workspace/rp2350/sb02-rebuild
out=/workspace/rp2350/sb02-release
bash sb02/build.sh "$root"
PYTHONPATH=/workspace/rp2350/hostpy bash sb02/test.sh "$root" /workspace/rp2350/sb-a/host/pico_fido
python3 -B sb02/sign.py "$root" "$out" /workspace/PicoFIDO-SB01-r2/*-SB01-signed.uf2
python3 -B sb02/test_verify.py "$out" "$(command -v picotool)"
```

依赖 Arm GCC 14.2.1、newlib、CMake、Ninja、patch、unzip、picotool 2.3.1、Python 3.12、cryptography、fido2 2.1.1。构建核对环境变量 RP2350_SIGNING_PUBLIC_KEY_BASE64 和 RP2350_SIGNING_PUBLIC_KEY_SHA256。签名程序还需 RP2350_SIGNING_KEY_BASE64，核对原 SB01 的 SHA-256 及签名公钥，使用 Linux 匿名内存传递私钥。密钥不包含在包内。重新签名的文件摘要可能变化，请配套使用每次生成的 verify.py 和 UF2。

## 本次离线验证

- 独立构建两次，签名前 BIN 逐字节相同，SHA-256 为 `5337ed07a063a4712527685144dc2d90ebc9d9cda3a12c8ece2e2ba430f00c65`。
- 检查链接映射及 OTP 代码。应用没有 OTP 编程入口，运行时沿用第 58 页易失性非安全态访问限制。测试覆盖空白、未启用安全启动、错误公钥、额外有效密钥、未使用槽失效、权限不符和互补数据损坏。
- 核对 16 MiB Flash、RP2350 ARM-S、原分区布局和权限、AAGUID 及公钥。签名 UF2 包含 2028 个连续应用块和原有 RP2350-E10 特殊块。没有 Binding 或 Data 数据块，没有新增回滚版本。picotool 与独立 ECDSA 验签通过，篡改单字节的测试副本未通过。
- Linux 模拟器使用临时数据，在 SB01 新设测试 PIN 并注册 ES256 驻留凭据，依次切换 SB02、SB01、SB02。每次均验证旧凭据发现、PIN、登录签名和 AAGUID。CTAPHID_INIT 分别返回 8.4.0 和 8.4.2。
- 通过模拟 OTP 与 picotool 2.3.1 的离线输出验证检查器。没有在此工作区连接实板，实际 Boot ROM 验签、USB、灯效、凭据保留和恢复需要实板验证。
