"""Build the ALFA FORM web subsets from the shipping variable fonts.

Usage: python scripts/web_subset.py [--check]

The full distribution in fonts/variable, fonts/ttf, fonts/otf and fonts/woff2
is never modified. Subsets go to fonts/web with a manifest that records the
release, the SHA-256 of each source font and of each subset, the exact
codepoints, the kept OpenType scripts and features, and the byte size.

Two subsets per face:

* ``core``: Hebrew (letters, niqqud, marks, punctuation), Basic Latin,
  Latin-1, the Windows-1252 extras, general punctuation, the RC2 bidi and
  joiner controls, spaces, arrows, shekel, euro, trade mark and minus.
  A Hebrew-English page normally needs only this file.
* ``ext``: every other codepoint of the face outside Arabic, Cyrillic and
  Greek: Latin Extended-A/B and Additional, combining accents, Hebrew
  presentation forms, Latin ligatures and maths signs. Browsers download it
  only when the page uses one of them, through ``unicode-range``.

A third, consolidated file per face (``fonts/web/full``, with
``alfa-form-web-full.css``) holds core and ext together. It is the web
profile for content beyond Hebrew and English: Latin Extended languages,
decomposed (NFD) accents, Hebrew presentation forms. Any unicode-range split
makes a browser shape the characters of each file in separate runs, so a
split can never kern a core letter against an ext letter (``Tě``, ``ŁT``) or
attach an ext mark to a core base (``a`` + U+030C, ``u`` + U+0304), and HarfBuzz
can only compose a decomposed sequence with a precomposed glyph in the same
file. RC3 measured the alternatives (qa/rc3/web_profiles.py): adding only the
combining marks to core attaches them through GPOS instead of the composed
glyphs of the full font and leaves the ogonek unanchored on ``i``; moving all
Latin Extended into core still splits ligatures, maths and Hebrew
presentation forms and costs nearly as much as one file. So:

* ``fonts/web`` core + ext: the ALFA site profile (Hebrew and English, NFC,
  every character in core). Same layout as RC2.
* ``fonts/web/full``: one file per face, shaping identical to the full font
  for every web codepoint. Use it instead of core + ext, never with it.

Arabic, Cyrillic and Greek stay in the full distribution only: they were not
part of the RC1/RC2/RC3 design review. All layout features and the full weight
axis are kept; licence and copyright name records (IDs 0, 13, 14) are kept.

``--check`` re-subsets in memory and compares with the files on disk, then
verifies OTS, the cmap and shaping parity against the full font.
"""
import argparse
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from shared_coverage import ALL_CODEPOINTS as SHARED  # noqa: E402


def release_info():
    """VERSION and RELEASE from build.py without importing the build tools."""
    import re
    text = (ROOT / "scripts/build.py").read_text(encoding="utf8")
    return (re.search(r'^VERSION = "([^"]+)"', text, re.M).group(1),
            re.search(r'^RELEASE = "([^"]+)"', text, re.M).group(1))


VERSION, RELEASE = release_info()

OUT = ROOT / "fonts/web"
FACES = {
    "ALFAFORMDisplay": ("ALFA FORM Display", "normal", "fonts/variable/ALFAFORMDisplay[wght].ttf"),
    "ALFAFORMText": ("ALFA FORM Text", "normal", "fonts/variable/ALFAFORMText[wght].ttf"),
    "ALFAFORMText-Italic": ("ALFA FORM Text", "italic", "fonts/variable/ALFAFORMText-Italic[wght].ttf"),
}
# The two faces a Hebrew-English site needs; the italic is optional.
PRIMARY = ("ALFAFORMDisplay", "ALFAFORMText")


def spans(*items):
    codes = set()
    for item in items:
        if isinstance(item, int):
            codes.add(item)
        else:
            codes.update(range(item[0], item[1] + 1))
    return codes


