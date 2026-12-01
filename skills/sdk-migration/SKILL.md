---
name: sdk-migration
description: Move a project onto Dynamsoft from ZXing, ML Kit, Scandit or an older DBR version. Covers API mapping for barcode readers, the ready-to-use to core API upgrade, DBR v9 to v11 renames, Capture Vision major versions, and the licence change that comes with the switch.
---

# Migrating to Dynamsoft

Use this skill when the user is not starting fresh: they already scan with something else, or they
have an aging Dynamsoft integration and want the current API.

Read `references/migration.md` for the full mapping tables and the per-library notes.

## Identify the source, then map

| Source | Migration shape |
| --- | --- |
| ZXing / zxing-js | Decode-and-return becomes `CaptureVisionRouter.capture()`; symbology hints become template settings |
| ML Kit (Android) | `BarcodeScanning` processor becomes `CaptureVisionRouter` + `CameraEnhancer` |
| Scandit | `BarcodeCapture`/`SparkScan` becomes `CaptureVisionRouter` + `CameraView`; licensing moves from Scandit account to a Dynamsoft key |
| DBR v9 and earlier | class and method renames around the Capture Vision router |
| DCV 2.x | preset template strings and result item types changed |
| RTU wrappers (`BarcodeScanner`, `BarcodeReader`) | move to the core API for control |

## The three change patterns

1. **Decode API** — most third-party libraries take an image and return a list of strings. The
   Dynamsoft equivalent returns typed result items with text, format, and corner coordinates. Map the
   call once, then the rest of the app keeps working.
2. **Camera ownership** — third-party libraries often own the camera. With Capture Vision you create
   `CameraView` and `CameraEnhancer` yourself, which is why migration is mostly a wiring change in the
   view layer, not in the business logic.
3. **Licensing** — every Dynamsoft SDK needs a key at startup. Add it once, from configuration; see
   the license section below.

## DBR v9 → v11 renames

| v9 | v11 |
| --- | --- |
| `BarcodeReader.initLicense(key)` | `LicenseManager.initLicense(key)` |
| `BarcodeReader.decode(image)` | `CaptureVisionRouter.capture(image, template)` |
| `reader.getRuntimeSettings()` / `updateRuntimeSettings()` | template JSON via `initSettings` or a template file |
| `results[i].BarcodeText` | `BarcodeResultItem.get_text()` / `.text` |

For versions older than v9, check the API reference for the installed version before naming a
legacy method.

## RTU → core API

If the project uses `BarcodeScanner.createInstance()` or `BarcodeReader.createInstance()`:

1. Replace the instance with `CaptureVisionRouter.createInstance()`.
2. Create `CameraView` and `CameraEnhancer` explicitly — the wrapper was hiding them.
3. Register `addResultReceiver({ onDecodedBarcodesReceived })`.
4. Start with a template string (`"ReadBarcodes_Default"`).
5. Delete the wrapper's UI hooks; the core API does not render a preset UI.

The decode behaviour is preserved; what changes is who owns the pipeline.

## Licence

A project moving from Scandit needs a Dynamsoft licence covering its target product and runtime.
Use the application's existing configuration interface for SDK initialization. To run the migrated
app with a trial, the `dynamsoft-sdk` skill's MCP launcher takes the replacement product
(`dbr` or `dcv`) and the app's runtime edition. It supplies the setting to the build or application process.

## Migration checklist

1. Inventory every call site of the old SDK (search the package name, not the class names).
2. Replace the decode call and keep the old result shape behind an adapter so the rest of the app
   does not change in the same commit.
3. Move camera ownership out of the old library; add the view/enhancer pair.
4. Add the Dynamsoft license init at startup.
5. Delete the old dependency and its permissions/plist entries.
6. Re-run the app's own scanning tests; compare decode results on the same fixtures before and after.

## Pitfalls

- **Half-migrations** — leaving the old library installed alongside the new one doubles camera
  contention and confuses bundle size analysis.
- **Symbology drift** — ZXing and ML Kit enable a different default set. If only some codes stop
  decoding, set the formats explicitly in the template rather than assuming a regression.
- **Permissions** — the old library's manifest/plist entries usually stay behind; remove them, and
  confirm the new camera permission is declared.
- **Licence timing** — initialising the SDK after the first capture call produces confusing failures.

## Verify the target API

Use the project's installed SDK types and the bundled [migration reference](references/migration.md)
to write the adapter. Check unresolved APIs against the Dynamsoft guide for the target edition
and version:

- [Web (JavaScript/TypeScript)](https://www.dynamsoft.com/capture-vision/docs/web/programming/javascript/)
- [Android v9 to v11](https://www.dynamsoft.com/barcode-reader/docs/mobile/programming/android/migrate-from-9x/)
- [iOS v9 to v11](https://www.dynamsoft.com/barcode-reader/docs/mobile/programming/objectivec-swift/migrate-from-9x/)
- [Python v9 to v11](https://www.dynamsoft.com/barcode-reader/docs/server/programming/python/migrate-from-9x/index.html)
- [Other platforms and editions](https://www.dynamsoft.com/capture-vision/docs/core/)

Compile the adapter against the installed SDK and run the project's scanning tests on its fixtures.
