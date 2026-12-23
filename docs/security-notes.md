# Security notes

Point-in-time notes (2026-12-23) on the firmware toolchain's known
vulnerabilities, **derived** from Espressif's own advisories — not an
exhaustive or applicability-verified audit.

## Toolchain of firmware 0.1.1

From the image header (`esptool image-info`): ESP32-S3 application built with
the ESP32 Arduino core (`arduino-lib-builder`, core commit `dd8478c`) on
**ESP-IDF v5.5.2**, BLE via the **NimBLE** host. Not encrypted, no secure
boot in evidence.

## Known CVEs for ESP-IDF v5.5.2 on ESP32-S3

Authoritative source: Espressif's version-pinned page
[esp-idf v5.5.2 / esp32s3 / vulnerabilities](https://docs.espressif.com/projects/esp-idf/en/v5.5.2/esp32s3/security/vulnerabilities.html).

- **19** named CVE entries on that page (**29** if the 10 CVEs bundled under
  the Bluetooth advisory CVE-2021-28139 are counted individually).
- **4** are marked not applicable to Espressif/ESP-IDF: CVE-2024-30949
  (Newlib), CVE-2021-32020 and CVE-2021-43997 (FreeRTOS), CVE-2021-3420
  (BadAlloc).
- That leaves **~15** marked applicable. One of them, **CVE-2023-35818**
  (EMFI secure-boot/flash-encryption bypass), is scoped to the classic ESP32
  rev 3.0/3.1, not the S3 — so realistically **~14** for this chip.

Topics covered: Wi-Fi (FragAttacks, PEAP, ESP-NOW, ESPTouch AES-IV), Bluetooth
(BLUFFS CVE-2023-24023, Mesh CVE-2022-24893, the 2020 BT bundle), lwIP
buffer overflows, bootloader anti-rollback TOCTOU (CVE-2024-28183), BadAlloc.
The page gives no "fixed in" versions, so it does not by itself confirm which
are already patched at exactly 5.5.2.

## Not on that page but relevant

- **ESP32-S3 hardware, no CVE:** [AR2026-005](https://documentation.espressif.com/AR2026-005_Security_Advisory_Concerning_AES_Key_Recovery_Using_Voltage_Fault_Injection_on%20ESP32-S3_EN.html)
  — AES-128 key recovery via voltage fault injection + DFA. In hardware, not
  fixable in firmware. Requires physical access.
- **Disclosed after v5.5.2 was tagged** (tracked on later IDF pages, would
  affect a v5.5.2 build until updated): e.g. [CVE-2025-68473](https://nvd.nist.gov/vuln/detail/cve-2025-68473)
  and CVE-2026-81508 — but both are in **Bluedroid**, and this firmware uses
  **NimBLE**, so they most likely do not apply.
- **CVE-2025-27840** (undocumented ESP32 HCI commands,
  [AR2025-004](https://documentation.espressif.com/AR2025-004_Security_Advisory_Follow-Up_Updates_and_Fixes_Regarding_ESP32_Undocumented_Bluetooth_Commands_en.pdf))
  — scoped to the classic ESP32 BT controller; applicability to the S3 is
  unclear.

## Derived figure

About **14–15 CVEs** that Espressif officially lists as applicable to
ESP-IDF 5.5.2 + ESP32-S3, **plus one unpatched hardware weakness without a
CVE** (AES fault injection). Expanding the Bluetooth bundle to its individual
CVEs raises the count to roughly **24**.

## Caveats

- This is a derived count, not a verified applicability matrix. Each GHSA/AR
  advisory would need checking against the code this firmware actually runs.
- NimBLE (not Bluedroid) and the device's actual feature set (BLE, Wi-Fi
  SoftAP, HTTP, TLS to the relay) narrow the practically relevant set.
- Device-reachable risk is dominated by the protocol-level issue, not these
  library CVEs: the dongle accepts BLE input with no pairing or authentication
  (see `ble-protocol.md`).
