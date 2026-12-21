---
name: gs1-parse
description: Parse and verify GS1 element strings, application identifiers, GTIN, SSCC, dates, batch and serial numbers locally. Use when a prompt mentions GS1 DataMatrix, DataBar, GS1 QR, GS1-128, FNC1, AI 01, AI 10, AI 17, AI 21, GTIN check digit, or validating a scanner's GS1 output before generating code.
---

# GS1 Parse

Use this skill when the task is to interpret a **GS1 element string** rather than
decode an image. It runs locally, has no SDK or network dependency, and does not
need a licence.

## Run the parser

The skill directory is the directory containing this file. Run:

```sh
node "<skill-dir>/tools/codepool-gs1.mjs" --input "01009506001375621728081310LOT-32763|21SN19531256" --format "GS1 DataMatrix" --pretty
```

Or use a Codepool `examples.json` fixture:

```sh
node "<skill-dir>/tools/codepool-gs1.mjs" --fixture "<fixture.json>" --pretty
```

The command also accepts the element string on stdin.

## Read the result

The output is JSON:

```json
{
  "ok": true,
  "summary": {
    "gtin": "00950600137562",
    "gtin_verified": true,
    "expiry": "2028-08-13",
    "batch": "LOT-32763",
    "serial": "SN19531256",
    "warnings": [],
    "errors": []
  }
}
```

Answer from `summary` first. Use `result.elements` when the user asks for the
full AI table, HRI or GS1 Digital Link.

## Boundaries

- `gtin_verified: true` means the mod-10 check digit is correct. It does **not**
  prove the product, label or barcode is authentic.
- This skill parses text. Image decoding, camera access and SDK integration belong
  to the platform implementation skills.
- If the parser reports `errors`, show them. Do not invent missing application
  identifiers or silently repair the input.
- For a GS1 string with a decoder that dropped FNC1, keep the parser's warnings
  visible: the value can look plausible while a variable-length AI swallowed the
  next field.
- When the application uses Dynamsoft Code Parser (`GS1_AI`), read the Code Parser
  section of the `capture-vision-web` skill: on `dynamsoft-barcode-reader-bundle`
  11.6.6000 `parser.parse(source)` takes one argument (a second argument is a
  task-setting name, so `"GS1_AI"` fails with `The template name is invalid`),
  wrap `item.bytes` in `Uint8Array.from()` before `TextDecoder`, and keep this
  local parser as the fallback when `loadSpec("GS1_AI")` rejects with `Error(0)`
  because `parser-resources/GS1_AI.data` could not be downloaded.

## Verify the install

The fixture ships inside this skill. Run it directly:

```sh
node "<skill-dir>/tools/codepool-gs1.mjs" --fixture "<skill-dir>/fixtures/gs1-datamatrix.json" --pretty
```
