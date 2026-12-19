"""Hebrew-only RC2 corrections, kept apart from the shared build logic.

Every function here touches Hebrew glyphs only (U+0590-05FF, the Hebrew
presentation forms and their components). The shared scripts call into this
module through short, marked hooks; nothing here changes Latin, Arabic,
Cyrillic or Greek glyphs, global metrics, names or version data.

Display (applied while scripts/display_source.py widens the Text source):

* Spacing of the redrawn Signature alef, vav and yod. RC1 kept each drawing's
  left sidebearing but never enforced its right one. The alef's diagonal
  corners grow by more than the nominal stroke offset, so its right
  sidebearing fell from +42 (300) to -37 (900) and it overlapped the
  preceding letter. Vav and yod were drawn right-aligned in Arcade's fixed
  cell, so in the narrower or wider Text cell their ink drifted from lsb -44
  at 300 to rsb 7 at 900. These three letters now take the Text letter's own
  sidebearings at each master, the convention the other Signature Hebrew
  letters (he, het, resh) already follow within a few units. Outlines are
  not altered.
* The separate leg of he is shortened in the Black master only, so the
  leg-to-roof gap stays open at 800-900 (smallest white at 900: 29 units
  in RC1, 86 now; Rubik 80).
* One Black-only kerning pair, tav then bet (DISPLAY_KERN).
* Composites built on the respaced letters (dagesh and vowel forms, the
  yod/vav ligatures) are re-anchored to the new ink.

Text and Text Italic (geometry.py hooks and text_source(), Text family only):

* Resh: rounder shoulder and counter toward Light, stem moved in (dalet/resh
  at 12-13 px). Final mem: narrower at Light (final mem/samekh). Zayin:
  wider, heavier crown at Light (vav/zayin).
* Sidebearings of he, het and bet (TEXT_SPACING).
* Anchors: italic qof bottom, shin centre (TEXT_ANCHORS).
* New composites U+05F0, U+05F1, U+05C3 (NEW_GLYPHS).

qa/reports/hebrew-rc2/REPORT.md records the evidence for every value.

RC3 (qa/reports/hebrew-rc3/REPORT.md; all three faces unless noted):

* Zayin: stem foot moved left under the unchanged head (ZAYIN_RC3), through
  geometry.py's zayin hook; Display inherits it by widening.
* Display only: nun's right sidebearing grows toward Black (DISPLAY_RSB).
* Shin + dagesh: shin's own dagesh, regular size up to 600 and smaller and
  lower toward Black, via ccmp and in FB49/FB2C/FB2D (SHIN_DAGESH).
* New: meteg U+05BD (with a qof variant), rafe U+05BF, paseq U+05C0, nun
  hafukha U+05C6 (NEW_MARKS). Cantillation is not covered.
"""
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.pointPen import PointToSegmentPen
from fontTools.pens.recordingPen import RecordingPen
from glyphsLib.types import Transform

# ---------------------------------------------------------------- helpers

def _layer_bounds(layer):
    pen = BoundsPen(None)
    point_pen = PointToSegmentPen(pen)
    for path in layer.paths:
        path.drawPoints(point_pen)
    return pen.bounds


def _rec_bounds(recording):
    pen = BoundsPen(None)
    recording.replay(pen)
    return pen.bounds


def _contours(recording):
    out, cur = [], []
    for item in recording.value:
        cur.append(item)
        if item[0] in ("closePath", "endPath"):
            out.append(cur)
            cur = []
    return out


def _join(contours):
    rec = RecordingPen()
    rec.value = [item for c in contours for item in c]
    return rec


def _map(contour, fn):
    return [(op, [fn(*p) for p in args]) for op, args in contour]


# ----------------------------------------------------------------- Display

# Signature letters respaced to the Text letter's sidebearings.
DISPLAY_RESPACE = {"alef-hb": "א", "vav-hb": "ו", "yod-hb": "י"}
# Minimum vertical gap (final units) between the he leg and the roof at the
# Black master. Rubik Black has 80; the audit acceptance floor is 70 at
# every weight. Light already measures over 200, so only Black moves.
HE_GAP_BLACK = 86
# Display-only glyph pairs in logical order (as the source's kerningLTR stores
# Hebrew pairs) -> value per master (Light, Black) in construction units;
# widen() then scales kerning by SCALE. Tav then bet: the tav's foot kick and
# the bet's heel both sit on the baseline. At 900 they come to 27 units; the
# pair opens only toward Black.
DISPLAY_KERN = {("tav-hb", "bet-hb"): (0, 9)}
# RC3: extra right sidebearing (the side facing the preceding letter in RTL),
# final units, (Light, Black). Only the advance grows: outline, anchors and
# marks stay where they are, so the gain interpolates in from 0 at Light.
# Display nun's right side is the tightest of any letter at the heavy end
# (mean white to its preceding letter 0.80 of the font mean at 900, Rubik
# 0.92), which crowds het/final mem/tav + nun at 800-900.
DISPLAY_RSB = {"nun-hb": (0, 20)}


