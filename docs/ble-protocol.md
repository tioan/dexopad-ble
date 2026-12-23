# DexoPad BLE protocol (reverse-engineered)

The DexoPad is a USB-C dongle (Espressif ESP32-S3, USB id `303a:839b`,
vendor "PalmBlock Technology Co., Ltd", product "DexoPad") that presents
itself to a host as a standard USB HID keyboard and mouse. A phone or a
desktop app connects to it over Bluetooth Low Energy and tells it what to
inject as HID reports. The firmware and apps are closed source.

This document was derived by reading the official macOS desktop app
(Electron, version 1.1.0, `com.electron.dexopad`), whose BLE logic ships as
readable JavaScript, and confirmed against one device running firmware
`0.1.0` (`PRODUCT_GEN:v1`, `PRODUCT_TYPE:1`). No vendor code is reproduced
here; only the wire protocol is described.

## Transport

The dongle advertises one GATT service with one characteristic used for both
writes (commands, write-without-response) and notifications (replies). Two
UUID sets exist; the app offers a "legacy UUID" toggle for older firmware.

| | Service | Characteristic |
|---|---|---|
| Current | `4e5be199-71bb-45c2-9116-2bf878d5bda6` | `3045ce65-fc1e-4b85-aa21-0b90d0a5a776` |
| Legacy | `12345678-1234-1234-1234-1234567890ab` | `abcd1234-5678-5678-5678-abcdefabcdef` |

All payloads are plain ASCII text. Writes larger than `MTU - 3` bytes are
sent as a long write; the app caps a single-packet write accordingly.

### Advertisement and device id

The advertisement carries the service UUID and manufacturer data under
company id `0xFFFF`. The first 6 bytes of that manufacturer data, hex-encoded
and upper-cased, are the raw chip id. The device id the app shows the user is
`SHA-256(rawChipId_hex).hexdigest()[:16].upper()`.

(Observed: raw chip id `84C7BB419C08` → shown id `E7382C7E50A78A10`.)

### Session startup

1. Connect, subscribe to notifications on the characteristic.
2. Write `V:0001`. The reply starts with `V:0001:` followed by a
   comma-separated list, e.g.
   `VERSION:0.1.0,CHIP_ID:84C7BB419C08,PRODUCT_GEN:v1,PRODUCT_TYPE:1`.
   A missing reply means the link is not usable; the app retries once.
3. The dongle periodically sends `PING:<token>`; reply `PONG:<token>`.
   The app tears the link down if no PING arrives for 15 s.

### Request/response framing

Query-style commands take a 4-hex-digit sequence id:
`CMD:<ID>[:DATA]`. The reply echoes `CMD:<ID>:<data>`. Fire-and-forget
commands (mouse, keyboard) carry no id and get no reply.

## Commands

### Mouse (no reply)

| Command | Meaning |
|---|---|
| `M,dx,dy` | relative move; each axis clamped to ±127; app throttles to ~16 ms |
| `D,<L\|M\|R>` | button down (left / middle / right) |
| `U,<L\|M\|R>` | button up |
| `S,x,y` | scroll (wheel), signed |

### Keyboard (no reply)

