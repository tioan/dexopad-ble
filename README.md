# dexopad-ble

Independent, interoperability-oriented notes on the **DexoPad** USB dongle:
how its companion app drives the dongle over Bluetooth Low Energy, so the
device can be used without the vendor's closed-source apps and cloud relay.

The DexoPad is a USB-C dongle (Espressif ESP32-S3, USB id `303a:839b`,
vendor "PalmBlock Technology Co., Ltd") that appears to a host as a standard
USB HID keyboard and mouse. A phone or desktop app connects over BLE and
tells it what to inject.

## Contents

- [`docs/ble-protocol.md`](docs/ble-protocol.md) — the reverse-engineered BLE
  GATT protocol: UUIDs, framing, and every command, confirmed against a real
  device running firmware 0.1.0.
- [`docs/security-notes.md`](docs/security-notes.md) — derived count of known
  CVEs for the firmware toolchain (ESP-IDF 5.5.2 / ESP32-S3 / NimBLE).
- [`docs/custom-firmware.md`](docs/custom-firmware.md) — feasibility of custom
  firmware and the full-flash-dump recovery path back to the vendor image.
- [`probe/dexopad_probe.py`](probe/dexopad_probe.py) — a small read-first
  Python/Bleak tool: `scan`, `info` (sends nothing to the host), `demo`
  (moves the mouse and types one word), `amwifi` (reads WIFICFG, toggles
  auto-move).
- `firmware/` — local only, git-ignored. Vendor firmware binaries are **not**
  redistributed here; see `firmware/NOTES.md` for version metadata.

## Running the probe

Needs Python with [Bleak](https://github.com/hbldh/bleak). On macOS the
process needs Bluetooth permission, so run it from a terminal app that has
it (not from a sandboxed helper):

```
python3 probe/dexopad_probe.py info
```

Close the official DexoPad apps first so they do not hold the BLE link.

## How this was produced

The protocol was read from the official macOS desktop app (Electron 1.1.0),
whose BLE logic ships as readable JavaScript, and verified against hardware.
**No vendor source code or firmware is reproduced in this repository** — only
the observable wire protocol is described.

## Legal

The vendor's terms of service restrict reverse engineering "except where
applicable law expressly permits it". In Germany, § 69e UrhG permits
decompilation for interoperability under specific conditions. Review this
before publishing or distributing anything derived from the vendor's
software, and keep vendor code and firmware out of the repository.