class DisplayHebrew:
    """Collects Text geometry before widening and applies Hebrew fixes."""

    def __init__(self, font, scale):
        self.scale = scale
        # Text RC2 spacing belongs to Text; these letters are Signature
        # drawings in Display, whose cell derives from the Text advance.
        if font.userData.get(SPACING_MARK):
            _space(font, -1)
            del font.userData[SPACING_MARK]
        self.text = {}
        masters = {m.id for m in font.masters}
        for name in DISPLAY_RESPACE:
            for layer in font.glyphs[name].layers:
                if layer.layerId in masters:
                    self.text[(name, layer.layerId)] = (
                        layer.width, _layer_bounds(layer),
                        {a.name: tuple(a.position) for a in layer.anchors})
        # Composite layers built on a respaced base: Text component offsets
        # and each mark's ink centre, all in Text units. Ligatures made only
        # of respaced letters (yod-yod, vav-vav, vav-yod) are kept apart.
        self.composites, self.ligatures = {}, {}
        for glyph in font.glyphs:
            for layer in glyph.layers:
                if layer.layerId not in masters or layer.paths or not layer.components:
                    continue
                base = layer.components[0]
                if all(c.name in DISPLAY_RESPACE for c in layer.components) and len(layer.components) > 1:
                    self.ligatures[(glyph.name, layer.layerId)] = (
                        layer.width, [(c.transform[4], c.name) for c in layer.components])
                    continue
                if base.name not in DISPLAY_RESPACE:
                    continue
                marks = []
                for comp in layer.components[1:]:
                    mark = font.glyphs[comp.name].layers[layer.layerId]
                    b = _layer_bounds(mark)
                    centre = (b[0] + b[2]) / 2 if b else 0
                    marks.append((comp.name, comp.transform[4], comp.transform[5], centre))
                self.composites[(glyph.name, layer.layerId)] = (base.transform[4], marks)
        self.display_ink = {}

    def signature(self, name, layer, recording, extra, t):
        """Adjust a freshly drawn Signature master. Returns (recording, extra).

        layer still holds the Text outline and Text advance (Text units);
        recording is the Display drawing in final units; extra is the
        construction-unit advance gain added before the final SCALE.
        """
        if name == "he-hb" and t == 1:
            recording = _he_leg(recording, HE_GAP_BLACK)
        if name not in DISPLAY_RESPACE:
            return recording, extra
        width_t, box_t, _ = self.text[(name, layer.layerId)]
        lsb, rsb = box_t[0], width_t - box_t[2]
        box = _rec_bounds(recording)
        dx = lsb - box[0]
        moved = RecordingPen()
        moved.value = [(op, [(x + dx, y) for x, y in args]) for op, args in recording.value]
        advance = (box[2] - box[0]) + lsb + rsb
        self.display_ink[(name, layer.layerId)] = (lsb, box[2] - box[0] + lsb)
        # widen() sets the final advance to round((layer.width + extra) * SCALE).
        return moved, advance / self.scale - layer.width

    def _map_x(self, name, layer_id, x):
        """Text x (Text units, base origin) -> Display x (final units).

        Inside the ink the position is proportional; outside it keeps its
        distance to the nearer ink edge, widened like every inherited glyph.
        """
        _, (tl, _, tr, _), _ = self.text[(name, layer_id)]
        dl, dr = self.display_ink[(name, layer_id)]
        if x < tl:
            return dl - (tl - x) * self.scale
        if x > tr:
            return dr + (x - tr) * self.scale
        return dl + (x - tl) * (dr - dl) / (tr - tl)

    def finish(self, font):
        """Re-anchor respaced bases, rebuild their composites, add pairs."""
        ids = [m.id for m in font.masters]
        # RC3: nun hafukha mirrors the Display (Signature) nun, before the
        # nun's sidebearing gain below, so it keeps the nun's own spacing.
        if font.glyphs["nunhafukha-hb"] is not None:
            for mid in ids:
                src = _master_layer(font.glyphs["nun-hb"], mid)
                dst = _master_layer(font.glyphs["nunhafukha-hb"], mid)
                dst.width = src.width
                _mirror_paths(src, dst, src.width, False)
        for name, values in DISPLAY_RSB.items():
            gains = dict(zip((ids[0], ids[-1]), values))
            for glyph in font.glyphs:
                for layer in glyph.layers:
                    gain = gains.get(layer.layerId)
                    if not gain:
                        continue
                    comps = layer.components
                    if glyph.name == name or (not layer.paths and comps and comps[0].name == name
                                              and comps[0].transform[4] == 0):
                        layer.width += gain
        for pair, values in DISPLAY_KERN.items():
            for master_id, value in zip((ids[0], ids[-1]), values):
                table = font.kerning.setdefault(master_id, {})
                table.setdefault(pair[0], {})[pair[1]] = value
        for (name, layer_id), (_, _, anchors) in self.text.items():
            layer = font.glyphs[name].layers[layer_id]
            for anchor in layer.anchors:
                x, y = anchors[anchor.name]
                anchor.position = (round(self._map_x(name, layer_id, x)), y)
        for (gname, layer_id), (base_x, marks) in self.composites.items():
            layer = font.glyphs[gname].layers[layer_id]
            base = layer.components[0]
            base_d = round(base_x * self.scale)
            base.transform = Transform(1, 0, 0, 1, base_d, 0)
            base_layer = font.glyphs[base.name].layers[layer_id]
            layer.width = base_d + base_layer.width
            for comp, (mname, mx, my, centre) in zip(layer.components[1:], marks):
                rel = self._map_x(base.name, layer_id, mx + centre - base_x)
                comp.transform = Transform(1, 0, 0, 1, round(base_d + rel - centre * self.scale), my)
        for (gname, layer_id), (width_t, parts) in self.ligatures.items():
            # Letters follow each other at their Display advances; any white
            # the Text ligature adds between or after them is widened.
            layer = font.glyphs[gname].layers[layer_id]
            x_t_end, x_d, placed = 0, 0, {}
            for index in sorted(range(len(parts)), key=lambda i: parts[i][0]):
                x_t, name = parts[index]
                x_d += (x_t - x_t_end) * self.scale
                placed[index] = round(x_d)
                x_t_end = x_t + self.text[(name, layer_id)][0]
                x_d += font.glyphs[name].layers[layer_id].width
            for index, comp in enumerate(layer.components):
                comp.transform = Transform(1, 0, 0, 1, placed[index], 0)
            layer.width = round(x_d + (width_t - x_t_end) * self.scale)


