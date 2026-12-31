# 固件源码依赖

`sources.tar.gz` 保存构建所需的离线源码和上游许可。所有构建脚本共用 [prepare.sh](../tools/prepare.sh)，先核对本目录的 [SHA256SUMS](SHA256SUMS)，再将源码展开到新目录，并从 [board](../board/) 复制板级头文件和分区表。

| 组件 | 版本或来源 |
|---|---|
| [Pico FIDO](https://github.com/polhenarejos/pico-fido/tree/5410ea25a26a68a2752a149b009b40417c964785) | v8.4，`5410ea25a26a68a2752a149b009b40417c964785` |
| [Pico Keys SDK](https://github.com/polhenarejos/pico-keys-sdk/tree/9d7d77b640c1cc619627bdb7d819d46b88fe8762) | `9d7d77b640c1cc619627bdb7d819d46b88fe8762`，默认 LED 色序改为 RGB |
| [Pico SDK](https://github.com/raspberrypi/pico-sdk/tree/2.3.1) | 2.3.1，解包路径为 `sdk231/` |
| TinyUSB | `86ad6e56c1700e85f1c5678607a762cfe3aa2f47` |
| 其他依赖 | Mbed TLS 3.6.8、TinyCBOR 0.6.1、mlkem-native 和 mldsa-native 2.1.0 |

快照不包含 Pico SDK 的示例密钥目录及 Mbed TLS 测试目录。板级配置独立维护。V1 构建还会应用 [board.patch](../prod1/board.patch) 和安全策略代码。

只查看展开后的源码时，从仓库根目录执行 `bash tools/prepare.sh /tmp/pico-source`。该目录须事先不存在。这一步不需要签名凭据。
