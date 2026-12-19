# ALFA FORM — Notice (v1.0.0-rc3-web-preview)

**Status: Web Preview (RC3, Display + Text WOFF2 only).**
This release packages the verified Hebrew + Latin variable web fonts (`ALFA FORM Display` and `ALFA FORM Text`, `wght` 300–900) for web use under the SIL Open Font License 1.1.

## Copyright, Attribution & License

- Copyright 2015 The Rubik Project Authors (https://github.com/googlefonts/rubik).
- Copyright 2026 The ALFA FORM Project Authors (https://alfa-ai.co.il/).
- Licensed under the **SIL Open Font License, Version 1.1** — full text in `OFL.txt`, which must travel unmodified with every copy of the Font Software.
- **Reserved Font Names (RFN):** None declared (matching upstream Rubik).
- **Derivative disclosure:** `ALFA FORM Text` is a close derivative of Rubik; `ALFA FORM Display` builds on the same upstream sources with redrawn geometric display forms. Neither family is an original design independent of Rubik.
- Copyright and license metadata are embedded in every WOFF2 file (OpenType name IDs 0, 13, 14).
- Free for personal and commercial use, bundling, and modification under OFL 1.1; the fonts and derivatives may **not** be sold by themselves and must remain under OFL 1.1.

## Included in the Web Preview Package

| Path | Use |
| --- | --- |
| `fonts/web/ALFAFORMDisplay-VF-{core,ext}.woff2`, `ALFAFORMText-VF-{core,ext}.woff2`, `alfa-form-web.css` | **Site profile (core + ext):** Hebrew and English in NFC (~123 KB core pair) |
| `fonts/web/full/ALFAFORMDisplay-VF.woff2`, `ALFAFORMText-VF.woff2`, `full/alfa-form-web-full.css` | **Full web profile:** single file per face for Latin Extended or decomposed (NFD) text (~163 KB pair) |
| `fonts/web/fallback-metrics.css` | Optional metric-matched local Arial fallback overrides |

Load **either** `alfa-form-web.css` **or** `full/alfa-form-web-full.css`, never both.

## Explicit Limitations (Not Covered by This Web Preview)

- **Full 1.0 / Desktop / Print (OTF / TTF):** **Not included and not certified (NO-GO).** Open items remain for rare biblical Hebrew mark combinations, static OTF rounding parity, and unreviewed scripts.
- **Excluded scripts:** Greek, Cyrillic, and Arabic glyphs inherited from Rubik are not in these web subsets and were not reviewed.
- **Excluded style:** `ALFA FORM Text Italic` is not included in the Display + Text Web Preview package.
- **Reader study:** Not conducted; no formal legibility certification is claimed.
- **Usage guidelines:** Use `ALFA FORM Display` for headings (>= 24px; weights 800–900 >= 48px) and `ALFA FORM Text` for body and UI (>= 400 at <= 14px).