def _he_leg(recording, gap):
    """Lower the top of the he leg (the shortest contour) to open the gap."""
    contours = _contours(recording)
    boxes = [_rec_bounds(_join([c])) for c in contours]
    leg = min(range(len(contours)), key=lambda i: boxes[i][3])
    lx0, _, lx1, ltop = boxes[leg]
    # Roof underside: lowest roof point above the leg, within its columns.
    roof = min(y for i, c in enumerate(contours) if i != leg
               for _, args in c for x, y in args
               if y > ltop and lx0 - 10 <= x <= lx1 + 10)
    if roof - ltop >= gap:
        return recording
    k = (roof - gap) / ltop
    contours[leg] = _map(contours[leg], lambda x, y: (x, y * k if y > 0 else y))
    return _join(contours)


# -------------------------------------------------------------------- Text

# Set by build.write_source: True only for the ALFA FORM Text family, so the
# archived A/B/C prototype fonts rebuild exactly as before.
ENABLED = True


def _blend(light, black, t):
    return light + (black - light) * t


# Resh shoulder at the Light master (Black stays as RC1). Keys: vertical
# drop of the outer curve, radius gain, handle positions as a fraction of
# drop/radius measured from the corner (0.357/0.32 = RC1, 0.448 = circle),
# and the inner (counter) corner: its drop and handle lengths.
RESH_LIGHT = {"drop": 300, "gain": 1.45, "c1": .5, "c2": .5,
              "idrop": 200, "ihx": 90, "ihy": 95}


def resh_shoulder(radx, t):
    """Outer and inner shoulder of resh for master t (0 Light, 1 Black).

    The RC1 drawing shares he/het's squarish superellipse corner. At 12-13 px
    the resh corner fills nearly as much as the dalet's square roof corner, so
    the two letters differ only by the roof's ~1 px projection. A rounder
    resh shoulder toward Light separates them; Black keeps the RC1 corner.
    The counter corner follows the outer curve so the stroke keeps its weight
    through the turn.
    """
    if not ENABLED:
        return 193, radx, .357, .32, 109, 25, 49
    L = RESH_LIGHT
    return (_blend(L["drop"], 193, t), radx * _blend(L["gain"], 1, t),
            _blend(L["c1"], .357, t), _blend(L["c2"], .32, t),
            _blend(L["idrop"], 109, t), _blend(L["ihx"], 25, t), _blend(L["ihy"], 49, t))


