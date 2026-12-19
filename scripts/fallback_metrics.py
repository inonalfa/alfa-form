"""Measure fallback-font metric overrides for ALFA FORM web use.

Usage: python scripts/fallback_metrics.py [--heebo-hebrew PATH --heebo-latin PATH]

During `font-display: swap` the page first lays out in a fallback face, then
reflows when ALFA FORM arrives. CSS `size-adjust`, `ascent-override`,
`descent-override` and `line-gap-override` on a local fallback face make the
two layouts close, which reduces layout shift. This script measures them.

Method: every sample is shaped with HarfBuzz (kerning on) in ALFA FORM at a
given weight and in the fallback. size-adjust is the ratio of total advance;
the vertical overrides are ALFA FORM's typographic ascender, descender and
line gap divided by size-adjust (the browser multiplies them back). Hebrew
and Latin are measured separately because a single ratio cannot fit both;
the generated CSS uses two `unicode-range` faces per fallback family.

Both faces carry an explicit, disjoint `unicode-range` taken from the web
subsets (fonts/web/manifest.json): Hebrew codepoints for the Hebrew face,
every other ALFA FORM web codepoint for the Latin face. RC2 left the Latin
face without a range; declared last, it then won for Hebrew too, so the
Hebrew values never applied. The ranges also keep Arial from standing in for
a character ALFA FORM does not draw: such a character goes on to the next
family of the stack, exactly as without the fallback faces.

The faces are optional. If a browser cannot resolve `local()` (Playwright
WebKit on Windows rejects "Arial Bold"), the face is skipped and the next
family of the stack applies; lab/rc3-web-qa.cjs checks this.

The values are recommendations from measured widths. They are not a site
test; scripts/../lab/rc2-qa.cjs checks them in browsers on sample copy.
"""
import argparse
import hashlib
import json
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "fonts/web"
SAMPLES = {
    "hebrew": [
        "אנחנו מתכננים ובונים מערכות דיגיטליות שמתאימות לאופן שבו העסק שלכם עובד בפועל.",
        "הצוות שלנו מלווה את התהליך מהאפיון הראשון ועד ההטמעה, עם תאריך יעד ברור ותקציב מוגדר מראש.",
        "פחות מורכבות. יותר אפשרויות. מבינים, מתכננים, בונים ומטמיעים — צעד אחר צעד.",
        "שירותי ייעוץ, פיתוח ואוטומציה לעסקים קטנים ובינוניים בישראל.",
    ],
    "latin": [
        "We design and build digital systems that fit the way your business actually works.",
        "Our team stays with you from the first brief to rollout, with a clear date and an agreed budget.",
        "Less complexity. More options. Understand, plan, build and deliver, one step at a time.",
        "Consulting, development and automation for small and mid-sized companies.",
    ],
}
HEBREW_BLOCKS = ((0x0590, 0x05FF), (0xFB1D, 0xFB4F))
HEBREW_EXTRA = {0x20AA}


def web_ranges():
    """Disjoint Hebrew and other ranges from the web subsets' codepoints."""
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import web_subset
    manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf8"))
    codes = set()
    for entry in manifest["files"]:
        if entry["face"] in web_subset.PRIMARY:
            for part in entry["unicode_range"].split(", "):
                a, _, b = part[2:].partition("-")
                codes.update(range(int(a, 16), int(b or a, 16) + 1))
    hebrew = {c for c in codes if c in HEBREW_EXTRA or any(a <= c <= b for a, b in HEBREW_BLOCKS)}
    return web_subset.ranges(sorted(hebrew)), web_subset.ranges(sorted(codes - hebrew))
FACES = {
    "text": ("ALFA FORM Text", "fonts/variable/ALFAFORMText[wght].ttf", (400, 600)),
    "display": ("ALFA FORM Display", "fonts/variable/ALFAFORMDisplay[wght].ttf", (530,)),
}
SYSTEM = {
    "Arial": "C:/Windows/Fonts/arial.ttf",
    "Arial Bold": "C:/Windows/Fonts/arialbd.ttf",
    "Segoe UI": "C:/Windows/Fonts/segoeui.ttf",
    "Segoe UI Semibold": "C:/Windows/Fonts/seguisb.ttf",
}


def width(blob, text, weight=None):
    face = hb.Face(blob)
    font = hb.Font(face)
    if weight is not None:
        font.set_variations({"wght": weight})
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True})
    return sum(p.x_advance for p in buf.glyph_positions) / face.upem


def covered(paths, texts):
    cmaps = [TTFont(p, fontNumber=0).getBestCmap() for p in paths]
    return all(any(ord(c) in m for m in cmaps) for t in texts for c in t)


def width_runs(paths, text):
    """Width with per-character fallback across files, as a browser would."""
    cmaps = [TTFont(p, fontNumber=0).getBestCmap() for p in paths]
    blobs = [Path(p).read_bytes() for p in paths]
    total, run, owner = 0.0, "", None
    for ch in text:
        idx = next(i for i, m in enumerate(cmaps) if ord(ch) in m)
        if owner is not None and idx != owner:
            total += width(blobs[owner], run)
            run = ""
        owner = idx
        run += ch
    return total + (width(blobs[owner], run) if run else 0)


