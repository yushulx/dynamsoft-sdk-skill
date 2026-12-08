# SDK Guides and Examples

Use the implementation skill and the project's installed SDK types for the requested platform.
Consult the relevant Dynamsoft guide to verify an API or give the user a matching example link.

## Examples by yushulx

The [bundled integration examples](yushulx-patterns.md) cover Web camera mode switching and
Python MRZ recognition with document deskewing. The links below are citations for users who
want the full implementations. Build from the bundled code and the matching platform skill.

| Use case | Full upstream example |
| --- | --- |
| Barcode, MRZ, and document scanning in one Web app | [Multi-mode browser scanner](https://github.com/yushulx/javascript-barcode-qr-code-scanner/tree/2ef3934cd3c24b059e0c114b1badb90772dda903/examples/barcode_mrz_document) |
| JavaScript barcode and QR integrations | [javascript-barcode-qr-code-scanner](https://github.com/yushulx/javascript-barcode-qr-code-scanner) |
| Python desktop app for files, cameras, barcodes, documents, and MRZ | [Multi-mode Python scanner](https://github.com/yushulx/python-barcode-qrcode-sdk/tree/f47c0273c86be334adf06731eca33a6352f9843c/examples/official/dcv) |
| Python barcode SDK wrapper | [python-barcode-qrcode-sdk](https://github.com/yushulx/python-barcode-qrcode-sdk) |
| Web TWAIN document scanning with React, Angular, Electron, Express, and Flutter WebView | [web-twain-document-scan-management](https://github.com/yushulx/web-twain-document-scan-management) |
| Cross-platform barcode, MRZ, and document scanning in Flutter | [flutter-barcode-mrz-document-scanner](https://github.com/yushulx/flutter-barcode-mrz-document-scanner) |
| Flutter barcode SDK plugin | [flutter_barcode_sdk](https://github.com/yushulx/flutter_barcode_sdk) |
| Flutter Capture Vision plugin for MRZ, OCR, and documents | [flutter_capture_vision](https://github.com/yushulx/flutter_capture_vision) |
| .NET barcode SDK wrapper | [dotnet-barcode-qr-code-sdk](https://github.com/yushulx/dotnet-barcode-qr-code-sdk) |
| Node.js wrapper for the Dynamic Web TWAIN Service | [docscan4nodejs](https://github.com/yushulx/docscan4nodejs) |

## Codepool tutorials and browser demos

[Codepool](https://www.dynamsoft.com/codepool/) is Dynamsoft's public tutorial and tool site:
over 330 step-by-step articles, each with a raw Markdown twin, plus in-browser demos that run the
real SDK. Reach for it when the user wants a runnable starting point or something to cite, rather
than an API description. Every fixed URL below was checked and returns 200; the `<slug>` pattern
was checked on three demos.

Machine-readable entry points, preferred over crawling the HTML:

| What | URL |
| --- | --- |
| Article and tool index, title plus one-line description | <https://www.dynamsoft.com/codepool/llms.txt> |
| Full article prose, code omitted | <https://www.dynamsoft.com/codepool/llms-full.txt> |
| Code blocks extracted per article | <https://www.dynamsoft.com/codepool/llms-code.txt> |
| Tool catalog as text | <https://www.dynamsoft.com/codepool/llms-demos.txt> |
| Tool catalog as JSON | <https://www.dynamsoft.com/codepool/demos.json> |
| Benchmark index, with datasets and scoring code | <https://www.dynamsoft.com/codepool/benchmark-index.html> |

Tutorials worth citing first, by task:

| Task | Article |
| --- | --- |
| Multi-page document scanning in the browser: edge detection, rectification, PDF export | [build-multi-page-document-scanner-web-app](https://www.dynamsoft.com/codepool/build-multi-page-document-scanner-web-app.html) |
| Angular barcode and QR scanner | [angular-barcode-qr-code-scanner](https://www.dynamsoft.com/codepool/angular-barcode-qr-code-scanner.html) |
| Passport and MRZ recognition with OCR and face detection | [build-javascript-passport-scanner-mrz-ocr-face-detection](https://www.dynamsoft.com/codepool/build-javascript-passport-scanner-mrz-ocr-face-detection.html) |
| Generating a reader template with an AI assistant | [build-ai-generated-custom-barcode-reader-templates](https://www.dynamsoft.com/codepool/build-ai-generated-custom-barcode-reader-templates.html) |
| This skill's companion article: setup, prompts and migration playbooks | [dynamsoft-agent-skills-ai-coding-assistants](https://www.dynamsoft.com/codepool/dynamsoft-agent-skills-ai-coding-assistants.html) |

Every tool page publishes a Markdown description and a manifest next to it, so a tool can be read
without rendering it:

- `https://www.dynamsoft.com/codepool/demos/<slug>/ai.md` — what the tool does, its inputs and
  its limits, in Markdown (`text/markdown`)
- `https://www.dynamsoft.com/codepool/demos/<slug>/manifest.json` — the same, structured
- [barcode-parameter-tuner](https://www.dynamsoft.com/codepool/demos/barcode-parameter-tuner/)
  is the one to open when a decode fails on one hard image: it exposes DeblurModes,
  LocalizationModes and the format list, shows the intermediate result of each pipeline stage,
  and exports the tuned template JSON that `initSettings()` takes.

Prefer a Codepool demo when the user asks "how do I scan or test X right now"; prefer the
platform guide below when the question is about an API signature.

## Dynamsoft documentation and examples

| Platform or product | Dynamsoft guide or example |
| --- | --- |
| Capture Vision for JavaScript (barcode, document, MRZ) | [JavaScript edition](https://www.dynamsoft.com/capture-vision/docs/web/programming/javascript/) |
| Capture Vision for Android | [Android examples](https://www.dynamsoft.com/capture-vision/docs/mobile/programming/android/samples/) |
| Capture Vision for iOS | [iOS examples](https://www.dynamsoft.com/capture-vision/docs/mobile/programming/ios/samples/) |
| Capture Vision for Flutter | [Flutter examples](https://www.dynamsoft.com/capture-vision/docs/mobile/programming/flutter/samples/) |
| Capture Vision for Python (barcode, document, MRZ) | [Python guide](https://www.dynamsoft.com/capture-vision/docs/server/programming/python/user-guide/) and [examples](https://www.dynamsoft.com/capture-vision/docs/server/programming/python/samples/) |
| Capture Vision for other editions, including .NET, Java, C++, React Native and MAUI | [Platform documentation](https://www.dynamsoft.com/capture-vision/docs/core/) |
| Dynamic Web TWAIN (scanners, framework integration, REST) | [Dynamic Web TWAIN documentation](https://www.dynamsoft.com/web-twain/docs/) |
| Dynamsoft Document Viewer (editing, annotation, PDF export) | [Document Viewer documentation](https://www.dynamsoft.com/document-viewer/docs/) |