# (Light, Black) units the resh stem moves in. The right sidebearing grows by
# the same amount (RC1 49 at 300 vs Rubik 78) and the ink takes Rubik's
# narrower-than-dalet proportion.
RESH_INSET = (18, 14)
# (Light, Black) units each side of final mem moves in. Rubik's samekh is 11%
# wider than its final mem, RC1's only 6%; the sidebearings (72/63 at 300)
# also fell below samekh's, against straight-before-round spacing. Black is
# left as RC1 so the heavy counter does not shrink (Text 900: 140 units of
# inscribed white, Rubik 150).
FINALMEM_INSET = (16, 0)
# Light-master zayin crown: extra reach each side (units) and bar factor.
# Kept moderate: Text zayin is a T like dalet, so a heavier crown would trade
# vav/zayin distinctness for zayin/dalet confusion.
ZAYIN = {"edge": 20, "head": 1.4}


def resh_inset(t):
    """Move the resh stem inward; the advance is unchanged, so the right
    sidebearing grows by the same amount and the ink narrows."""
    return _blend(RESH_INSET[0], RESH_INSET[1], t) if ENABLED else 0


def finalmem_box(l, r, t):
    """Narrow the final mem inside its advance (both sidebearings grow)."""
    inset = _blend(FINALMEM_INSET[0], FINALMEM_INSET[1], t) if ENABLED else 0
    return l + inset, r - inset


def zayin_head(edge, bar, t):
    """Return (edge inset, head bar thickness) for the zayin crown."""
    if not ENABLED:
        return edge, bar
    return edge - _blend(ZAYIN["edge"], 0, t), bar * _blend(ZAYIN["head"], 1, t)


# RC3 zayin (vav/zayin and zayin/dalet at 12-14 px). RC2's zayin was a
# symmetric T whose right projection (114 units at 400) equals the dalet
# roof's, so at small sizes it read as a short dalet, and its symmetric head
# gave vav (head to the left only) little to differ from. Rubik sets the stem
# foot left of the head centre (overhangs 84/113 at 391). RC3 keeps the RC2
# head (reach, thickness, chamfered tips) and the advance, and moves the stem
# foot left: overhangs (left/right of the stem, Text) 115/114 -> 90/139 at
# 400 and 83/83 -> 74/92 at 900; Display 530 117/118 -> 95/140.
# Three variants were built and compared at 12-16 px and on large proofs
# (qa/reports/hebrew-rc3/REPORT.md): "offset" (selected), "bracket" (offset
# plus a straight right-side bracket under the head) and "neck" (Rubik-like
# bent neck, drawn in straight segments). Values are (Light, Black) units.
ZAYIN_VARIANTS = {
    "rc2": None,
    "offset": {"shift": (30, 10)},
    "offset20": {"shift": (20, 8)},
    "offset40": {"shift": (40, 12)},
    "bracket": {"shift": (24, 8), "bracket": ((34, 26), (64, 60))},
    "neck": {"shift": (34, 12), "neck": ((40, 20), (120, 100))},
}
# Release value. qa/hebrew_rc3_variants.py rebinds this to rebuild the others.
ZAYIN_RC3 = ZAYIN_VARIANTS["offset"]


def zayin_outline(width, l, r, h, edge, tip, head, t):
    """Zayin polygon (LTR drawing coordinates, before the italic slant)."""
    v = ZAYIN_RC3 if ENABLED else None
    top = h - head
    if not v:
        return [(l, 0), (r, 0), (r, top), (width - edge - tip, top), (width - edge, h),
                (edge, h), (edge + tip, top), (l, top)]
    s = _blend(*v["shift"], t)
    l, r = l - s, r - s
    right_side, left_side = [(r, top)], [(l, top)]
    if "bracket" in v:
        (dxl, dxb), (dyl, dyb) = v["bracket"]
        dx, dy = _blend(dxl, dxb, t), _blend(dyl, dyb, t)
        right_side = [(r, top - dy), (r + dx, top)]
    if "neck" in v:
        (jl, jb), (dyl, dyb) = v["neck"]
        j, dy = _blend(jl, jb, t), _blend(dyl, dyb, t)
        right_side = [(r, top - dy), (r + j, top)]
        left_side = [(l + j, top), (l, top - dy)]
    return ([(l, 0), (r, 0)] + right_side + [(width - edge - tip, top), (width - edge, h),
            (edge, h), (edge + tip, top)] + left_side)


# Text spacing, final Text units, ((left, right) at Light, (left, right) at
# Black); left/right are the LTR sidebearings (left faces the following
# letter in RTL). Values are the measured shortfall against Rubik's own
# rhythm (mean white per letter over all 27x27 pairs, qa/hebrew_metrics.py):
# he and het lost 25-30% of Rubik's sidebearings to the wider Signature
# roof; bet's right side is open above its heel (+37 units of white against
# Rubik's +2), so its heel side closes a little. Outlines are unchanged.
TEXT_SPACING = {
    "het-hb": ((20, 18), (14, 14)),
    "he-hb": ((14, 18), (2, 16)),
    "bet-hb": ((0, -12), (0, -6)),
}


