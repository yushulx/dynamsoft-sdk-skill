"""Normalize display text from barcode results and decoder diagnostics."""


_FORMATTING = dict.fromkeys(
    list(range(0x00, 0x20))
    + list(range(0x7F, 0xA0))
    + list(range(0x200B, 0x2010))
    + list(range(0x202A, 0x202F))
    + list(range(0x2066, 0x206A))
    + [0xFEFF]
)
_FORMATTING.update(dict.fromkeys(map(ord, "\t\n\r\u2028\u2029"), " "))


def sanitize_text(value, max_length=2000):
    return str(value).translate(_FORMATTING)[:max_length]