CORE = spans(
    (0x0020, 0x007E), (0x00A0, 0x00FF),
    # Windows-1252 extras and spacing accents used in English copy.
    0x0131, 0x0152, 0x0153, 0x0160, 0x0161, 0x0178, 0x017D, 0x017E, 0x0192,
    0x02C6, 0x02C7, 0x02DA, 0x02DC,
    (0x0590, 0x05FF),
    (0x2000, 0x206F), 0x20AA, 0x20AC, 0x2122, (0x2190, 0x2199), 0x2212,
    0xFEFF, 0x034F,
)
# Scripts that stay in the full distribution only.
FULL_ONLY = spans((0x0370, 0x03FF), (0x0400, 0x052F), (0x0600, 0x06FF), (0x0750, 0x077F),
                  (0x08A0, 0x08FF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFE))
SCRIPTS = ["DFLT", "latn", "hebr"]
SUBSETS = {"core": CORE, "ext": "all other codepoints except " + "Greek, Cyrillic, Arabic"}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def options():
    o = subset.Options()
    o.layout_features = ["*"]
    o.layout_scripts = SCRIPTS
    o.name_IDs = ["*"]
    o.name_languages = ["*"]
    o.name_legacy = True
    o.notdef_outline = True
    o.glyph_names = False
    o.hinting = True
    o.legacy_kern = False
    o.symbol_cmap = False
    o.prune_unicode_ranges = True
    o.drop_tables = [t for t in o.drop_tables if t not in ("gasp",)]
    o.flavor = "woff2"
    return o


def codes_for(font, wanted, exclude=()):
    cmap = font.getBestCmap()
    return sorted(c for c in wanted if c in cmap and c not in exclude)


def make(source, codes):
    font = TTFont(source, recalcTimestamp=False)
    sub = subset.Subsetter(options())
    sub.populate(unicodes=codes)
    sub.subset(font)
    buf = io.BytesIO()
    font.flavor = "woff2"
    font.save(buf)
    return buf.getvalue()


def ranges(codes):
    """Compact CSS unicode-range from a sorted list of codepoints."""
    out, start, prev = [], None, None
    for c in codes:
        if start is None:
            start = prev = c
        elif c == prev + 1:
            prev = c
        else:
            out.append((start, prev))
            start = prev = c
    if start is not None:
        out.append((start, prev))
    return ", ".join(f"U+{a:04X}" if a == b else f"U+{a:04X}-{b:04X}" for a, b in out)


def filename(face, name):
    # No brackets: "[wght]" in a URL is re-encoded by some bundlers and was
    # downloaded twice in the RC1 site trial.
    if name == "full":
        return f"full/{face}-VF.woff2"
    return f"{face}-VF-{name}.woff2"


def build_all():
    plan = []
    for face, (family, style, src) in FACES.items():
        source = ROOT / src
        full = TTFont(source, recalcTimestamp=False)
        core = codes_for(full, CORE)
        ext = codes_for(full, full.getBestCmap(), exclude=set(core) | FULL_ONLY)
        for name, codes in (("core", core), ("ext", ext), ("full", sorted(set(core) | set(ext)))):
            plan.append((face, family, style, source, name, codes))
    return plan


def git(*args):
    try:
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()
    except Exception:
        return ""


def css(manifest, profile):
    rules = []
    for entry in manifest["files"]:
        if (entry["subset"] == "full") != (profile == "full"):
            continue
        url = entry["file"].split("/")[-1]
        rules.append(
            "@font-face {\n"
            f"  font-family: \"{entry['family']}\";\n"
            f"  src: url(\"./{url}\") format(\"woff2\");\n"
            f"  font-weight: 300 900;\n  font-style: {entry['style']};\n  font-display: swap;\n"
            f"  unicode-range: {entry['unicode_range']};\n}}\n")
    if profile == "full":
        what = ("one file per face, Hebrew + Latin + Latin Extended.\n"
                "   Use instead of alfa-form-web.css (core + ext), never together with it.")
    else:
        what = ("core + ext for Hebrew and English sites. No kerning or mark\n"
                "   attachment across core/ext: for Latin Extended or NFD text use full/alfa-form-web-full.css.")
    header = (f"/* ALFA FORM {VERSION} {RELEASE} web fonts: {what}\n"
              "   Generated by scripts/web_subset.py. SIL Open Font License 1.1; see OFL.txt.\n"
              "   Optional fallback metric overrides: fallback-metrics.css. */\n")
    return header + "\n".join(rules)