def _space(font, sign):
    """Apply (sign 1) or remove (sign -1) TEXT_SPACING on a GSFont."""
    black = font.masters[-1].id
    def deltas(name, layer):
        light, heavy = TEXT_SPACING[name]
        dl, dr = heavy if layer.associatedMasterId == black else light
        return sign * dl, sign * dr
    for name in TEXT_SPACING:
        for layer in font.glyphs[name].layers:
            dl, dr = deltas(name, layer)
            for path in layer.paths:
                for node in path.nodes:
                    node.position = (node.position.x + dl, node.position.y)
            for anchor in layer.anchors:
                anchor.position = (anchor.position[0] + dl, anchor.position[1])
            layer.width += dl + dr
    for glyph in font.glyphs:
        for layer in glyph.layers:
            comps = layer.components
            if layer.paths or not comps or comps[0].name not in TEXT_SPACING or comps[0].transform[4] != 0:
                continue
            dl, dr = deltas(comps[0].name, layer)
            layer.width += dl + dr
            for comp in comps[1:]:
                a, b, c, e, x, y = comp.transform
                comp.transform = Transform(a, b, c, e, x + dl, y)


SPACING_MARK = "com.alfaform.hebrewTextSpacing"

# Mark anchors, Text units, (Light, Black) x shift per style. GPOS mark
# attachment is generated from these anchors; composites built on the base
# with an explicit mark component get the same shift on that component.
# * Italic qof, bottom: hataf vowels met the slanted leg at every weight
#   (overlap 79 units at 300, 264 at 900, rendered ink). The shift restores
#   the upright clearance (24 at 300, >= 8 at 900).
# * Shin, center (dagesh): at 700 the dagesh came within 4 (italic) to 8
#   (upright) units of the arms; the clearance peaks about 8-12 units right.
#   At 900 no position clears the arms (also true of Rubik), see the report.
TEXT_ANCHORS = {
    ("qof-hb", "bottom"): {"italic": (56, 72)},
    ("shin-hb", "center"): {"roman": (0, 8), "italic": (0, 12)},
}
MARK_FOR_ANCHOR = {"center": "dagesh-hb", "bottom": None}


def _anchors(font, italic):
    black = font.masters[-1].id
    style = "italic" if italic else "roman"
    for (name, anchor_name), styles in TEXT_ANCHORS.items():
        if style not in styles:
            continue
        light, heavy = styles[style]
        for layer in font.glyphs[name].layers:
            dx = heavy if layer.associatedMasterId == black else light
            for anchor in layer.anchors:
                if anchor.name == anchor_name:
                    anchor.position = (anchor.position[0] + dx, anchor.position[1])
        mark = MARK_FOR_ANCHOR.get(anchor_name)
        if not mark:
            continue
        for glyph in font.glyphs:
            for layer in glyph.layers:
                comps = layer.components
                if layer.paths or not comps or comps[0].name != name:
                    continue
                dx = heavy if layer.associatedMasterId == black else light
                for comp in comps[1:]:
                    if comp.name == mark:
                        a, b, c, e, x, y = comp.transform
                        comp.transform = Transform(a, b, c, e, x + dx, y)


# Missing Hebrew-block characters that can be built from existing glyphs
# without new drawing or new mark-positioning rules: name -> (unicode,
# components in visual order, left to right). Yiddish double vav and vav yod
# follow the existing double yod (U+05F2); sof pasuq is the colon form.
NEW_GLYPHS = {
    "vavvav-hb": ("05F0", ["vav-hb", "vav-hb"]),
    "vavyod-hb": ("05F1", ["yod-hb", "vav-hb"]),
    "sofpasuq-hb": ("05C3", ["colon"]),
}


def _add_glyphs(font):
    from glyphsLib.classes import GSComponent, GSGlyph, GSLayer
    for name, (code, parts) in NEW_GLYPHS.items():
        if font.glyphs[name] is not None:
            continue
        glyph = GSGlyph(name)
        glyph.unicode = code
        font.glyphs.append(glyph)
        for master in font.masters:
            layer = GSLayer()
            layer.layerId = layer.associatedMasterId = master.id
            x = 0
            for part in parts:
                layer.components.append(GSComponent(part, offset=(x, 0)))
                x += font.glyphs[part].layers[master.id].width
            layer.width = x
            glyph.layers.append(layer)


