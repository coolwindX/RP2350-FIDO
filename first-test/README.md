# Pico FIDO 8.4 · RP2350 USB 首测版 TEST01

> **历史阶段** · 此页仅供追溯。已启用 V1 的设备请勿执行下方烧录或 OTP 操作。请先查看 [V1 说明](../candidates/v1/)。

**仅供未启用 Secure Boot、没有正式凭据的 16 MiB 测试板使用。** 固件已签名。应用不烧写芯片 OTP，仍会在外部 Flash 上保存状态。不要绑定真实账户，不要导入日常使用的 PIN、密码或 OTP 种子。

## Windows 首次验证

1. 保留原来的完整 Flash 备份。若清理后再次启动过 MicroPython，先核实文件系统是否重建。若有待保留的数据或不确定设备状态，先停下核查，不要重复擦除。
2. 将 UF2 与 Windows 版 picotool 2.3.1 放在同一目录，在 PowerShell 中核对文件。第一项应返回 True，第二项的 Program Information 中 hash 和 signature 均应为 verified。

```powershell
$f = '.\PicoFIDO-8.4-RP2350-USB-RGB22-TEST01-signed-noOTP.uf2'
(Get-FileHash -Algorithm SHA256 $f).Hash -eq '7a9774b50db9863bb2f47628aae3e6288be18b48bf0eb01a04d3b577fa7f709d'
.\picotool.exe info -a $f
```

3. 只接这一块测试板。按住 BOOT 插入，出现 RP2350 盘后松开。运行 `.\picotool.exe info -a`（不带文件名），核对芯片 RP2350、Flash 16384K、secure boot 为 0。如有差异请停止。镜像里的 ARM Secure 和 extra security 描述镜像属性，芯片状态要从设备读。
4. 只把上面的 UF2 复制到 RP2350 盘。等复制结束及自动重启，勿在写入时拔出。不要使用 OTP 配置文件或任何 Secure Boot、Secure Lock 命令。
5. 查看设备管理器，预期出现 USB 复合设备、FIDO HID、CCID，硬件 ID 包含 `VID_2E8A&PID_10FE`。预期挂载后绿灯慢闪，处理时绿色快闪，确认时黄色长亮短灭。提示触摸时短按并松开 BOOT，勿按 RST。
6. 在 Windows 设置 → 账户 → 登录选项 → 安全密钥 → 管理中设置全新测试 PIN。若第一次使用就提示输入已有 PIN，请先核对设备和 Flash 状态，避免反复尝试或重置。
7. 在可信 WebAuthn 测试页（例如 https://webauthn.io ）用临时用户名注册，选择外部 USB 安全密钥，避免选到 Windows Hello 或手机。若可选，要求可发现凭据及用户验证。成功登录一次，等灯恢复慢闪后再等数秒，拔插后用同一站点再次登录。记录 PIN 提示、按键反应和结果，不记录 PIN 本身。
8. 若要复查芯片状态，按住 BOOT 重新插入，再用不带文件名的 `.\picotool.exe info -a` 查看 secure boot 是否仍为 0。此项只反映启动状态，无法证明整片 OTP 未变。异常时记录灯色和错误码，不执行擦除或锁定。

## 已完成的验证

