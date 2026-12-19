"""RC2 shared coverage: script-neutral glyphs that both scripts depend on.

Added on top of the inherited Rubik repertoire (885 codepoints), after the
Text recipes have run, so no Hebrew or Latin drawing is touched:

* Default-ignorable format controls (bidi marks, embeddings and isolates,
  joiners, word joiner, BOM, CGJ). They are empty and have zero advance in
  every master; shaping engines keep handling them by Unicode property, so
  Arabic joining and Hebrew mark ordering are unchanged. Having them in the
  cmap stops browsers from switching fonts mid-run (`Intl.NumberFormat`
  inserts U+200F in he-IL output).
* Unicode spaces U+2000-U+200A and U+202F. Em fractions are fixed; the
  figure space follows the tabular zero and the punctuation space the period.
* U+2010 hyphen and U+2011 non-breaking hyphen as components of the hyphen.
* U+2032/U+2033 prime and double prime from the geresh wedge raised to cap height.
* Ten arrows U+2190-U+2199 drawn from the minus stroke in both masters,
  with identical point structure (interpolation compatible). Arrows are not
  Bidi_Mirrored, so they keep their absolute direction in RTL text.

The module also supplies the TrueType `gasp` table that Rubik ships with.
"""
from math import cos, radians, sin, sqrt, tan

from fontTools.ttLib import newTable

EM = 1000
SLANT = tan(radians(12))
SLANT_ORIGIN = 230  # Rubik italic is slanted about y=230 (see geometry.py).

# Zero-width, empty, default-ignorable format characters.
CONTROLS = [0x034F, 0x200B, 0x200C, 0x200D, 0x200E, 0x200F, 0x202A, 0x202B, 0x202C,
            0x202D, 0x202E, 0x2060, 0x2066, 0x2067, 0x2068, 0x2069, 0xFEFF]
# Fixed em fractions for every master and both families.
FIXED_SPACES = {0x2000: EM // 2, 0x2001: EM, 0x2002: EM // 2, 0x2003: EM, 0x2004: 333,
                0x2005: 250, 0x2006: 167, 0x2009: 167, 0x200A: 83, 0x202F: 167}
# Spaces measured from another glyph in the same master.
TRACKING_SPACES = {0x2007: "zero.tf", 0x2008: "period"}
HYPHENS = {0x2010: "hyphen", 0x2011: "hyphen"}
PRIMES = {0x2032: 1, 0x2033: 2}
# Arrow: (rotation in degrees from the rightward arrow, double headed).
ARROWS = {0x2190: (180, False), 0x2191: (90, False), 0x2192: (0, False), 0x2193: (270, False),
          0x2194: (0, True), 0x2195: (90, True), 0x2196: (135, False), 0x2197: (45, False),
          0x2198: (315, False), 0x2199: (225, False)}

ALL_CODEPOINTS = sorted({*CONTROLS, *FIXED_SPACES, *TRACKING_SPACES, *HYPHENS, *PRIMES, *ARROWS})


def glyph_name(code):
    return "uni%04X" % code


def _masters(font):
    return {m.id: (i / (len(font.masters) - 1)) for i, m in enumerate(font.masters)}


def _master_layer(glyph, master_id):
    for layer in glyph.layers:
        if layer.layerId == master_id and layer.associatedMasterId == master_id:
            return layer
    raise KeyError(f"{glyph.name} has no layer for master {master_id}")


def _new_glyph(font, code):
    from glyphsLib.classes import GSGlyph, GSLayer
    name = glyph_name(code)
    if font.glyphs[name] is not None:
        raise ValueError(f"{name} already exists in {font.familyName}")
    glyph = GSGlyph(name)
    glyph.unicode = "%04X" % code
    font.glyphs.append(glyph)
    for master in font.masters:
        layer = GSLayer()
        layer.layerId = master.id
        layer.associatedMasterId = master.id
        layer.width = 0
        glyph.layers.append(layer)
    return glyph


def _ink(layer):
    bounds = layer.bounds
    x, y = bounds.origin.x, bounds.origin.y
    return x, y, x + bounds.size.width, y + bounds.size.height


def arrow_outline(length, stroke, arm, double=False):
    """Counter-clockwise polygon of a rightward stroked arrow centred on y=0.

    The head is a 90-degree chevron with square-cut arms whose stroke equals
    the shaft. The point count is fixed, so masters stay compatible.
    """
    x0, x1 = -length / 2, length / 2
    h, k = stroke / 2, stroke / sqrt(2)
    if arm <= h + k:
        raise ValueError("arrow head arm is shorter than its stroke")
    right = [(x1, 0), (x1 - arm, arm), (x1 - arm - k, arm - k), (x1 - h - 2 * k, h)]
    lower_right = [(x1 - h - 2 * k, -h), (x1 - arm - k, -arm + k), (x1 - arm, -arm)]
    if double:
        left = [(x0 + h + 2 * k, h), (x0 + arm + k, arm - k), (x0 + arm, arm), (x0, 0),
                (x0 + arm, -arm), (x0 + arm + k, -arm + k), (x0 + h + 2 * k, -h)]
    else:
        left = [(x0, h), (x0, -h)]
    return right + left + lower_right