# RC3, shin + dagesh at the heavy end. The dagesh sits in the slot between
# shin's left and middle arms. That slot narrows with weight (Text, 292 units
# up: 127 at 700, 85 at 900) faster than the dagesh grows (89 -> 103), so from
# 750-800 the dot met both arms and at 900 it filled the slot (overlap 22
# units Text, 27 Display, 18 Italic; Rubik 24). No anchor position clears a
# full-size dot. Shin therefore takes its own dagesh whose Black master is
# SCALE x the regular one (about the dot's centre) and DROP units lower,
# where the slot is wider: the dot keeps about its Light size instead of
# growing. Light and an intermediate layer at FULL_UNTIL equal the regular
# dagesh, so 300-600 match RC2 (within 0.4 unit of rounding; Italic 0.8).
# Applied through ccmp (shin, any marks, dagesh) and in the precomposed
# FB49/FB2C/FB2D; other letters keep the regular dagesh.
SHIN_DAGESH = {"scale": .62, "drop": 10, "full_until": 600}
SHIN_DAGESH_GLYPH = "dagesh-hb.shin"
SHIN_DAGESH_FEA = """
# Hebrew RC3 (scripts/hebrew.py): shin takes its own dagesh; vowels and dots
# between shin and dagesh are skipped by the mark filtering set.
lookup ccmp_hebrew_shin_dagesh {
	lookupflag UseMarkFilteringSet [dagesh-hb];
	sub shin-hb dagesh-hb' by dagesh-hb.shin;
} ccmp_hebrew_shin_dagesh;
# feaLib carries a lookup block's flag on to the following lookups.
lookupflag 0;
"""


def _shin_dagesh(font, italic):
    from math import radians, tan
    from glyphsLib.classes import GSAnchor, GSGlyph, GSLayer
    if font.glyphs[SHIN_DAGESH_GLYPH] is not None:
        return
    src = font.glyphs["dagesh-hb"]
    glyph = GSGlyph(SHIN_DAGESH_GLYPH)
    # GDEF class (mark) and production name (uni05BC.shin) follow from the
    # dagesh-hb base name; the explicit category only documents it.
    glyph.category, glyph.subCategory = "Mark", "Nonspacing"
    font.glyphs.append(glyph)
    black = font.masters[-1].id
    slant = tan(radians(12)) if italic else 0
    for layer in src.layers:
        if layer.layerId != layer.associatedMasterId:
            continue
        new = GSLayer()
        new.layerId = new.associatedMasterId = layer.associatedMasterId
        new.width = layer.width
        glyph.layers.append(new)
        for path in layer.paths:
            new.paths.append(path.clone())
        for anchor in layer.anchors:
            new.anchors.append(GSAnchor(anchor.name, tuple(anchor.position)))
        if layer.associatedMasterId != black:
            continue
        b = _layer_bounds(layer)
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        k, dy = SHIN_DAGESH["scale"], -SHIN_DAGESH["drop"]
        for path in new.paths:
            for node in path.nodes:
                x, y = node.position.x, node.position.y
                node.position = (round(cx + (x - cx) * k + dy * slant), round(cy + (y - cy) * k + dy))
    # Intermediate (brace) layer equal to the regular dagesh at FULL_UNTIL, so
    # every weight up to it is unchanged and the dot shrinks only above it.
    design = font.customParameters["Axis Mappings"]["wght"][str(SHIN_DAGESH["full_until"])]
    lo, hi = font.masters[0].axes[0], font.masters[-1].axes[0]
    t = (design - lo) / (hi - lo)
    light, heavy = (next(l for l in src.layers if l.layerId == m.id) for m in (font.masters[0], font.masters[-1]))
    brace = GSLayer()
    brace.associatedMasterId = font.masters[0].id
    brace.attributes["coordinates"] = [design]
    brace.name = "{%g}" % design
    brace.width = 0
    glyph.layers.append(brace)
    for pl, ph in zip(light.paths, heavy.paths):
        path = pl.clone()
        for node, nl, nh in zip(path.nodes, pl.nodes, ph.nodes):
            node.position = (round(_blend(nl.position.x, nh.position.x, t)),
                             round(_blend(nl.position.y, nh.position.y, t)))
        brace.paths.append(path)
    for al, ah in zip(light.anchors, heavy.anchors):
        brace.anchors.append(GSAnchor(al.name, (round(_blend(al.position[0], ah.position[0], t)),
                                                round(_blend(al.position[1], ah.position[1], t)))))
    for name in ("shindagesh-hb", "shindageshshindot-hb", "shindageshsindot-hb"):
        for layer in font.glyphs[name].layers:
            for comp in layer.components:
                if comp.name == "dagesh-hb":
                    comp.name = SHIN_DAGESH_GLYPH
    # Right after the source's own Hebrew dagesh ligatures and before any
    # script statement, so the lookup is registered for every language system.
    ccmp = next(f for f in font.features if f.name == "ccmp")
    anchor = "} ccmp_Other_3;"
    assert anchor in ccmp.code, "ccmp layout changed upstream"
    ccmp.code = ccmp.code.replace(anchor, anchor + "\n" + SHIN_DAGESH_FEA, 1)