Key names are upper-case tokens: letters `A`–`Z`, digits `0`–`9`,
`CTRL SHIFT ALT WIN ESC ENTER TAB SPACE BACKSPACE DEL CAPSLOCK`,
arrows `UP DOWN LEFT RIGHT`, `HOME END PAGEUP PAGEDOWN INSERT PRTSCR
SCRLOCK PAUSE NUMLOCK`, function keys `F1`–`F12`, and the literal symbol
keys `- = [ ] \ ; ' , . / ` + *`.

| Command | Meaning |
|---|---|
| `K,<combo>` | press and release a combo, e.g. `K,CTRL+C`, `K,F5` |
| `KD,<key>` | hold key down, e.g. `KD,SHIFT` |
| `KU,<key>` | release key |

### Text input

`U,<mode>,<hex>,<hex>,...` types text. Each code point is a 4-hex-digit
upper-case value (UTF-16 code unit). `mode` is `ASCII`, `WIN`, `MAC` or
`LINUX` and selects how the firmware maps non-ASCII code points for the
target OS; code points ≤ 0x7F always use `ASCII`. The app sends at most 6
code points per packet, e.g. `U,ASCII,0064,0065,0078,006F,0074,0065` for
`dexote`. Example confirmed on device: typing `dexotest` produced `dexotest`
on the host (an autocorrecting text field changed it, which is host-side).

| Command | Meaning |
|---|---|
| `U,<mode>,<hex>...` | type up to 6 code points |
| `Q` | query the firmware's input queue length (reply: a number) |
| `C` | cancel / clear the pending text buffer |

Flow control: the app queries `Q` and waits until fewer than 8 items are
pending before sending the next text packet (polls up to ~100× with 100 ms
gaps).

### LEDs, name, layout

| Command | Reply / effect |
|---|---|
| `LED` | pushes `LED,CAPS:0,NUM:0,SCROLL:0` as a notification |
| `NAMEGET` | current device name, Base64 |
| `NAMESET` + `:<base64>` | set device name (max 32 bytes) |
| `KBLGET` | `CUR:de_DE,LIST:en_US\|de_DE\|fr_FR\|...` (the HID layout the dongle emulates) |
| `KBLSET:<layout>` | set emulated layout; **reboots the device** |

Known layouts: `en_US de_DE fr_FR fr_CH es_ES it_IT pt_PT pt_BR sv_SE
da_DK hu_HU`.

### Wi-Fi (for the vendor cloud relay)

| Command | Reply / effect |
|---|---|
| `WIFIGET` | `HASPW:0,CONN:0,SSID:<name>` (has-password / connected flags, then SSID) |
| `WIFISET:<b64 ssid>,<b64 password>` | store 2.4 GHz credentials; **reboots** |
| `WIFICLR` | clear stored Wi-Fi; **reboots** |

### Infrared (model-dependent, not verified)

The app also exposes `IR_REC_START`, `IR_REC_STOP`, `IR_GET_DATA`,
`IR_GET_MORE:<offset>`, `IR_SEND:<freq>,<pulses...>`,
`IR_SEND_START:<freq>,<count>`, `IR_SEND_DATA:<pulses...>`, `IR_SEND_EXEC`.
Whether a given dongle has IR hardware is unknown.

### Firmware update — handle with care

`TEST` makes the dongle **reboot into firmware-update mode**; the reply
contains `REBOOT:OK`. It then raises a Wi-Fi AP at `192.168.4.1` and takes a
multipart POST to `http://192.168.4.1/update`. Do not send `TEST` unless you
intend to update firmware.

## Vendor cloud relay (Wi-Fi remote control)

Not needed for local use. The desktop app reaches a dongle over the internet
through `wss://dexopad-relay.fly.dev` after signing in (Firebase/Google/Apple
auth, device bound via `https://www.dexopad.com/api/devices/bind`). Relay
frames wrap the same commands: `HELLO:user:<token>`, `CMD:<cmd>:<id>`,
`CONTROL:<chipId>`, `RELEASE:<chipId>`, replies as `RESP:<chipId>:<data>`.

## Firmware versions and updates

There is **no public changelog**. The app's update check is
`GET https://www.dexopad.com/api/firmware/latest?chip_id=<id>&app_version=<v>&dev=<bool>&product_type=<n>`
with header `X-Desktop-Secret: <secret embedded in the desktop app>`
(and optionally `X-Firebase-AppCheck`). It returns only metadata, no notes:

```json
{"version":"0.1.1","product_type":1,
 "url":"https://hid-ota-firmware.s3.us-east-2.amazonaws.com/firmware/firmware_pt0x000001_0.1.1.bin",
 "size":1413584,"md5":"26df6ed9932896b523fc645775cf4ec0",
 "released_at":"2026-11-15T14:40:41Z",
 "download_url":"<same S3 url, presigned, valid 1 h>"}
```

Observations (checked 2026-12-23):
- Latest firmware for `product_type:1` is **0.1.1**, released 2026-11-15.
  The test device shipped on **0.1.0**, i.e. one release behind.