def _place(points, degrees, italic, advance_from_ink, side, centre_y):
    c, s = cos(radians(degrees)), sin(radians(degrees))
    rotated = [(x * c - y * s, x * s + y * c) for x, y in points]
    lo_x = min(p[0] for p in rotated)
    hi_x = max(p[0] for p in rotated)
    lo_y = min(p[1] for p in rotated)
    hi_y = max(p[1] for p in rotated)
    width = round(hi_x - lo_x + 2 * side) if advance_from_ink else None
    dy = centre_y - (lo_y + hi_y) / 2
    placed = []
    for x, y in rotated:
        px, py = x - lo_x + side, y + dy
        if italic:
            px += SLANT * (py - SLANT_ORIGIN)
        placed.append((round(px), round(py)))
    return placed, width


def _draw_polygon(layer, points):
    from glyphsLib.classes import GSNode, GSPath
    path = GSPath()
    for x, y in points:
        path.nodes.append(GSNode((x, y), "line"))
    path.closed = True
    layer.paths.append(path)


def arrow_metrics(font, master_id):
    """Stroke, length, head arm, side bearing and math-axis centre from the minus."""
    minus = _master_layer(font.glyphs["minus"], master_id)
    x0, y0, x1, y1 = _ink(minus)
    stroke = y1 - y0
    length = (x1 - x0) + 130
    t = _masters(font)[master_id]
    arm = length * (0.36 + 0.04 * t)
    return stroke, length, arm, x0, (y0 + y1) / 2


def add_shared_glyphs(font, italic):
    """Append the shared RC2 glyphs to a Text GSFont (roman or italic)."""
    from glyphsLib.classes import GSComponent
    from glyphsLib.types import Transform
    for code in CONTROLS:
        _new_glyph(font, code)
    for code, width in FIXED_SPACES.items():
        glyph = _new_glyph(font, code)
        for layer in glyph.layers:
            layer.width = width
    for code, source in TRACKING_SPACES.items():
        glyph = _new_glyph(font, code)
        for layer in glyph.layers:
            layer.width = _master_layer(font.glyphs[source], layer.associatedMasterId).width
    for code, source in HYPHENS.items():
        glyph = _new_glyph(font, code)
        for layer in glyph.layers:
            layer.width = _master_layer(font.glyphs[source], layer.associatedMasterId).width
            layer.components.append(GSComponent(source))
    for code, count in PRIMES.items():
        glyph = _new_glyph(font, code)
        for layer in glyph.layers:
            geresh = _master_layer(font.glyphs["geresh-hb"], layer.associatedMasterId)
            x0, _, x1, y1 = _ink(geresh)
            lift = round(700 - y1)  # top of the wedge on the cap height
            ink = x1 - x0
            step = round(ink + max(40, 0.3 * ink))
            for i in range(count):
                comp = GSComponent("geresh-hb")
                dx = i * step
                # Italic: keep the raised wedge on the slanted axis.
                if italic:
                    dx += round(SLANT * lift)
                comp.transform = Transform(1, 0, 0, 1, dx, lift)
                layer.components.append(comp)
            layer.width = round(geresh.width + (count - 1) * step)
    for code, (degrees, double) in ARROWS.items():
        glyph = _new_glyph(font, code)
        for layer in glyph.layers:
            stroke, length, arm, side, centre = arrow_metrics(font, layer.associatedMasterId)
            if double:
                # Two heads need room for a visible shaft between their inner
                # junctions (h + 2k from each tip), or heavy masters read as a diamond.
                length = max(length * 1.3, 2 * (stroke / 2 + 2 * stroke / sqrt(2)) + 0.4 * length)
            points = arrow_outline(length, stroke, arm, double)
            placed, width = _place(points, degrees, italic, True, side, centre)
            _draw_polygon(layer, placed)
            layer.width = width
    return ALL_CODEPOINTS


def restore_fixed_widths(font):
    """After the Display widening, put em-fraction and tracking spaces back.

    Display scales every advance by its set width. Em fractions are absolute
    and must not scale; the figure and punctuation spaces follow the Display
    tabular zero and period of the same master.
    """
    for code, width in FIXED_SPACES.items():
        for layer in font.glyphs[glyph_name(code)].layers:
            layer.width = width
    for code, source in TRACKING_SPACES.items():
        for layer in font.glyphs[glyph_name(code)].layers:
            layer.width = _master_layer(font.glyphs[source], layer.associatedMasterId).width
    for code in CONTROLS:
        for layer in font.glyphs[glyph_name(code)].layers:
            layer.width = 0


def add_gasp(font):
    """Rubik's gasp: grid-fit and symmetric smoothing at every size."""
    if "glyf" not in font:
        return
    gasp = newTable("gasp")
    gasp.version = 1
    gasp.gaspRange = {0xFFFF: 0x000F}
    font["gasp"] = gasp