# RC3, missing Hebrew points and punctuation, each built from an existing
# glyph of the same source so it inherits its stroke, corners and slant.
# Coordinates are worked out upright and slanted like every Rubik Italic
# mark (x += tan 12deg * (y - 230)); the roman slant is 0.
# * meteg U+05BD: vertical bar over sheva's height, patah's thickness x
#   METEG_WIDTH. Attaches to the letter's bottom anchor; after a below
#   vowel it sits to the vowel's left at tsere's dot spacing through a
#   Hebrew-only mark-to-mark anchor ("meteg"), so the two never meet.
#   HarfBuzz orders the cluster base, dagesh, vowel, meteg.
# * rafe U+05BF: patah's bar at RAFE_LENGTH of its length, at holam height,
#   on the letters' top anchor (unused by any other Hebrew mark).
# * paseq U+05C0: the vertical-bar stroke between PASEQ_SPAN, bar advance.
# * nun hafukha U+05C6: the nun mirrored as concrete reversed contours (a
#   reflected component behaves differently across rasterisers, see the
#   Arabic eight in build.py). Display mirrors its own Signature nun.
# Not built: the cantillation marks U+0591-05AF and U+05C4/05C5 (upper and
# lower dot), which need per-mark stacking rules; see the RC3 report.
METEG_WIDTH = .8
RAFE_LENGTH = .75
PASEQ_SPAN = (-20, 620)
BELOW_VOWELS = ("sheva-hb", "hatafsegol-hb", "hatafpatah-hb", "hatafqamats-hb", "hiriq-hb",
                "tsere-hb", "segol-hb", "patah-hb", "uni05B8", "qubuts-hb", "qamatsqatan-hb")
NEW_MARKS = {"meteg-hb": "05BD", "rafe-hb": "05BF", "paseq-hb": "05C0", "nunhafukha-hb": "05C6"}
_SLOPE = 0.21255656167002213  # tan(12 deg)
# Qof's leg descends on the left, where meteg goes; after qof the meteg takes
# the vowel's right side instead (uni05BD.right, own mark-to-mark anchor).
METEG_RIGHT = "uni05BD.right"
METEG_FEA = """
# Hebrew RC3 (scripts/hebrew.py): meteg after qof sits right of the vowel.
lookup ccmp_hebrew_meteg_qof {
	lookupflag UseMarkFilteringSet [meteg-hb];
	sub qof-hb meteg-hb' by uni05BD.right;
} ccmp_hebrew_meteg_qof;
# feaLib carries a lookup block's flag on to the following lookups.
lookupflag 0;
"""


def _slanters(italic):
    s = _SLOPE if italic else 0
    return (lambda x, y: (x - s * (y - 230), y)), (lambda x, y: (x + s * (y - 230), y))


def _master_layer(glyph, master_id):
    return next(l for l in glyph.layers if l.layerId == master_id)


def _path_boxes(layer, unslant):
    out = []
    for path in layer.paths:
        pts = [unslant(n.position.x, n.position.y) for n in path.nodes]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        out.append((min(xs), min(ys), max(xs), max(ys)))
    return out


def _new_glyph(font, name, code, category=None):
    from glyphsLib.classes import GSGlyph
    glyph = GSGlyph(name)
    if code:
        glyph.unicode = code
    if category:
        glyph.category, glyph.subCategory = category
    font.glyphs.append(glyph)
    return glyph


def _mirror_paths(src_layer, dst_layer, width, italic):
    """Mirror src_layer's outlines inside width, as reversed contours."""
    unslant, slant = _slanters(italic)
    dst_layer.paths = []
    for path in src_layer.paths:
        new = path.clone()
        for node in new.nodes:
            x, y = unslant(node.position.x, node.position.y)
            node.position = tuple(round(v) for v in slant(width - x, y))
        new.reverse()
        dst_layer.paths.append(new)


