# RP2350-FIDO

**English** · [简体中文](README.zh-CN.md)

Turn an RP2350 USB-A board into a hardware security key. Based on [Pico FIDO 8.4](https://github.com/polhenarejos/pico-fido), this firmware lets you register passkeys, sign in over USB and confirm requests with the onboard BOOT button.

[Downloads](https://github.com/coolwindX/RP2350-FIDO/releases/latest) · [Board and pinout](board/README.md) · [Build and signing](prod1/README.md)

> [!CAUTION]
> **Flashing Factory permanently binds the board to the project's firmware signing key.**
>
> On first boot, Factory automatically writes one-time programmable memory (OTP) **without asking for confirmation**. It stores the project's public key digest in BOOTKEY0 and permanently disables the other three key slots. Future firmware and partition tables must be signed with the matching private key. The project does not distribute that key.
>
> **Do not flash the prebuilt image if you need to sign your own updates.** BOOTSEL remains available, but erasing Flash or resetting FIDO cannot undo this policy. If the signing key is lost, no new firmware can be signed for the board.

## Features

- **Passkeys and security keys** — Use FIDO2/WebAuthn over USB HID. Store and manage discoverable credentials, set a FIDO PIN and confirm requests with BOOT. Legacy U2F is available when the user verification policy allows it.
- **One-time passwords** — Use HOTP and TOTP with a compatible OATH client over USB CCID.
- **Device keys** — Each board generates its own device keys and stores them in a protected OTP page.
- **Secure Boot** — The boot ROM verifies signatures on both the application and the partition table. Rollback protection sets the minimum security version to 1.

### Passkey signing algorithms

Firmware **v8.4.4** advertises the following credential algorithms by default through CTAP `authenticatorGetInfo`. The COSE IDs identify the algorithms a site can request when creating a passkey.

| Algorithm | Signature scheme | COSE ID |
|---|---|---:|
| ES256 | ECDSA · NIST P-256 · SHA-256 | `-7` |
| ES384 | ECDSA · NIST P-384 · SHA-384 | `-35` |
| ES512 | ECDSA · NIST P-521 · SHA-512 | `-36` |
| ES256K | ECDSA · secp256k1 · SHA-256 | `-47` |
| ESB256 | ECDSA · brainpoolP256r1 · SHA-256 | `-265` |
| ESB384 | ECDSA · brainpoolP384r1 · SHA-384 | `-267` |
| ESB512 | ECDSA · brainpoolP512r1 · SHA-512 | `-268` |
| ML-DSA-44 | Post-quantum · NIST category 2 | `-48` |
| ML-DSA-65 | Post-quantum · NIST category 3 | `-49` |
| ML-DSA-87 | Post-quantum · NIST category 5 | `-50` |

Registration also accepts **ESP256** (`-9`), **ESP384** (`-51`) and **ESP512** (`-52`) when explicitly requested for P-256, P-384 and P-521 respectively. These IDs are absent from the advertised list. This build does not support RSA or EdDSA (Ed25519 or Ed448) for passkeys.

**For broad compatibility, choose ES256.** Device settings can restrict the list, and the browser and site must also support the selected algorithm. These choices apply to passkeys only. The firmware signing key remains fixed.

## Required hardware

| Component | Specification |
|---|---|
| Board | RP2350 USB-A, RP2350A stepping A4, QFN60, 30 GPIOs |
| Flash | 16 MiB external QSPI, JEDEC capacity code `0x18` |
| Status LED | GPIO22, WS2812-compatible, RGB order, 800 kHz |
| Buttons | BOOT for confirmation and BOOTSEL, RST for reset |

## RGB status LED

The onboard LED on GPIO22 uses these default patterns. Timings are approximate.

| Pattern | Meaning | What to do |
|---|---|---|
| 🔴 Red, once per second | USB interface not yet active | Wait for the host to detect the key. |
| 🔵 Blue, once every 3 seconds | Interface suspended or idle | This can appear briefly on connection. Wait for a request. |
| 🟢 Green, once per second | Interface active and ready | Start registration or sign in. |
| 🟢 Green, rapid flashing (10 times per second) | Processing a smart-card command | Keep the key plugged in. |
| 🟡 Yellow, repeating about every 1.1 seconds | Waiting for physical confirmation | If you initiated the request, press and release **BOOT**. |
| 🟢 Three short green flashes | A passkey request completed without a button press | Check the result in your browser. |

A brief color change during startup or reset can be normal. The LED alone cannot confirm that Secure Boot is enabled.

## Set up a new board on Windows

> [!WARNING]
> **Use only an unused, matching test board.** Factory provisioning has not yet been tested on a physical board. It permanently disables debugging and RISC-V boot, restricts BOOTSEL writes to OTP pages 1 and 2, and sets glitch detection to maximum sensitivity. Power loss during setup can leave the board unusable. Never use Factory on a device that already holds credentials.

### 1. Check the download

Download **`PicoFIDO-Factory-V1.zip`** and `SHA256SUMS` from the [same release](https://github.com/coolwindX/RP2350-FIDO/releases/latest). Compare the following result with the Factory entry in `SHA256SUMS` before extracting the ZIP.

```powershell
Get-FileHash .\PicoFIDO-Factory-V1.zip -Algorithm SHA256
```

Install Python 3.9 or later. Place [picotool 2.3.1](https://github.com/raspberrypi/picotool/releases/tag/2.3.1) and its DLLs next to `factory_check.py`. Open PowerShell in that folder. With the board disconnected, verify the image and both signatures.

```powershell
py -3 .\factory_check.py file
```

### 2. Check the board

Hold **BOOT** while plugging in the board. Release it when the `RP2350` drive appears. Connect only one board.

```powershell
py -3 .\factory_check.py before
```

This read-only check covers the board type, Flash capacity and selected OTP settings. The firmware also requires blank device-key storage and erased Binding and Data partitions. Preinstalled software can leave data there, even on a new board.

### 3. Install Factory once

Proceed only if both checks pass and you accept the permanent signing policy. Copy the single `.uf2` from the `Factory` folder to the `RP2350` drive **once**. Keep power connected through all automatic restarts.

Once the host recognizes the security key, unplug it and reconnect it normally. Enter BOOTSEL again and check the installed firmware and security settings.

```powershell
py -3 .\factory_check.py after
```

**Stop if any check fails or the device does not appear.** Save the error message. Do not reflash, erase the board or write OTP manually.

## Register your first passkey

1. Reconnect without holding BOOT. The LED blinks green when the host recognizes the key.
2. On a WebAuthn site, add a passkey and choose **USB security key**. Set or enter your FIDO PIN when prompted.
3. When asked to touch the key, press and release **BOOT**. Sign out and sign back in with the new passkey. Keep another way to access the account.

## Use PicoManager

[PicoManager](https://github.com/coolwindX/PicoManager) is a native Windows app for managing passkeys and OATH accounts on a PICO FIDO USB security key. 

## Maintenance and license

Keep the original ZIP and its matching check script. A new signature can change the file hash even when the firmware version stays the same. See the [maintenance guide](docs/upgrade.md) before updating an existing device.

The firmware follows the [GNU AGPL v3](LICENSE) license of Pico FIDO and [Pico Keys SDK](https://github.com/polhenarejos/pico-keys-sdk). The [Pico SDK](https://github.com/raspberrypi/pico-sdk) and other dependencies retain their respective licenses.
