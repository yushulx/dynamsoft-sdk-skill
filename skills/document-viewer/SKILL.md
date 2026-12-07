---
name: document-viewer
description: View, annotate, reorder and export PDFs and images in a browser with Dynamsoft Document Viewer. Covers Core licensing and init, the viewer/editViewer split, page and annotation operations, saving back to PDF, and pairing with Web TWAIN for a scan-to-edit flow.
---

# Dynamsoft Document Viewer (DDV)

Use this skill when the task is a **document UI in the browser**: render PDFs and images, page
through them, annotate, rotate, reorder, delete, and export. DDV does not acquire images — for a
physical scanner use `web-twain`; for camera capture use `capture-vision-web`.

Read `references/integration.md` for the full API reference: viewer types, annotation tools, page
operations and export options.

## Install

```bash
npm install dynamsoft-document-viewer@5.0.2
```

Serve the installed package's `dist/engine` folder at `/ddv/engine` on the app origin.

## License

The developer supplies a Document Viewer web license in the application's browser configuration.
The example uses `window.DYNAMSOFT_LICENSE_KEY` for either a trial or a production deployment.

```js
import * as Dynamsoft from "dynamsoft-document-viewer";
import "dynamsoft-document-viewer/dist/ddv.css";

Dynamsoft.DDV.Core.engineResourcePath = "/ddv/engine";
Dynamsoft.DDV.Core.license = window.DYNAMSOFT_LICENSE_KEY;
await Dynamsoft.DDV.Core.init();
```

The order is fixed: set `Core.license` **then** await `Core.init()`. Calling into a viewer before
`init()` resolves throws.

## Viewer vs editViewer

| Component | Use for |
| --- | --- |
| `Dynamsoft.DDV.BrowseViewer` | Browse document pages as thumbnails |
| `Dynamsoft.DDV.EditViewer` | View and edit pages, including rotation and annotations |

The user chooses a local PDF or image in the browser. The application passes that `File`
directly to the viewer document. Each selection appends pages to the same document.

```html
<label>Add a PDF or image <input id="source" type="file" accept=".pdf,.png,.jpg,.jpeg,.bmp,.tif,.tiff"></label>
<div id="viewer" style="height: 70vh"></div>
```

```js
const viewer = new Dynamsoft.DDV.EditViewer({
  container: document.getElementById("viewer")
});

const doc = Dynamsoft.DDV.documentManager.createDocument({ name: "scan", author: "app" });
viewer.openDocument(doc.uid);

const source = document.getElementById("source");
source.addEventListener("change", async () => {
  const file = source.files[0];
  if (file) await doc.loadSource(file);
});
```

A browser `File` satisfies the `Blob` overload of `loadSource()`. Other viewers can open the
same document by its UID. [Document API](https://www.dynamsoft.com/document-viewer/docs/api/interface/idocument/#loadsource) · [EditViewer API](https://www.dynamsoft.com/document-viewer/docs/api/class/editviewer.html#opendocument)

## Page and annotation operations

- Pages: `doc.getPages()`, `doc.insertPage()`, `doc.deletePages([...])`, `doc.movePages([...])`,
  `doc.rotatePages([...], 90)`.
- Annotations: `doc.getAnnotations()`, add through the edit viewer's annotation UI config, then
  `doc.saveAnnotations()`.
- Export: `doc.saveToPdf({ saveAnnotation: true })`, or per-page images.

Indexes shift after a delete. Re-read the page list after any structural change instead of reusing
cached indexes.

## Scan → view → export

The common production flow pairs DWT and DDV:

1. DWT acquires pages into its buffer.
2. The browser application converts the selected pages to blobs with DWT's `ConvertToBlob()`.
3. DDV loads the blobs as a document for review and annotation.
4. DDV exports the final PDF.

For a combined deployment, the developer selects a license covering DWT and DDV for the target runtime. The application supplies the configured value to `Dynamsoft.DWT.ProductKey` before `Load()` and to `Dynamsoft.DDV.Core.license` before `Core.init()`.

## Pitfalls

1. **`Core.init()` before any viewer** — constructing a viewer first is the most common crash.
2. **Assets** — DDV loads wasm workers; a missing `dist/engine` directory produces a blank viewer
   with console 404s rather than a visible error.
3. **PDF rendering needs the worker** — if the page count renders but pages are blank, check the
   worker/wasm requests first.
4. **Dispose documents and viewers** on route change; otherwise the second visit to the page shows
   the previous document's state.
5. **Licence scope** — if `Core.init()` reports a license mismatch, have the developer check
   their portal for Document Viewer coverage, including Web TWAIN if the app uses both. A plain
   `ddv` request can hand back the same cached key: the licensing MCP reuses an unexpired key
   issued for another product when the edition matches (reported as `source: "cache-shared"`), so
   the rejected key comes straight back. Get a genuinely new key from the manual trial page:
   https://www.dynamsoft.com/customer/license/trialLicense/?product=ddv&package=web

## Samples

- Document Viewer samples: https://github.com/Dynamsoft/document-viewer-samples
- Scan + view management app:
  https://github.com/yushulx/web-twain-document-scan-management
- Docs: https://www.dynamsoft.com/document-viewer/docs/