def _new_marks(font, italic):
    from glyphsLib.classes import GSAnchor, GSLayer
    from geometry import polygon
    if font.glyphs["meteg-hb"] is not None:
        return
    unslant, slant = _slanters(italic)
    black = font.masters[-1].id
    glyphs = {name: _new_glyph(font, name, code, ("Mark", "Nonspacing") if name in ("meteg-hb", "rafe-hb") else None)
              for name, code in NEW_MARKS.items()}
    glyphs[METEG_RIGHT] = _new_glyph(font, METEG_RIGHT, None, ("Mark", "Nonspacing"))
    ccmp = next(f for f in font.features if f.name == "ccmp")
    # After the shin block; METEG_FEA sets its own flag and resets it.
    anchor = "} ccmp_hebrew_shin_dagesh;"
    assert anchor in ccmp.code, "shin lookup missing"
    ccmp.code = ccmp.code.replace(anchor, anchor + "\n" + METEG_FEA, 1)
    for master in font.masters:
        mid = master.id
        t = 1 if mid == black else 0

        def layer_for(name, width=0):
            layer = GSLayer()
            layer.layerId = layer.associatedMasterId = mid
            layer.width = width
            glyphs[name].layers.append(layer)
            return layer

        # meteg
        sheva = _path_boxes(_master_layer(font.glyphs["sheva-hb"], mid), unslant)
        patah = _path_boxes(_master_layer(font.glyphs["patah-hb"], mid), unslant)[0]
        tsere = sorted(_path_boxes(_master_layer(font.glyphs["tsere-hb"], mid), unslant))
        gap = tsere[1][0] - tsere[0][2]
        w = (patah[3] - patah[1]) * METEG_WIDTH
        y0, y1 = min(b[1] for b in sheva), max(b[3] for b in sheva)
        cx = sum((b[0] + b[2]) / 2 for b in sheva) / len(sheva)
        layer = layer_for("meteg-hb")
        corners = [slant(x, y) for x, y in ((cx - w / 2, y0), (cx + w / 2, y0), (cx + w / 2, y1), (cx - w / 2, y1))]
        polygon(layer.getPen(), corners, w * .25)
        for path in layer.paths:
            for node in path.nodes:
                node.position = (round(node.position.x), round(node.position.y))
        for name in ("_bottom", "_meteg"):
            layer.anchors.append(GSAnchor(name, tuple(round(v) for v in slant(cx, 0))))
        # The qof variant: same drawing, attached on the vowel's right side.
        right = layer_for(METEG_RIGHT)
        for path in layer.paths:
            right.paths.append(path.clone())
        for name in ("_bottom", "_metegright"):
            right.anchors.append(GSAnchor(name, tuple(round(v) for v in slant(cx, 0))))
        for vname in BELOW_VOWELS:
            vlayer = _master_layer(font.glyphs[vname], mid)
            if vlayer.paths:
                boxes = _path_boxes(vlayer, unslant)
            else:  # composite vowels (hataf): measure the components
                boxes = [(b[0] + c.transform[4], b[1], b[2] + c.transform[4], b[3]) for c in vlayer.components
                         for b in _path_boxes(_master_layer(font.glyphs[c.name], mid), unslant)]
            left, rgt = min(b[0] for b in boxes), max(b[2] for b in boxes)
            vlayer.anchors.append(GSAnchor("meteg", tuple(round(v) for v in slant(left - gap - w / 2, 0))))
            vlayer.anchors.append(GSAnchor("metegright", tuple(round(v) for v in slant(rgt + gap + w / 2, 0))))
        # rafe
        plyr = _master_layer(font.glyphs["patah-hb"], mid)
        holam = _path_boxes(_master_layer(font.glyphs["holam-hb"], mid), unslant)[0]
        pcx = (patah[0] + patah[2]) / 2
        cut = (patah[2] - patah[0]) * (1 - RAFE_LENGTH) / 2
        dy = holam[1] - patah[1]
        layer = layer_for("rafe-hb")
        for path in plyr.paths:
            new = path.clone()
            for node in new.nodes:
                x, y = unslant(node.position.x, node.position.y)
                x += -cut if x > pcx else cut
                node.position = tuple(round(v) for v in slant(x, y + dy))
            layer.paths.append(new)
        layer.anchors.append(GSAnchor("_top", tuple(round(v) for v in slant(pcx, 415))))
        # paseq
        blyr = _master_layer(font.glyphs["bar"], mid)
        bb = _path_boxes(blyr, unslant)[0]
        bmid = (bb[1] + bb[3]) / 2
        layer = layer_for("paseq-hb", blyr.width)
        for path in blyr.paths:
            new = path.clone()
            for node in new.nodes:
                x, y = unslant(node.position.x, node.position.y)
                y += (PASEQ_SPAN[1] - bb[3]) if y > bmid else (PASEQ_SPAN[0] - bb[1])
                node.position = tuple(round(v) for v in slant(x, y))
            layer.paths.append(new)
        # nun hafukha
        nlyr = _master_layer(font.glyphs["nun-hb"], mid)
        layer = layer_for("nunhafukha-hb", nlyr.width)
        _mirror_paths(nlyr, layer, nlyr.width, italic)


def text_source(font, italic):
    """Hebrew RC2 corrections on a freshly written Text source (roman and
    italic). Letterform changes live in geometry.py's Hebrew branches and
    read their parameters from this module."""
    if not ENABLED:
        return
    _space(font, 1)
    font.userData[SPACING_MARK] = 1
    _anchors(font, italic)
    _add_glyphs(font)
    _shin_dagesh(font, italic)  # RC3
    _new_marks(font, italic)  # RC3
