# SB01 离线构建和检查

在仓库根目录使用已有 RP2350-USB-Codex.zip 和 sb01 目录，执行以下命令。构建和输出目录须为新路径。此示例使用本次云环境的工具链。工具要求为 Arm GCC 14.2.1、newlib、CMake、Ninja、patch、unzip、picotool 2.3.1、Python 3.12、cryptography 和 fido2 2.1.1。最后一项合成验证需要 picotool 完整版支持从 JSON 生成 OTP 映射。各命令不访问硬件。

```bash
source /workspace/rp2350/activate
export PATH="/workspace/rp2350/sb-tools:$PATH"
root=/workspace/rp2350/sb-rebuild
out=/workspace/rp2350/sb-release
bash sb01/build.sh "$root"
PYTHONPATH=/workspace/rp2350/hostpy bash sb01/test.sh "$root" /workspace/rp2350/otp-a/host/pico_fido
python3 -B sb01/sign.py "$root" "$out"
python3 -B sb01/test_provision.py "$out" "$(command -v picotool)"
```

test.sh 的第二个参数是 OTP01 模拟器的绝对路径，省略时只测试 SB01 自身重启。签名前 BIN 的 SHA-256 固定为 `ef645d920d487790e868f7f679e6b400e9fe103ffdd61e5d3c98ea94452e81b2`。构建使用环境中的 RP2350_SIGNING_PUBLIC_KEY_BASE64 与 RP2350_SIGNING_PUBLIC_KEY_SHA256，签名时另用 RP2350_SIGNING_KEY_BASE64。使用 Linux 匿名内存文件传递私钥，不将密钥放入仓库或成品。签名可能使用随机数。每次生成的 provision.py 只适用于同次签名的 UF2。不要混用不同构建的文件。
