# Mobile platform setup

## Android

**Dependencies** (`app/build.gradle.kts`):

```kotlin
dependencies {
    implementation("com.dynamsoft:barcodereaderbundle:11.6.5000")
    // or, for Capture Vision (barcode + document + MRZ):
    // implementation("com.dynamsoft:capturevisionbundle:3.6.5000")
}
```

These artifacts are published to Dynamsoft's own repository, not Maven Central, so declare it
once in `settings.gradle.kts`:

```kotlin
dependencyResolutionManagement {
    repositories {
        google()
        mavenCentral()
        maven { url = uri("https://download2.dynamsoft.com/maven/aar") }
    }
}
```

**Manifest**:

```xml
<uses-permission android:name="android.permission.CAMERA" />
<uses-feature android:name="android.hardware.camera" android:required="false" />
```

**Runtime permission** — request before creating `CameraEnhancer`, and handle denial by showing a
plain message instead of an empty preview.

Expose the developer's Gradle property to the app as `BuildConfig.DYNAMSOFT_LICENSE_KEY`.
Existing builds can keep their `dynamsoftLicense` property. In `app/build.gradle.kts`:

```kotlin
android {
    buildFeatures { buildConfig = true }
    defaultConfig {
        val licenseSetting = providers.gradleProperty("DYNAMSOFT_LICENSE_KEY")
            .orElse(providers.gradleProperty("dynamsoftLicense"))
        buildConfigField("String", "DYNAMSOFT_LICENSE_KEY",
            groovy.json.JsonOutput.toJson(licenseSetting.orElse("").get()))
    }
}
```

**Lifecycle** — `cameraEnhancer.close()` in `onPause`, re-open in `onResume`; release the router in
`onDestroy`. Keep the enhancer in the ViewModel or Fragment so a configuration change reuses it.

## iOS

**Swift Package Manager**:

```swift
.package(url: "https://github.com/Dynamsoft/barcode-reader-spm", from: "11.6.5000")
```

**Info.plist**:

```xml
<key>NSCameraUsageDescription</key>
<string>Scan barcodes with the camera</string>
```

Use a string entry named `DYNAMSOFT_LICENSE_KEY` in Info.plist with the value
`$(DYNAMSOFT_LICENSE_KEY)`, expanded from the developer's build setting:

```swift
enum AppConfig {
    static let licenseKey = Bundle.main.object(forInfoDictionaryKey: "DYNAMSOFT_LICENSE_KEY") as? String ?? ""
}
```

**Wiring** — a `UIViewController` (or a `UIViewRepresentable` in SwiftUI) holds the `CameraView`,
the `CaptureVisionRouter`, and conforms to `CapturedResultReceiver`:

```swift
final class ScannerViewController: UIViewController, CapturedResultReceiver {
    private let cameraView = CameraView()
    private lazy var camera = CameraEnhancer(view: cameraView)
    private let cvr = CaptureVisionRouter()
    var onBarcodes: ((DecodedBarcodesResult) -> Void)?

    override func viewDidLoad() {
        super.viewDidLoad()
        cameraView.frame = view.bounds
        view.addSubview(cameraView)
        cvr.addResultReceiver(self)
    }

    override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        do {
            try cvr.setInput(camera)
        } catch {
            print("Camera input unavailable")
            return
        }
        camera.open()
        cvr.startCapturing("ReadBarcodes_Default") { _, error in
            if error != nil { print("Camera capture failed to start") }
        }
    }

    func onDecodedBarcodesReceived(_ result: DecodedBarcodesResult) {
        onBarcodes?(result)
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        cvr.stopCapturing()
        camera.close()
    }
}
```

## Flutter

```yaml
dependencies:
  flutter_barcode_sdk: ^2.2.0          # barcode/QR, wraps the core API
```

```dart
final sdk = FlutterBarcodeSdk();
const licenseKey = String.fromEnvironment("DYNAMSOFT_LICENSE_KEY");
await sdk.setLicense(licenseKey);
await sdk.init();
final results = await sdk.decodeFile(path);
```

The plugin wraps the core `CaptureVisionRouter`, not the RTU component, so it keeps the
programmability the rest of this skill assumes. For camera preview, use `flutter_barcode_sdk`'s
camera helpers or pair it with the `camera` package and feed frames to the SDK.

## React Native

The Dynamsoft React Native package exposes license init and decoding through a native module. Call
init once at app start:

```ts
await DynamsoftBarcodeReader.initLicense(appConfig.dynamsoftLicenseKey);
const results = await DynamsoftBarcodeReader.decodeFile(path);
```

Camera preview is a native view; keep the JS side to configuration and result handling.

## .NET MAUI

```xml
<PackageReference Include="Dynamsoft.DotNet.BarcodeReader.Bundle" Version="11.6.6000" />
```

Initialize in `MauiProgram.CreateMauiApp()` via `LicenseManager.InitLicense(...)`, then host the
`CameraView` in a platform handler. Camera/microphone permissions go in `Platforms/Android/AndroidManifest.xml`
and `Platforms/iOS/Info.plist`.

## Permission matrix

| Platform | Declare | Request |
| --- | --- | --- |
| Android | `CAMERA` in manifest | runtime `ActivityResultContracts.RequestPermission` |
| iOS | `NSCameraUsageDescription` | automatic on first camera use |
| Flutter | plugin handles Android/iOS | plugin handles |
| React Native | native manifests | native module |
| MAUI | Android manifest / iOS plist | platform handler |
