# Integration examples from yushulx projects

These snippets assume the application has initialized the SDK with its configured license.
The links give readers the full applications and the source revisions behind the examples.

## Web camera mode switching

The [multi-mode browser scanner](https://github.com/yushulx/javascript-barcode-qr-code-scanner/tree/2ef3934cd3c24b059e0c114b1badb90772dda903/examples/barcode_mrz_document)
uses one router for barcode, MRZ, and document capture. It limits acquisition to a horizontal band
in MRZ mode and restores the full frame in other modes. In Capture Vision JS 3.6.5000, barcode and
document modes use presets. MRZ mode loads the application's local settings object defining
`ReadMRZ` (called `full.json` in the upstream app). Initialize the MRZ models and parser specs
required by that template during the application's SDK setup.

After opening the camera and connecting it with `router.setInput(enhancer)`, start the initial
mode with `startScanMode`. When the user selects another mode, call `router.stopCapturing()`
before starting it. Await each `startScanMode` call before handling the next selection.

```js
const templateByMode = new Map([
  ["barcode", "ReadBarcodes_Default"],
  ["mrz", "ReadMRZ"],
  ["document", "DetectDocumentBoundaries_Default"],
]);

async function startScanMode(router, enhancer, mode, mrzSettings) {
  const template = templateByMode.get(mode);
  if (template === undefined) throw new RangeError("Unknown scan mode");

  const useMrz = mode === "mrz";
  if (useMrz && (!mrzSettings || typeof mrzSettings !== "object")) {
    throw new TypeError("MRZ mode requires a local settings object");
  }
  const settings = useMrz
    ? await router.initSettings(mrzSettings)
    : await router.resetSettings();
  if (settings.errorCode !== 0) {
    throw new Error(`Could not load capture settings (SDK code ${settings.errorCode})`);
  }
  if (!(await router.checkTemplateNameValidity(template))) {
    throw new Error(`Capture settings do not define ${template}`);
  }

  const region = useMrz
    ? { x: 10, y: 30, width: 80, height: 40, isMeasuredInPercentage: true }
    : undefined;
  enhancer.setScanRegion(region);
  await router.startCapturing(template);
}
```

Use the full frame for document boundaries so all four corners can fit. Choose
`DetectAndNormalizeDocument_Default` when the app needs a deskewed image in the same pass.

## Python MRZ with document deskewing

The [multi-mode Python scanner](https://github.com/yushulx/python-barcode-qrcode-sdk/tree/f47c0273c86be334adf06731eca33a6352f9843c/examples/official/dcv)
tries MRZ recognition on the original image and retries on deskewed documents if necessary.
This single-image version uses Capture Vision Python 3.6.5000. Pass a licensed
`CaptureVisionRouter` and the image path.

```python
from dynamsoft_capture_vision_bundle import EnumErrorCode


def capture_mrz_with_deskew(router, image_path):
    def capture(image, template):
        result = router.capture(image, template)
        code = result.get_error_code()
        if code != EnumErrorCode.EC_OK:
            raise RuntimeError(f"Capture failed with SDK code {code}")
        return result

    def has_parsed_mrz(result):
        parsed = result.get_parsed_result()
        return bool(parsed and parsed.get_items())

    mrz_template = "ReadPassportAndId"
    original = capture(image_path, mrz_template)
    if has_parsed_mrz(original):
        return original, None

    document = capture(image_path, "DetectAndNormalizeDocument_Default")
    processed = document.get_processed_document_result()
    if processed:
        for deskewed in processed.get_deskewed_image_result_items():
            image = deskewed.get_image_data()
            retry = capture(image, mrz_template)
            if has_parsed_mrz(retry):
                return retry, image
    return original, None
```

When the second return value is present, use that deskewed image for result overlays. The retry's
coordinates are relative to it. For a PDF or multi-page TIFF, run the fallback per page.