def write():
    OUT.mkdir(parents=True, exist_ok=True)
    files = []
    sources = {}
    for face, family, style, source, name, codes in build_all():
        data = make(source, codes)
        out = OUT / filename(face, name)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        rel = source.relative_to(ROOT).as_posix()
        sources[rel] = sha256(source.read_bytes())
        sub = TTFont(io.BytesIO(data))
        files.append({
            "file": filename(face, name), "face": face, "family": family, "style": style, "subset": name,
            "source": rel, "bytes": len(data), "sha256": sha256(data),
            "codepoints": len(codes), "glyphs": sub["maxp"].numGlyphs,
            "unicode_range": ranges(codes),
            "scripts": sorted({r.ScriptTag for r in sub["GSUB"].table.ScriptList.ScriptRecord}),
            "features": sorted({r.FeatureTag for t in ("GSUB", "GPOS")
                                for r in sub[t].table.FeatureList.FeatureRecord}),
            "axes": [(a.axisTag, a.minValue, a.defaultValue, a.maxValue) for a in sub["fvar"].axes],
        })
    primary = [f for f in files if f["face"] in PRIMARY and f["subset"] == "core"]
    manifest = {
        "product": "ALFA FORM web subsets", "version": VERSION, "release": RELEASE,
        "built_from_commit": git("rev-parse", "HEAD"),
        "worktree_clean_at_build": not git("status", "--porcelain", "--", "fonts/variable", "scripts"),
        "sources_sha256": sources,
        "subset_definitions": {"core": ranges(sorted(CORE)), "ext": SUBSETS["ext"],
                               "full": "core + ext in one file (web profile for Latin Extended and NFD text)",
                               "full_distribution_only": ranges(sorted(FULL_ONLY))},
        "profiles": {
            "site": {"css": "alfa-form-web.css", "files": "core + ext",
                     "use": "Hebrew and English in NFC with every character in core; ext only covers "
                            "rare characters, without kerning or mark attachment across files"},
            "full": {"css": "full/alfa-form-web-full.css", "files": "one file per face",
                     "use": "any web content; shaping identical to the full fonts for every web codepoint"},
        },
        "shared_rc2_codepoints": [f"U+{c:04X}" for c in SHARED],
        "kept_scripts": SCRIPTS,
        "primary_pair_core_bytes": sum(f["bytes"] for f in primary),
        "primary_pair_full_bytes": sum(f["bytes"] for f in files
                                       if f["face"] in PRIMARY and f["subset"] == "full"),
        "files": files,
        "licence": "SIL Open Font License 1.1 (OFL.txt). Name IDs 0, 13 and 14 are kept in every file.",
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    (OUT / "alfa-form-web.css").write_text(css(manifest, "site"), encoding="utf8")
    (OUT / "full/alfa-form-web-full.css").write_text(css(manifest, "full"), encoding="utf8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="verify the files on disk without writing")
    opts = parser.parse_args()
    if opts.check:
        sys.path.insert(0, str(ROOT / "qa"))
        from web_subset_check import check
        problems = check()
        for p in problems:
            print("FAIL", p)
        print("web subset check:", "FAILED" if problems else "passed")
        return 1 if problems else 0
    manifest = write()
    for f in manifest["files"]:
        print(f"{f['file']:42} {f['bytes']:>8} B  {f['codepoints']:>4} cp  {f['glyphs']:>4} glyphs")
    print("Primary pair (Display + Text core):", manifest["primary_pair_core_bytes"], "bytes")
    print("Primary pair (Display + Text full web):", manifest["primary_pair_full_bytes"], "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