- The `dev=true` channel returns the same 0.1.1; no separate beta exists.
- The endpoint returns only the latest version; it does not enumerate older
  ones. It answers with a dummy `chip_id`, so the latest-version query does
  not depend on a specific device.
- Firmware object naming: `firmware/firmware_pt0x<6-hex product type>_<ver>.bin`.
- The S3 bucket `hid-ota-firmware` denies anonymous `ListBucket` and serves
  firmware only through presigned URLs minted by the API. The product site
  publishes no version history.

## Firmware image analysis (0.1.1)

The 0.1.1 image is not encrypted and parses cleanly with `esptool image-info`.

- ESP32-S3 application image, 6 segments, checksum and validation hash valid.
- Built with the Arduino core (`arduino-lib-builder`, core commit `dd8478c`)
  on ESP-IDF `v5.5.2`, compiled 2026-01-16. BLE uses the NimBLE host.
- Not a full flash dump, so it contains no SPIFFS/LittleFS partition; only
  the app's `DROM` rodata yields readable strings.
- The two current BLE UUIDs are embedded verbatim; the service advertises as
  `DexoPad` / `BOOT_KBD`.
- The relay client pins the ISRG Root X1 CA and refuses plain `ws://` in
  production (`wss://dexopad-relay.fly.dev` only).

### Commands present in firmware but unused by the desktop app

Found as rodata tokens; semantics inferred from naming and not all verified:

| Token | Likely meaning |
|---|---|
| `KCLR` | release/clear all held keys (the app does send this on the relay path) |
| `KRD,<n>` / `KRU,<n>` | key raw down/up, probably by HID usage code rather than by name |
| `MCD,<n>` / `MCU,<n>` | mouse "click" down/up variant |
| `AM,1` / `AM,0` | **verified**: enable/disable auto-move ("hardware anti-sleep"); the device echoes `AM,1` / `AM,0` over direct BLE |
| `WIFICFG` (bare word) | **verified**: read-only query; reply `WIFICFG:OK,SSID:<softAP ssid>`, e.g. `WIFICFG:OK,SSID:DexoPad_Studio_E7382C7E`. The write form `WIFICFG:<...>` sets config and can answer `ERROR,INVALID_PARAMS`; the rodata also holds `STA:`, `RSSI:` and auth-mode tokens (`WPA2_WPA3_PSK`, `OWE`, `EAP`, ...) that likely appear when connected |
| `DS:` (reply `RESP:DS:`) | unknown |

Verified on a device running firmware 0.1.0 on 2026-12-23: `AM,1`/`AM,0`
toggle and echo, and the bare `WIFICFG` query returns the SoftAP SSID.
| `OTA_LAST`/`OTA_RST`/`OTA_SEQ`/`OTA_CLIENT` | OTA bookkeeping fields |

No `IR_*` strings are present, so this product variant has no infrared.

### Firmware-update / config mode (SoftAP)

In update mode the dongle raises a Wi-Fi SoftAP and serves a config site
("DexoPad Wi-Fi Setup") at `http://192.168.4.1` / `http://dexopad.local`
with endpoints `/status`, `/save`, `/reset`, `/icon.svg` and a multipart
`POST /update`. The SoftAP SSID is `DexoPad_Studio_<first 8 hex of the device
id>` (confirmed by `WIFICFG`, e.g. `DexoPad_Studio_E7382C7E`); the image
embeds the base name `DexoPad_Studio` and a hard-coded AP password string
`dxp-ap-2026a-Qv7mNs4KpZr8Xw3TbHyLd6Fg` (same on every device of this type),
plus hard-coded DNS servers `114.114.114.114`, `8.8.8.8`, `1.1.1.1`.

## Security note

In the desktop app, connecting over BLE requires no pairing, PIN or key, and
the dongle accepted keyboard and mouse commands from an unpaired client in
testing. Anyone within Bluetooth range who speaks this protocol can therefore
inject input on the host the dongle is plugged into while it is unlocked.
Unplug the dongle when not in use.

## Legal

The vendor's terms of service prohibit reverse engineering "except where
applicable law expressly permits it". In Germany, § 69e UrhG permits
decompilation for interoperability under conditions. Check this before
publishing anything, and keep vendor code out of any derived work.
