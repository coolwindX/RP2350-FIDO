# Pico FIDO V1

- Upgrade 已在封页后的 SL01 实板上通过升级和原 Passkey 登录验证，详见[项目状态](../../README.md)。保留 Upgrade 和 Recovery 两个目录，使用 v1_check.py 只读核验。
- Recovery 已离线验签，尚未实板验证。它不能回退 OTP。
- [Factory](FACTORY.md) 只用于另一块全新同型号板。它可能自动永久写入 OTP，请与日常升级包分开保管。factory_check.py 仅作只读检查。

三种镜像的安全版本均为 1。参阅[构建与角色说明](../../prod1/README.md)。
