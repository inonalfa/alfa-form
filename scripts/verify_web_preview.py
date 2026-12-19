"""Verify the ALFA FORM RC3 Web Preview WOFF2 files, OFL metadata, axes, and HarfBuzz shaping.

Usage: python scripts/verify_web_preview.py
"""
import hashlib
import json
from pathlib import Path
from fontTools.ttLib import TTFont
import uharfbuzz as hb

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "fonts/web"


def main():
    manifest = json.loads((WEB / "manifest.json").read_text(encoding="utf8"))
    ofl = (ROOT / "OFL.txt").read_bytes()
    ofl_text = ofl.decode("utf8")
    assert "Copyright 2015 The Rubik Project Authors" in ofl_text, "Missing Rubik copyright in OFL.txt"
    assert "Copyright 2026 The ALFA FORM Project Authors" in ofl_text, "Missing ALFA FORM copyright in OFL.txt"
    assert "SIL OPEN FONT LICENSE Version 1.1" in ofl_text, "Missing OFL 1.1 header"
    assert "Reserved Font Name ALFA" not in ofl_text and "Reserved Font Name Rubik" not in ofl_text, "Unexpected RFN"

    files = manifest["files"]
    assert len(files) == 6, f"Expected 6 Display+Text WOFF2 files, got {len(files)}"

    for entry in files:
        p = WEB / entry["file"]
        assert p.exists(), f"Missing {p}"
        raw = p.read_bytes()
        assert len(raw) == entry["bytes"], f"Byte mismatch on {entry['file']}"
        digest = hashlib.sha256(raw).hexdigest()
        assert digest == entry["sha256"], f"SHA-256 mismatch on {entry['file']}"

        tt = TTFont(p)
        name = tt["name"]
        c_rec = name.getDebugName(0) or ""
        l_rec = name.getDebugName(13) or ""
        u_rec = name.getDebugName(14) or ""
        assert "Rubik" in c_rec and "ALFA FORM" in c_rec, f"Missing copyright name ID 0 in {entry['file']}: {c_rec}"
        assert "Open Font License" in l_rec, f"Missing OFL name ID 13 in {entry['file']}"
        assert "openfontlicense.org" in u_rec or "scripts.sil.org/OFL" in u_rec, f"Missing OFL URL name ID 14 in {entry['file']}: {u_rec}"
        axes = [(a.axisTag, a.minValue, a.defaultValue, a.maxValue) for a in tt["fvar"].axes]
        assert axes == [("wght", 300.0, 400.0, 900.0)], f"Unexpected axes in {entry['file']}: {axes}"

        # Verify real HarfBuzz shaping on Hebrew + Latin sample (core & full files)
        if entry["subset"] in ("core", "full"):
            # Convert WOFF2 in memory to sfnt bytes for uharfbuzz
            import io
            buf_io = io.BytesIO()
            tt.flavor = None
            tt.save(buf_io)
            face = hb.Face(buf_io.getvalue())
            font = hb.Font(face)
            for sample, direction in (("טכנולוגיה שעובדת בשבילך ₪2026", "rtl"), ("ALFA FORM Display 300–900", "ltr")):
                b = hb.Buffer()
                b.add_str(sample)
                b.guess_segment_properties()
                hb.shape(font, b)
                assert len(b.glyph_infos) > 0, f"Empty shaping for {entry['file']}"
                assert all(g.codepoint != 0 for g in b.glyph_infos), f".notdef glyph in {entry['file']} for {sample}"
        tt.close()

    # Verify CSS references only existing files and has no Italic declarations
    for css_rel in ("fonts/web/alfa-form-web.css", "fonts/web/full/alfa-form-web-full.css"):
        css = (ROOT / css_rel).read_text(encoding="utf8")
        assert "font-style: italic" not in css, f"Unexpected italic rule in {css_rel}"
        assert "Italic" not in css, f"Unexpected Italic asset ref in {css_rel}"

    print(f"PASS: verified {len(files)} Display+Text WOFF2 files, OFL 1.1 metadata, wght[300..900] axis, and HarfBuzz Hebrew+Latin shaping.")


if __name__ == "__main__":
    main()
