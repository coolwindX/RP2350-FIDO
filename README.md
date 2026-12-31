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

## Required hardware

| Component | Specification |
|---|---|
| Board | RP2350 USB-A, RP2350A stepping A4, QFN60, 30 GPIOs |
| Flash | 16 MiB external QSPI, JEDEC capacity code `0x18` |
| Status LED | GPIO22, WS2812-compatible, RGB order, 800 kHz |
| Buttons | BOOT for confirmation and BOOTSEL, RST for reset |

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