| 项目 | 结果 |
|---|---|
| 源与基线 | 仓库 ZIP 和内部清单校验通过。两份原始未签名 UF2 与交接记录的 SHA-256 一致 |
| 首测构建 | 两次独立解包构建的签名前 BIN 逐字节相同，SHA-256 为 `85df2d599e4d037bf8cc522786bdd047f6d4a102a0941a8dd241674bf3935819` |
| 签名 | 配置的 secp256k1 私钥与公钥匹配，SHA-256(X ∥ Y) 与配置的指纹一致，X、Y 各为 32 字节大端数。picotool 校验镜像哈希与签名，Python 从 UF2 重算摘要并用配置公钥独立验签。修改副本中一个应用字节后，两项均失败，分区表哈希仍通过 |
| 文件 | 本次 UF2 为 1,036,800 字节。2024 个应用块与签名 BIN 相符，另含 RP2350-E10 特殊块。签名前后原 BIN 范围内仅分区表尾部的下一块指针变化。签名使用随机数，重签后文件哈希可变 |
| 板级 | RP2350 ARM-S，16 MiB，GPIO22 RGB，BOOTSEL，USB 2E8A:10FE。Firmware 0–1024 KiB，Binding 1024–1032 KiB，Data 1032–4096 KiB，均为左闭右开区间 |
| Linux 模拟器 | GetInfo、临时 PIN、ES256 可发现凭据注册、进程重启后凭据发现及断言验签通过。检查了 RP ID、用户在场和用户验证标志 |
| 尚待实测 | 未连接或刷写实物。Boot ROM 启动、USB/CCID、灯色、按键、真实掉电和浏览器互操作性均待验证 |

## 安全边界与后续升级

首测版在临时源码树中复用 SDK 的空设备密钥实现 `otp_rp2040.c`。目标芯片仍是 RP2350。已检查链接映射和反汇编，两个密钥指针都置空，未链接 RP2350 的 OTP 写入、迁移、锁页代码，已移除 Rescue 安全配置命令。若芯片已启用 Secure Boot，应用在初始化存储前停机。此版本不适合用作锁定后的恢复固件。

上游签名分支会加入回滚版本 5。本版只使用版本 8.4，未附带回滚行或 OTP 编程文件。上游状态判断、写入常量与 secure_boot.json 三者一致，但均与本次配置的公钥指纹不同。首测镜像未包含该上游指纹。未来如要启用安全启动，需单独核对自有指纹、密钥槽、版本策略和可恢复镜像，不能使用原包的安全启动 JSON。

未启用 Secure Boot 时，签名供离线核验，设备不强制只接受这把密钥。首测版使用 SDK 的 NO-OTP 派生路径，缺少芯片设备根密钥保护。切换到使用 OTP 的正式版时应重新初始化测试数据并重新注册，不能假定 PIN 或凭据可迁移。妥善保管签名密钥的离线备份，若将来只信任这一把密钥，丢失后可能无法签署可启动的更新。Flash 备份不能恢复 OTP。

## 离线复现

从仓库根目录运行。使用 Debian 13、Arm GCC 14.2.1、newlib、CMake 3.31.6、Ninja、picotool 2.3.1（含 Mbed TLS）、Python 3.12 和 cryptography。需提供新的工作目录名。当前云环境的工具链可用以下命令激活。

```bash
source /workspace/rp2350/activate
bash first-test/build.sh /workspace/rp2350/test-rebuild
python3 first-test/sign.py /workspace/rp2350/test-rebuild /workspace/rp2350/test-signed
```

签名从环境读取 RP2350_SIGNING_KEY_BASE64、RP2350_SIGNING_PUBLIC_KEY_BASE64 和 RP2350_SIGNING_PUBLIC_KEY_SHA256。脚本限定签名前的 BIN 摘要。私钥仅通过 Linux 匿名内存文件交给 picotool，结束后关闭并清理临时目录。原包、固件及脚本均不需要新增私钥文件。

模拟测试使用 fido2 2.1.1。主机编译单独放宽 GCC 的 inline 警告，使用模拟序列号、回环连接与临时 Flash，不影响 ARM 构建。

```bash
root=/workspace/rp2350/test-rebuild
export GIT_CEILING_DIRECTORIES="$root"
unset PICO_SDK_PATH RP2350_SIGNING_KEY_BASE64
cmake -S "$root/pico-fido" -B "$root/host" -G Ninja -DENABLE_EMULATION=1 \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_FLAGS="-Wno-error=inline -D__FOR_CI"
cmake --build "$root/host" --target pico_fido -j3
PYTHONPATH=/workspace/rp2350/hostpy timeout 25 python3 first-test/smoke.py "$root/host/pico_fido"
```
