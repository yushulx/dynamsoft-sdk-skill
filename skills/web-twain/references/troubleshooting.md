# Dynamic Web TWAIN troubleshooting index

Structured fixes for the error codes emitted by the Codepool Web TWAIN scanner demo's environment
diagnostics drawer (`/codepool/demos/web-twain-scanner/`) and carried by the
[DWT Troubleshooting Hub](https://www.dynamsoft.com/codepool/guides/troubleshooting/). Each anchor below
matches a section of the hub: `SVC_HTTP_DOWN` → `#svc-http-down`.

Checked against the Dynamic Web TWAIN 19.5.1 docs and the service that ships with 19.5.1 (2026-12-25).
Ports: **18622** HTTP scanning API, **18623** HTTPS scanning API, **18625** HTTP setup page, **18626**
HTTPS setup page. Health probe: `GET /api/server/version` on 18622 or 18623.

## Quick lookup

| Code | Where | First fix |
| --- | --- | --- |
| `SVC_HTTP_DOWN` | Service | Start/restart Dynamic Web TWAIN Service, probe `curl http://127.0.0.1:18622/api/server/version` |
| `SVC_HTTPS_DOWN` | Service | Probe `curl -k https://127.0.0.1:18623/api/server/version`; allow TCP 18622-18626 |
| `SVC_CONFIG_DOWN` | Service | Open `http://127.0.0.1:18625/`; free or remap `Port_mp_1` |
| `SVC_VERSION_MISMATCH` | Service | Install the service matching the SDK major version (19.5.x for the 19.5.1 SDK) |
| `SVC_AUTH` | Service | Send `Authorization: Bearer <token>` or add the origin to `Access-Control-Allow-Origin` |
| `CORS_ORIGIN` | Service | List the page origin in `DSConfiguration.ini`, restart, set `IfCheckCORS` |
| `LNA_LOOPBACK_DENIED` | Browser | Chrome/Edge 145+: **Apps on device** (`loopback-network`) → Allow; 142-144: **Local network access** |
| `LNA_LOCAL_DENIED` | Browser | **Local Network** (`local-network`) → Allow for LAN-IP calls |
| `HTTPS_CERT_UNTRUSTED` | Browser | Accept the certificate at `https://127.0.0.1:18623/` (Linux: also `:18626`) |
| `PROXY_LOOPBACK` | Browser | Start the browser with `--no-proxy-server` or bypass `127.0.0.1`, `localhost`, `::1` |
| `INSECURE_ORIGIN` | Browser | Serve the page over HTTPS (or `http://localhost` in development) |
| `SDK_CDN_FAILED` | Browser | Allowlist the CDN or self-host `dwt/dist/.`; pin the same version everywhere |
| `NO_SCANNERS` | Capture | Install the 64-bit vendor driver; Linux: `scanimage -L`; try the virtual scanner |
| `ADF_PARAMS` | Capture | Feeder/duplex/UI flags in `AcquireImageAsync`; compare buffer count before/after |
| `HEADLESS_CALLBACKS` | Capture | Register global lifecycle events globally, `OnPostAllTransfers` on the instance |
| `SCANNER_BUSY` | Capture | Close the other scanner app; delete stuck REST jobs (423 Locked) |
| `MOBILE_UNSUPPORTED` | Capture | Desktop only — use camera demo or a LAN gateway for phones |
| `LICENSE_INVALID` | Output | Use a `web`/`cross-platform` key for the same major version; hosted demos use a domain-bound key |
| `PDF_ADDON` | Output | Copy the full `dist/.` (incl. `addon/`, `src/`); set PDF/A with `Addon.PDF.Write.Setup` before saving |
| `OCR_PLATFORM` | Output | Windows/macOS only (`Windows.Media.Ocr`, `Apple.Vision`); Linux → server-side OCR |
| `LAN_BINDING` | Deployment | `EnableWebSetup=TRUE`, External Access tab → Host = LAN IP, firewall TCP 18622-18626 |
| `ESCL_NOT_FOUND` | Deployment | Check `http://<scanner-ip>/eSCL/ScannerCapabilities`; enable Bonjour and LAN host |
| `CSP_CONNECT_SRC` | Deployment | Allow ws/wss/http/https `127.0.0.1:18622-18626` in `connect-src`; runtime origin in `script-src` |

## Service, ports and connections

### SVC_HTTP_DOWN — nothing answered on 127.0.0.1:18622

Check the service is installed and running (Windows service name: `Dynamic Web TWAIN Service (64-bit)`).

```powershell
Get-Service -DisplayName "Dynamic Web TWAIN Service*" | Restart-Service -Force
```

```bash
curl http://127.0.0.1:18622/api/server/version
curl -k https://127.0.0.1:18623/api/server/version
```

Healthy response (19.5.1): `{"compatible":true,"moduleVersions":{"core":["18.6.0.0410","19.5.1.1126"]},"version":"20260331"}`.

If curl succeeds on the same machine but the page fails, the browser blocked the request
(`LNA_LOOPBACK_DENIED`), a proxy swallowed `127.0.0.1` (`PROXY_LOOPBACK`), or the page is not a secure
context (`INSECURE_ORIGIN`).

### SVC_HTTPS_DOWN / SVC_CONFIG_DOWN

- 18623 answered by curl `-k` but not by the browser → certificate issue (`HTTPS_CERT_UNTRUSTED`).
- 18625/18626 closed while 18622 works → another process holds the port; edit `Port_mp_1` / `SSLPort_mp_1`
  in `DSConfiguration.ini` and restart. The setup page is off by default: set `EnableWebSetup=TRUE`.

### SVC_VERSION_MISMATCH

The JS SDK and the service share a major version. A 19.5.1 page (`dwt@19.5.1`) expects a 19.5.x core
(`moduleVersions.core` includes `19.5.x.y`). Install the matching service on every client; schedule the
service rollout and licence rotation together for major upgrades.

### SVC_AUTH / CORS_ORIGIN

- REST token validation enabled → send `Authorization: Bearer <access-token>`; missing/expired token is
  401, licence errors are 403.
- Origin allow-list configured in `DSConfiguration.ini`:

```ini
[DS]
Access-Control-Allow-Origin=https://www.dynamsoft.com
```

Restart the service after editing. With the JavaScript SDK set `IfCheckCORS = true` (in
`dynamsoft.webtwain.config.js` or `Dynamsoft.DWT.IfCheckCORS` before `Load`) so CORS failures surface as
errors instead of silent retries. Server-to-server callers (gateway pattern) are not subject to CORS.

## Browser permissions, certificates, proxies, CSP

### LNA_LOOPBACK_DENIED / LNA_LOCAL_DENIED

Local Network Access is enforced in Chromium 142+ (Chrome, Edge, Brave, Opera; Oct 28 2025) and Firefox
153+. Chrome 145 split the site setting into two granular permissions:

| Permission | Chrome 145+ label | Needed for |
| --- | --- | --- |
| `loopback-network` | Apps on device | calls to `127.0.0.1` / `localhost` (DWT service) |
| `local-network` | Local Network | calls to private LAN IPs such as `192.168.x.x` |

Chrome 142-144 expose a single **Local network access** permission; new granular queries (`{ name:
'loopback-network' }`) throw there. Query the granular names inside `try/catch`; **never query the legacy
`local-network-access` name** — it crashes older Chromium renderers.

```js
const state = await navigator.permissions.query({ name: "loopback-network" })
  .then((s) => s.state)
  .catch(() => "prompt");
```

If denied: site controls icon → Apps on device (or Local network access on 142-144) → Allow → reload.
Firefox 154+ enforces LNA for WebSocket too. Enterprise admins can allow the origin via browser policy.

### HTTPS_CERT_UNTRUSTED

HTTP answers but HTTPS fails in the browser. Open `https://127.0.0.1:18623/` once and accept the local
certificate. On Linux accept both `https://127.0.0.1:18626/` and `https://127.0.0.1:18623/` in Chrome and
Firefox. Reinstall the service if the certificate cannot be accepted or was replaced without trust.

### PROXY_LOOPBACK

Timeouts (not refusals) on `127.0.0.1` usually mean Privoxy, a PAC proxy or a VPN client intercepts
loopback. Use `chrome --no-proxy-server` / `msedge --no-proxy-server`, or bypass `127.0.0.1`, `localhost`
and `::1`.

### INSECURE_ORIGIN

Chromium 94+ blocks loopback/private requests from insecure public HTTP origins; `file://` never works.
Serve over HTTPS, or use `http://localhost` / `http://127.0.0.1` for local development.

### SDK_CDN_FAILED / CSP_CONNECT_SRC

```bash
curl -I https://cdn.jsdelivr.net/npm/dwt@19.5.1/dist/dynamsoft.webtwain.min.js
```

Self-host instead: `npm install dwt`, copy the contents of `node_modules/dwt/dist/.` (not the folder
itself) to a public path, set `ResourcesPath` to that URL. UNPKG hosts the service installers.

```text
Content-Security-Policy:
  connect-src 'self'
    ws://127.0.0.1:18622 wss://127.0.0.1:18623 ws://127.0.0.1:18625 wss://127.0.0.1:18626
    http://127.0.0.1:18622 https://127.0.0.1:18623 http://127.0.0.1:18625 https://127.0.0.1:18626;
  script-src 'self' https://cdn.jsdelivr.net
```

## Scanning, ADF and callbacks

### NO_SCANNERS / SCANNER_BUSY / MOBILE_UNSUPPORTED

- Install the vendor TWAIN/WIA/ICA/SANE driver for the 64-bit service (Windows). Linux: `scanimage -L`.
- A REST scan job locks the scanner until it completes or is deleted (`DELETE
  /api/device/scanners/jobs/{jobUid}`); 423 Locked = maximum applications connected to the source.
- Phones/tablets cannot install the service. Use camera capture or put a gateway on the scanner LAN.

### ADF_PARAMS — feeder stalls, empty results, missing duplex side

```js
await DWObject.AcquireImageAsync({
  IfShowUI: false,             // true when the driver needs its own dialog
  IfFeederEnabled: true,       // false scans the flatbed
  IfDuplexEnabled: false,      // only with a duplex-capable feeder
  IfCloseSourceAfterAcquire: true,
  Resolution: 200,
  PixelType: Dynamsoft.DWT.EnumDWT_PixelType.TWPT_RGB,
});
```

- Empty feeder → the promise resolves with **zero new pages**; compare `HowManyImagesInBuffer` before/after.
- Flatbed-only scanner with `IfFeederEnabled: true` can stall or wait for the driver dialog: clear the
  feeder flag or set `IfShowUI: true`.
- `IfDuplexEnabled` without a duplex feeder silently produces single-sided pages.
- `AcquireImageAsync` settles after the whole feeder job; do not scrape the buffer mid-job.

### HEADLESS_CALLBACKS — events and buffer gotchas

```js
Dynamsoft.DWT.RegisterEvent("OnWebTwainReady", () => {
  const DWObject = Dynamsoft.DWT.GetWebTwain("dwtcontrolContainer");
  DWObject.RegisterEvent("OnPostAllTransfers", () => {
    console.log("ADF job finished:", DWObject.HowManyImagesInBuffer);
  });
});
Dynamsoft.DWT.Load();
```

- Global lifecycle only (`OnWebTwainReady`, `OnWebTwainError`, `OnWebTwainPreExecute`,
  `OnWebTwainPostExecute`) on `Dynamsoft.DWT.RegisterEvent`; transfer events on the instance.
- Extract pages with `ConvertToBlob(indices, IT_PNG | IT_PDF, ...)`; `GetImageURL()` URLs die when the
  buffer is cleared (`RemoveAllImages()`).
- Buffer indexes are zero-based and shift after `RemoveImage`, `RemoveAllImages`.

## PDF/A, OCR and licensing

### PDF_ADDON

Self-hosted runtime must include `src/` and `addon/` inside `ResourcesPath`. Set PDF/A **before** saving:

```js
await DWObject.Addon.PDF.Write.Setup({ title: "Intake packet", pdfaVersion: "pdf/a-3b" });
const blob = await new Promise((resolve, reject) =>
  DWObject.ConvertToBlob(indices, Dynamsoft.DWT.EnumDWT_ImageType.IT_PDF,
    resolve, (code, message) => reject(new Error(message))));
```

Importing a text PDF rasterises pages at 200 DPI (`CM_RENDERALL`) — no selectable text afterwards.

### OCR_PLATFORM

OCR Connector is Windows/macOS only (Linux rejects `GetInstalledOCRInfo()`). Windows: `Windows.Media.Ocr`
(language packs add languages); macOS: `Apple.Vision`; optional `Onnx.Ocr` requires the OCR pack in the
service `ocr` folder. 19.5 renamed `Addon.OCRKit` → `Addon.OCRConnector`.

### LICENSE_INVALID

- Browser apps need a `web` or `cross-platform` key; a `desktop` key fails with
  `License mismatch: Browser requested`.
- Licence scope follows the major version; upgrade service + key together.
- Hosted Codepool pages use a domain-bound key on `dynamsoft.com`; other hosts fall back to the public
  trial key, which expires. Replace `TRIAL_LICENSE_KEY` / `resolveLicenseKey()` for self-hosted copies.

## LAN, eSCL and zero-install gateway

### LAN_BINDING

```ini
[DS]
EnableWebSetup=TRUE
```

Restart, open `http://127.0.0.1:18625/`, External Access → Host = LAN IP (+ firewall exception on Windows).

```powershell
netsh advfirewall firewall add rule name="Dynamic Web TWAIN Service" dir=in action=allow protocol=TCP localport=18622,18623,18625,18626
```

```bash
curl http://192.168.1.20:18622/api/device/scanners
```

Browser callers on other devices also need `local-network` (LNA); server-side callers do not.

### ESCL_NOT_FOUND

Network eSCL/AirPrint scanners need the service bound to the LAN with Bonjour enabled, or a gateway
explicitly pointed at the scanner:

```bash
curl http://192.168.1.50/eSCL/ScannerCapabilities
```

eSCL flow used by the gateway kit: `GET /eSCL/ScannerCapabilities` → `POST /eSCL/ScanJobs` (returns a job
`Location`) → `GET <job>/NextDocument` until 404/410 → `DELETE <job>`. For thin clients/VDI front the
scanner with an HTTPS gateway instead of installing a service on every endpoint.
