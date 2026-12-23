# Custom firmware feasibility and recovery

Notes on replacing the DexoPad firmware with your own and getting back to the
vendor firmware. **Untested plan, not a walkthrough.** Nothing here has been
run on hardware; it is derived from the image analysis in `ble-protocol.md`.

## Why it looks feasible

- The dongle is a plain **ESP32-S3 with 4 MB flash**, built with the Arduino
  core on ESP-IDF 5.5.2 (see `ble-protocol.md`). Own firmware is buildable
  with the Arduino TinyUSB HID stack plus NimBLE; the BLE protocol would have
  to be re-implemented from the notes here.
- The 0.1.1 image is **not encrypted** and shows `Secure version: 0`, which
  strongly suggests **Secure Boot and Flash Encryption are disabled** — then
  flashing needs no signing. This is an indication, not proof (see below).
- The vendor firmware 0.1.1 app image is already archived locally (md5
  `26df6ed9932896b523fc645775cf4ec0`), but it is **only the app partition**,
  not a full flash image.

## The recovery path (do this first)

The reliable way back is a full, bit-exact flash backup taken **before** any
change, because the flash also holds the bootloader, partition table and the
NVS partition with per-device data (chip id, RF calibration):

```
esptool read_flash 0 0x400000 dexopad-stock-backup.bin   # full 4 MB dump
# ... flash and test your own firmware ...
esptool write_flash 0 dexopad-stock-backup.bin           # restore stock
```

As long as you do **not** burn the Secure Boot / Flash Encryption eFuses and
do **not** erase NVS, this is fully reversible. A secondary route is the
vendor OTA (reflash the stock app), but it only works if the device still
boots OTA-capable firmware, so it is less dependable than the dump.

## Preconditions and open risks

1. **Serial / download-mode access (the real bottleneck).** The ESP32-S3
   enters its ROM bootloader (USB-Serial-JTAG) with GPIO0 held low at reset.
   The dongle has no buttons, so this means **opening the case** and finding
   test pads for GPIO0, EN/reset and USB, then clipping or soldering to them.
2. **Only one test unit.** The second dongle stays sealed; opening the working
   one is the main physical risk.
3. **eFuse state is unconfirmed.** Whether Secure Boot / Flash Encryption are
   actually off can only be confirmed with `espefuse.py summary`, which needs
   the serial access from step 1. If Flash Encryption were on, a plain
   `write_flash` restore would not work as-is.
4. **GPIO map unknown.** A custom firmware needs the pin assignments (USB D+/D-,
   the `statusLed`, any straps). These would have to be probed or recovered
   from the Arduino board variant.

## Verdict

Technically practical and reversible **once** serial access exists and a full
`read_flash` backup has been taken. The hard part is mechanical (open the
case, find the pads), not software. Until someone opens the device and runs
`espefuse.py summary`, the eFuse assumptions above remain unverified.
