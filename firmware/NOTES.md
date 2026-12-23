# Firmware notes

Vendor firmware binaries are **not** committed (see `../.gitignore`). This
file records metadata only.

## Update endpoint

`GET https://www.dexopad.com/api/firmware/latest?chip_id=<id>&app_version=<v>&dev=<bool>&product_type=<n>`
with header `X-Desktop-Secret: <secret embedded in the desktop app>`.
Returns only `version`, `url`, `size`, `md5`, `released_at`, `download_url`
(a presigned S3 URL, valid ~1 h). No changelog or release-notes field exists.
The query answers with a dummy `chip_id`, so the latest-version lookup does
not require a real device identifier.

## Known versions (product_type 1)

| Version | Released | Size (B) | MD5 | Source |
|---|---|---|---|---|
| 0.1.0 | — | — | — | shipped on the test device; not downloadable |
| 0.1.1 | 2026-11-15 | 1413584 | `26df6ed9932896b523fc645775cf4ec0` | `/api/firmware/latest` (latest, stable and dev) |

Image format: ESP32 application image (first byte `0xE9`).

A 0.1.0 → 0.1.1 diff is not possible: the API serves only the latest
version, the S3 bucket denies anonymous access to older objects, and the
BLE protocol has no firmware-read command (OTA only uploads).