def measure(fallbacks):
    results = []
    for key, (family, path, weights) in FACES.items():
        src = ROOT / path
        blob = src.read_bytes()
        font = TTFont(src)
        os2, upem = font["OS/2"], font["head"].unitsPerEm
        use_typo = bool(os2.fsSelection & (1 << 7))
        asc, desc, gap = ((os2.sTypoAscender, -os2.sTypoDescender, os2.sTypoLineGap) if use_typo else
                          (font["hhea"].ascent, -font["hhea"].descent, font["hhea"].lineGap))
        for weight in weights:
            for name, fpaths in fallbacks.items():
                fpaths = [fpaths] if isinstance(fpaths, str) else list(fpaths)
                row = {"face": key, "family": family, "weight": weight, "fallback": name,
                       "fallback_sha256": [hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16] for p in fpaths],
                       "scripts": {}}
                for script, texts in SAMPLES.items():
                    if not covered(fpaths, texts):
                        continue
                    a = sum(width(blob, t, weight) for t in texts)
                    b = sum(width_runs(fpaths, t) for t in texts)
                    size = a / b
                    row["scripts"][script] = {
                        "alfa_em": round(a, 3), "fallback_em": round(b, 3),
                        "size_adjust": round(100 * size, 2),
                        "ascent_override": round(100 * asc / upem / size, 2),
                        "descent_override": round(100 * desc / upem / size, 2),
                        "line_gap_override": round(100 * gap / upem / size, 2),
                    }
                if row["scripts"]:
                    results.append(row)
    return results


# Recommended faces: (family, ALFA face, measured weight, fallback, CSS weight range).
PLAN = [("ALFA FORM Text Fallback", "text", 400, "Arial", ("Arial", "ArialMT"), "300 549"),
        ("ALFA FORM Text Fallback", "text", 600, "Arial Bold", ("Arial Bold", "Arial-BoldMT"), "550 900"),
        ("ALFA FORM Display Fallback", "display", 530, "Arial Bold", ("Arial Bold", "Arial-BoldMT"), "300 900")]


def css(rows):
    out = ["/* ALFA FORM fallback metric overrides (measured by scripts/fallback_metrics.py).",
           "   Stack: font-family: \"ALFA FORM Text\", \"ALFA FORM Text Fallback\", sans-serif;",
           "   Weight ranges stop the browser from synthesising bold on the fallback.",
           "   Hebrew and Latin faces have disjoint unicode-ranges limited to the characters",
           "   ALFA FORM web files draw, so order does not matter and Arial never replaces",
           "   the next family for a character ALFA FORM lacks. Optional: if local() fails",
           "   (Arial missing, or WebKit rejecting the name) the face is skipped and the next",
           "   family applies. Arial ships with Windows, macOS and iOS; not with Android/Linux.",
           "   Recommendations from shaped sample widths; browser-checked in lab/rc3-web-qa.cjs. */"]
    hebrew_range, latin_range = web_ranges()
    index = {(r["face"], r["weight"], r["fallback"]): r for r in rows}
    for family, face, weight, fallback, local, weights in PLAN:
        row = index.get((face, weight, fallback))
        if not row:
            continue
        for script, rng in (("hebrew", hebrew_range), ("latin", latin_range)):
            m = row["scripts"].get(script)
            if not m:
                continue
            out.append("@font-face {")
            out.append(f"  font-family: \"{family}\";")
            out.append("  src: " + ", ".join(f'local("{n}")' for n in local) + ";")
            out.append(f"  font-weight: {weights};")
            out.append("  font-style: normal;")
            out.append(f"  unicode-range: {rng};")
            for prop in ("size_adjust", "ascent_override", "descent_override", "line_gap_override"):
                out.append(f"  {prop.replace('_', '-')}: {m[prop]}%;")
            out.append(f"  /* measured: {family.split()[2]} {weight} vs {fallback}, {script} sample */")
            out.append("}")
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--heebo-hebrew")
    parser.add_argument("--heebo-latin")
    opts = parser.parse_args()
    fallbacks = {k: v for k, v in SYSTEM.items() if Path(v).exists()}
    rows = measure(fallbacks)
    heebo = {}
    if opts.heebo_hebrew and opts.heebo_latin:
        # The site serves Heebo as two unicode-range files; measure them together.
        heebo["Heebo (site subsets)"] = (opts.heebo_hebrew, opts.heebo_latin)
    if heebo:
        # Heebo is variable; measured at its default instance (weight 400).
        rows += measure(heebo)
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"method": __doc__.split("\n\n")[2], "samples": SAMPLES, "rows": rows}
    (OUT / "fallback-metrics.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    (OUT / "fallback-metrics.css").write_text(css(rows), encoding="utf8")
    for row in rows:
        for script, m in row["scripts"].items():
            print(f"{row['face']:8}{row['weight']:>4} {row['fallback']:28} {script:7} size-adjust {m['size_adjust']:6}%"
                  f"  ascent {m['ascent_override']:6}%  descent {m['descent_override']:6}%")


if __name__ == "__main__":
    main()
