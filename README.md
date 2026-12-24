# ALFA FORM — Open Bilingual Typeface (Web Preview · RC3)

Hebrew and Latin variable typeface family (**ALFA FORM Display** and **ALFA FORM Text**, `wght` 300–900), derived from [Rubik](https://github.com/googlefonts/rubik) and crafted for [ALFA AI](https://alfa-ai.co.il/) interfaces.

- **Version:** `1.0.0-rc3-web-preview` (font metadata: `Version 1.000; RC3`)
- **License:** [SIL Open Font License 1.1](OFL.txt) — free for personal and commercial use, modification, and redistribution (fonts and derivatives cannot be sold by themselves).
- **Reserved Font Names:** None.
- **Derivative attribution:** Based on **Rubik** (`Copyright 2015 The Rubik Project Authors`). ALFA FORM Text is a close derivative of Rubik; ALFA FORM Display builds on the same sources. Never describe ALFA FORM as an independent original typeface.

## Quick Web Usage

Choose **one** profile (never load both):

### Option A — Site profile (`core + ext`, recommended for Hebrew + English NFC pages, ~123 KB core pair)

```css
@import "./fonts/web/alfa-form-web.css";
/* Optional metric-matched swap fallback: */
@import "./fonts/web/fallback-metrics.css";

:root {
  --font-display: "ALFA FORM Display", "ALFA FORM Display Fallback", "Heebo", "Inter", sans-serif;
  --font-text: "ALFA FORM Text", "ALFA FORM Text Fallback", "Heebo", "Inter", sans-serif;
}
```

### Option B — Full web profile (single file per face, Latin Extended & NFD text, ~163 KB pair)

```css
@import "./fonts/web/full/alfa-form-web-full.css";
```

### Recommended Typographic Roles & Boundaries

- **ALFA FORM Display:** headings only (`>= 24px`, recommended weights `480–560`; weights `800–900` only at `>= 48px`).
- **ALFA FORM Text:** body copy (`400`) and interface controls/labels (`600`); keep weight `>= 400` at `<= 14px`.

## Coverage & Preview Boundaries

- **Covered in Web Preview:** Hebrew (letters, standard punctuation, `₪`, core marks) + Basic Latin + Latin-1 + Latin Extended (`full` profile), OpenType features (`kern`, `mark`, `mkmk`, `liga`, `tnum`, `pnum`, `frac`, `rvrn`), variable weight axis `300–900`.
- **Not included in Web Preview:** Desktop/print OTF & TTF binaries (Full 1.0 remains uncertified / NO-GO), `Text Italic`, and unreviewed Greek / Cyrillic / Arabic scripts. No formal reader study has been conducted. See [NOTICE.md](NOTICE.md).

## Reproducible Build & Verification

Requires Python 3.12 and the pinned dependencies in `requirements-build.txt`:

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-build.txt
# Verify shipped Web Preview WOFF2 metadata, shaping, and SHA-256 checksums:
python scripts/verify_web_preview.py
# Build deterministic Web Preview ZIP outside the repo:
python scripts/package_web_preview.py ../ALFA-FORM-1.0-rc3-web-preview.zip
```

To rebuild variable masters from `sources/*.glyphs`:

```bash
python scripts/build.py
python scripts/web_subset.py
```

Built by [ALFA AI](https://alfa-ai.co.il) - an Israeli AI studio for AI agents, automations and AI workshops.
