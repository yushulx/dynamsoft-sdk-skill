# Server/desktop entry points

All four platforms use `CaptureVisionRouter` with a preset template string. The differences are
the type names and how the native library is loaded.

## Casting: only when the binding returns a generic item

Verified on 2026-11-10: the **Python** bindings return concrete `BarcodeResultItem` objects, and
`BarcodeResultItem(item)` raises `TypeError` — check the type and call the getter directly. The
Java example checks the type before casting. In .NET and C++, `GetDecodedBarcodesResult()` provides
the typed barcode collection directly. If a cast fails at runtime with "no constructor",
the binding already returned the concrete type — drop the cast.

## .NET

```csharp
using Dynamsoft.CVR;
using Dynamsoft.License;

var key = Environment.GetEnvironmentVariable("DYNAMSOFT_LICENSE_KEY");
if (string.IsNullOrEmpty(key)) throw new InvalidOperationException("DYNAMSOFT_LICENSE_KEY is missing.");
var errorCode = LicenseManager.InitLicense(key, out _);
if (errorCode != 0) throw new InvalidOperationException($"License error {errorCode}");

var router = new CaptureVisionRouter();
var result = router.Capture(args[0], "ReadBarcodes_Default");
if (result.GetErrorCode() != 0) throw new InvalidOperationException($"Capture error {result.GetErrorCode()}");
var barcodes = result.GetDecodedBarcodesResult();
Console.WriteLine($"Barcodes found: {barcodes?.GetItems().Length ?? 0}");
```

## Java

Verified against `com.dynamsoft:dbr` 11.6.5000 on JDK 17; the current baseline is 11.6.6000. Two
API details differ from the other bindings:

- `LicenseManager.initLicense(key)` returns a **`LicenseError`**, not an int — read
  `error.getErrorCode()` / `error.getErrorString()`.
- `EnumPresetTemplate` is an interface holding **String constants**, so `EnumPresetTemplate.PT_READ_BARCODES`
  can be passed straight to `capture(path, templateName)`.
- `CaptureVisionRouter` is not `AutoCloseable`; do not use try-with-resources on it.

```java
import com.dynamsoft.core.EnumCapturedResultItemType;
import com.dynamsoft.cvr.CaptureVisionRouter;
import com.dynamsoft.cvr.CapturedResult;
import com.dynamsoft.cvr.EnumPresetTemplate;
import com.dynamsoft.dbr.BarcodeResultItem;
import com.dynamsoft.license.LicenseError;
import com.dynamsoft.license.LicenseManager;

public class Scan {
    public static void main(String[] args) throws Exception {
        LicenseError error = LicenseManager.initLicense(System.getenv("DYNAMSOFT_LICENSE_KEY"));
        if (error.getErrorCode() != 0) throw new IllegalStateException("License error " + error.getErrorCode());

        CaptureVisionRouter router = new CaptureVisionRouter();
        CapturedResult result = router.capture(args[0], EnumPresetTemplate.PT_READ_BARCODES);
        System.out.println(result.getErrorCode() + " " + result.getErrorString());

        for (var item : result.getItems()) {
            if (item.getType() != EnumCapturedResultItemType.CRIT_BARCODE) continue;
            BarcodeResultItem barcode = (BarcodeResultItem) item;
            System.out.println(barcode.getFormatString());
        }
    }
}
```

`CapturedResult` also exposes aggregate getters — `getDecodedBarcodesResult()`,
`getRecognizedTextLinesResult()`, `getProcessedDocumentResult()`, `getParsedResult()` — unlike the
JavaScript bundle, where you filter `items`.

The Maven artifact needs the Dynamsoft repository in `pom.xml`
(`https://download2.dynamsoft.com/maven/dbr/jar`, artifact `com.dynamsoft:dbr`). The jar bundles the
native libraries for Windows, Linux (x64/arm64) and macOS (universal2), so the same artifact works on
all three CI runners.

```bash
javac -cp lib/dbr-11.6.6000.jar -d classes Scan.java
java  -cp "lib/dbr-11.6.6000.jar;classes" Scan image.png      # ':' instead of ';' on Linux/macOS
```

## C++

```cpp
#include <cstdlib>
#include <iostream>
#include "DynamsoftLicense.h"
#include "DynamsoftCaptureVisionRouter.h"

int main(int argc, char** argv) {
    if (argc != 2) return 1;
    const char* key = std::getenv("DYNAMSOFT_LICENSE_KEY");
    if (!key || !*key) {
        std::cerr << "Set DYNAMSOFT_LICENSE_KEY before starting the application.\n";
        return 1;
    }
    int code = dynamsoft::license::CLicenseManager::InitLicense(key);
    if (code != 0) {
        std::cerr << "License initialization failed (" << code << ")\n";
        return 1;
    }
    dynamsoft::cvr::CCaptureVisionRouter router;
    auto* result = router.Capture(argv[1], "ReadBarcodes_Default");
    if (!result) return 1;
    code = result->GetErrorCode();
    if (code == 0) {
        auto* barcodes = result->GetDecodedBarcodesResult();
        std::cout << "Barcodes found: " << (barcodes ? barcodes->GetItemsCount() : 0) << '\n';
        if (barcodes) barcodes->Release();
    }
    result->Release();
    return code == 0 ? 0 : 1;
}
```

Link `DynamsoftCore`, `DynamsoftLicense`, `DynamsoftCaptureVisionRouter` (and the barcode
component). Ship the `Dist/Lib` and model files with the executable.

## Node.js

Verified against `dynamsoft-capture-vision-for-node` 3.6.4003. The API is **static**, not
instance-based, and it needs the model package for most templates:

```bash
npm i dynamsoft-capture-vision-for-node dynamsoft-capture-vision-for-node-model
```

```js
import { CaptureVisionRouter, EnumPresetTemplate, LicenseManager } from "dynamsoft-capture-vision-for-node";

LicenseManager.initLicense(process.env.DYNAMSOFT_LICENSE_KEY);   // returns void

const result = await CaptureVisionRouter.captureAsync(
  "image.png",
  EnumPresetTemplate.PT_READ_BARCODES            // pass the enum, not .value
);

console.log("Barcodes found:", result.barcodeResultItems?.length ?? 0);

// Required, or the process never exits: the SDK keeps worker threads alive.
await CaptureVisionRouter.terminateIdleWorkers();
```

- `captureAsync` runs in worker threads; `capture` is the synchronous, main-thread variant. The
  worker count is `CaptureVisionRouter.maxWorkerCount` (default: logical CPUs − 1).
- `captureMultiPagesAsync` handles multi-page PDFs and TIFFs.
- Input may be a file path, a `Uint8Array`, or a `DCVImageData` object. Bytes are **transferred** to
  the worker by default; pass `{ templateName, dataTransferType: "copy" }` to keep them.
- `initSettings(<file>)` loads a custom template; a custom template must declare
  `CaptureVisionModelOptions` explicitly or every call fails with "Model file is not found".
- Electron: run it in the main process — the renderer cannot load the native module.

## Common rules

- One license init per process, before the first router.
- Template is a **string** (`"ReadBarcodes_Default"`); the enum is a convenience wrapper whose
  `.value` is that string.
- Zero items is a success, not a failure.
- Always cast the generic item to the barcode type before calling barcode-specific getters.
- Release native handles (`using` / `try-with-resources` / `Release()`), or long batch jobs leak
  memory.
