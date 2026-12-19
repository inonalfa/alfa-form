"""Derive the editable ALFA FORM Display source from the Text source.

Display is the approved Arcade Signature construction on the Text family's
skeleton. Every Text glyph is widened by SCALE with stroke compensation, so
vertical stems keep the Text weight. The 47 Signature drawings are drawn once
at their reviewed colour and offset into the Light and Black masters. The
offsets are calibrated to the Text master stems, so equal nominal weights
have matching colour in both families. Node offsets keep the point structure
identical in both masters, which makes them interpolation compatible.

The reviewed Signature drawing (static 700 study, commit 9699fe4) lies at
t = NATIVE_T on the Light-Black interpolation, which is about weight 515.
"""
from math import hypot
from pathlib import Path
import sys

from fontTools.pens.areaPen import AreaPen
from fontTools.pens.boundsPen import ControlBoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.pointPen import PointToSegmentPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from glyphsLib.types import Transform

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "display"))
from recipes import arcade_signature as signature  # noqa: E402
from recipes import refinement  # noqa: E402
from recipes import weighted  # noqa: E402
from recipes import latin_rc2  # noqa: E402  (Latin-only RC2 repairs)
sys.path.insert(0, str(ROOT / "scripts"))
from stems import thinnest  # noqa: E402
import hebrew  # noqa: E402  (Hebrew-only RC2 hooks, see scripts/hebrew.py)

SCALE = 1.12
# Display master stems (final units) at Light and Black. Text measures 60 and
# 240; Display is wider, so at equal stems it reads 5-10% lighter. These
# targets were raised after the density comparison in qa/regression.py.
# Signature stems are 123 construction units, 138 after widening.
STEM = {0: 66, 1: 246}
BAR = {0: 63, 1: 172}
NATIVE_STEM, NATIVE_BAR = 123, 105
NATIVE_T = (NATIVE_STEM * SCALE - STEM[0]) / (STEM[1] - STEM[0])
# Sidebearing ratio of Text n at each master, relative to the native colour.
SIDE = {0: 78 / 64, 1: 44 / 64}
# Compensate the horizontal stretch on untouched Text outlines (per side).
COMP = {t: STEM[t] * (1 - 1 / SCALE) / 2 for t in (0, 1)}


def _unit(dx, dy):
    length = hypot(dx, dy)
    return (dx / length, dy / length) if length > 1e-9 else None


def _contours(recording):
    """Split a recording into contours of (on-curve point, segment) records."""
    contours, current = [], None
    for op, args in recording.value:
        if op == "moveTo":
            current = {"start": args[0], "segs": []}
        elif op in ("lineTo", "curveTo", "qCurveTo"):
            current["segs"].append((op, list(args)))
        elif op in ("closePath", "endPath"):
            contours.append(current)
    return contours


def _tangents(contour):
    """Incoming/outgoing unit tangents for every on-curve node."""
    pts = [contour["start"]] + [seg[1][-1] for seg in contour["segs"]]
    # The final segment ends at the start point (closed contour).
    if pts[-1] == pts[0]:
        pts = pts[:-1]
        segs = contour["segs"]
    else:
        segs = contour["segs"] + [("lineTo", [contour["start"]])]
    n = len(segs)
    ins, outs = [None] * n, [None] * n
    for i, (op, args) in enumerate(segs):
        a = pts[i]
        b = pts[(i + 1) % n]
        controls = args[:-1]
        first = next((c for c in controls if _unit(c[0] - a[0], c[1] - a[1])), b)
        last = next((c for c in reversed(controls) if _unit(b[0] - c[0], b[1] - c[1])), a)
        outs[i] = _unit(first[0] - a[0], first[1] - a[1])
        ins[(i + 1) % n] = _unit(b[0] - last[0], b[1] - last[1])
    return pts, segs, ins, outs


def _shift(p, a, b, dx, dy, mitre=0.35):
    """Move p so both adjoining edges move by their anisotropic offset.

    Each edge with outward normal n moves by e = dx*nx^2 + dy*ny^2; the node
    is the intersection of the two offset edges (a true mitre), so a
    vertical edge moves by exactly dx. Near-parallel edges share a normal.
    """
    na, nb = (-a[1], a[0]), (-b[1], b[0])
    ea = dx * na[0] ** 2 + dy * na[1] ** 2
    eb = dx * nb[0] ** 2 + dy * nb[1] ** 2
    det = na[0] * nb[1] - na[1] * nb[0]
    if abs(det) > .26:
        qx = (ea * nb[1] - eb * na[1]) / det
        qy = (na[0] * eb - nb[0] * ea) / det
    else:
        m = (na[0] + nb[0], na[1] + nb[1])
        cos = na[0] * nb[0] + na[1] * nb[1]
        f = 1 / max(1 + cos, mitre)
        qx, qy = m[0] * f * dx, m[1] * f * dy
    # Acute corners (the 4 and 7 diagonals) would throw long mitre spikes.
    limit = 1.6 * max(abs(dx), abs(dy))
    length = hypot(qx, qy)
    if length > limit:
        qx, qy = qx * limit / length, qy * limit / length
    return (p[0] + qx, p[1] + qy)


def offset(recording, dx, dy, mitre=0.35):
    """Offset ink outward by dx/dy (negative shrinks). Point structure is kept.

    Ink lies to the right of travel (TrueType winding), so the outward normal
    is the left normal. Off-curve handles follow their node and scale with
    the chord, which approximates the parallel curve of an arc.
    """
    out = RecordingPen()
    for contour in _contours(recording):
        pts, segs, ins, outs = _tangents(contour)
        n = len(pts)
        moved = []
        for i, p in enumerate(pts):
            moved.append(_shift(p, ins[i] or outs[i], outs[i] or ins[i], dx, dy, mitre))
        out.moveTo(moved[0])
        for i, (op, args) in enumerate(segs):
            a0, b0 = pts[i], pts[(i + 1) % n]
            a1, b1 = moved[i], moved[(i + 1) % n]
            if op == "lineTo":
                if (i + 1) % n:
                    out.lineTo(b1)
                continue
            old = hypot(b0[0] - a0[0], b0[1] - a0[1]) or 1
            k = min(2, max(.3, hypot(b1[0] - a1[0], b1[1] - a1[1]) / old))
            c1, c2 = args[0], args[1]
            out.curveTo((a1[0] + (c1[0] - a0[0]) * k, a1[1] + (c1[1] - a0[1]) * k),
                        (b1[0] + (c2[0] - b0[0]) * k, b1[1] + (c2[1] - b0[1]) * k), b1)
        out.closePath()
    return out


def _bounds(recording):
    pen = ControlBoundsPen(None)
    recording.replay(pen)
    return pen.bounds


def _transform(recording, fn):
    out = RecordingPen()
    for op, args in recording.value:
        getattr(out, op)(*[fn(*p) for p in args])
    return out


def bar_offset(target, native, height):
    """Per-side vertical offset that reaches target after the zone remap."""
    return height * (target - native) / (2 * (height - target))


# Stacked contours whose vertical gap must survive the vertical offset.
# Values are the gap as a fraction of the drawn gap at Light and Black.
GAPS = {"?": {0: 1.1, 1: .85}}


def _keep_gap(recording, native_bounds, fraction):
    """Lift every contour above the lowest one to restore a scaled gap."""
    contours, current = [], []
    for item in recording.value:
        current.append(item)
        if item[0] == "closePath":
            contours.append(current)
            current = []
    def box(c):
        pen = RecordingPen(); pen.value = c
        return _bounds(pen)
    boxes = [box(c) for c in contours]
    low = min(range(len(contours)), key=lambda i: boxes[i][3])
    others = [i for i in range(len(contours)) if i != low]
    gap_now = min(boxes[i][1] for i in others) - boxes[low][3]
    # Drawn gap from the unoffset recording equals now + 2*dy in practice;
    # use the dot height as a stable proxy (the dot stays square).
    drawn = native_bounds[3] - native_bounds[1]
    target = fraction * 87 * drawn / 710
    lift = target - gap_now
    out = RecordingPen()
    for i, c in enumerate(contours):
        for op, args in c:
            getattr(out, op)(*[(x, y + (lift if i in others else 0)) for x, y in args])
    return out


# Advance gain per vertical stem, as a fraction of the stem change. The wide
# Signature counters stay open at Black and draw in slightly at Light.
GAIN = {0: .3, 1: .7}
ONE_STEM = set("EFLPR17?ודוי")
THREE_STEMS = set("mשמA")


def gain(char, t):
    """Extra advance (construction units) of a Signature glyph at master t."""
    stems = 1 if char in ONE_STEM or char.isdigit() else 3 if char in THREE_STEMS else 2
    return GAIN[t] * stems * (STEM[t] / SCALE - NATIVE_STEM)


def signature_master(char, width, t):
    """Draw a Signature glyph for master t (0 Light, 1 Black) at final scale.

    width is the Text master advance (unscaled) and must already include
    gain(char, t). Returns the recording or None.
    """
    probe = RecordingPen()
    if not signature.draw(char, width, probe):
        return None
    # Each Signature glyph keeps its own sidebearings, scaled like Text's.
    native = _bounds(probe)
    lsb, rsb = native[0], width - native[2]
    ratio = max(SIDE[t], .95) if char.isdigit() else SIDE[t]
    if char in weighted.CHARS:
        # Drawn directly at the master weight; no offset is involved.
        S = STEM[t] / SCALE
        P = weighted.Weight(S=S, B=BAR[t] * (1 if t == 0 else .88), lift=(t - NATIVE_T) * 70,
                            inner=(NATIVE_T - t) * 120, cut=44 * (.55 + .45 * S / NATIVE_STEM))
        draw_width = width - (lsb + rsb) * ratio + lsb + rsb
        rec = RecordingPen()
        weighted.draw(char, draw_width, rec, P)
        lo = _bounds(rec)
        return _transform(rec, lambda x, y: ((x + lsb * ratio - lo[0]) * SCALE, y))
    extra = refinement.COLOUR.get(char, 0)
    height = native[3] - native[1]
    target_stem = STEM[t] / SCALE
    dx = (target_stem - NATIVE_STEM) / 2 + extra / SCALE
    dy = bar_offset(BAR[t] + 2 * extra, NATIVE_BAR, height)
    # Draw at a width that, after offsetting, gives the master sidebearings
    # within the target advance.
    draw_width = width - (lsb + rsb) * ratio + lsb + rsb - 2 * dx
    rec = RecordingPen()
    signature.draw(char, draw_width, rec)
    lo = _bounds(rec)
    rec = offset(rec, dx, dy)
    if char in GAPS:
        rec = _keep_gap(rec, lo, GAPS[char][t])
    hi = _bounds(rec)
    # Restore the drawn vertical extent (zones and overshoots) per glyph.
    k = (lo[3] - lo[1]) / (hi[3] - hi[1])
    shift = lsb * ratio - hi[0]
    return latin_rc2.finish_master(char, _transform(rec, lambda x, y: ((x + shift) * SCALE, lo[1] + (y - hi[1]) * k)), t)


def stem_compensation(layer, char, t):
    """Per-side thinning that brings an inherited letter to the Display stem.

    Text letters differ in stem (Rubik's Black I/l/E are 202 units, H/N
    242-257). After widening, each letter is measured at its own scanlines
    and moved to the master stem; other glyphs get the plain stretch
    correction. Corrections are clamped to avoid distorting odd shapes.
    """
    default = COMP[0] + (COMP[1] - COMP[0]) * t
    if not char or not char.isalpha() or not layer.paths:
        return default
    ys = (150, 250, 350) if (char.islower() or "֐" <= char <= "׿") else (150, 250, 560)

    def draw(pen):
        point_pen = PointToSegmentPen(pen)
        for path in layer.paths:
            path.drawPoints(point_pen)
    measured = thinnest(draw, ys)
    if not measured:
        return default
    target = STEM[0] + (STEM[1] - STEM[0]) * t
    return max(-12, min(2 * default + 4, (measured - target) / 2))


def compensate(layer, amount):
    """Thin vertical strokes by amount per side, after widening."""
    for path in layer.paths:
        nodes = path.nodes
        n = len(nodes)
        on = [i for i, node in enumerate(nodes) if node.type != "offcurve"]
        if len(on) < 2:
            continue
        pos = [(node.position.x, node.position.y) for node in nodes]
        shifts = {}
        for i in on:
            # Neighbouring distinct points along the closed path.
            j = (i - 1) % n
            while pos[j] == pos[i] and j != i:
                j = (j - 1) % n
            k = (i + 1) % n
            while pos[k] == pos[i] and k != i:
                k = (k + 1) % n
            a = _unit(pos[i][0] - pos[j][0], pos[i][1] - pos[j][1])
            b = _unit(pos[k][0] - pos[i][0], pos[k][1] - pos[i][1])
            if not a or not b:
                shifts[i] = 0
                continue
            na, nb = (-a[1], a[0]), (-b[1], b[0])
            cos = na[0] * nb[0] + na[1] * nb[1]
            mx = (na[0] + nb[0]) / max(1 + cos, .35)
            # Glyphs paths run counter-clockwise around ink; outward is right.
            shifts[i] = mx
        orient = _orientation(pos)
        for i, node in enumerate(nodes):
            owner = i if i in shifts else (i - 1 if nodes[i - 1].type != "offcurve" else (i + 1) % n)
            mx = shifts.get(owner, 0) * orient
            node.position = (round(pos[i][0] - mx * amount), pos[i][1])


def _orientation(points):
    area = sum(points[i - 1][0] * points[i][1] - points[i][0] * points[i - 1][1] for i in range(len(points)))
    # Left normal points outward on clockwise contours (area < 0).
    return 1 if area < 0 else -1


def widen(font):
    """Apply the Display construction to every layer of a GSFont in place."""
    master_ids = {m.id: i for i, m in enumerate(font.masters)}
    chars = {}
    for glyph in font.glyphs:
        if glyph.unicode:
            chars[glyph.name] = chr(int(glyph.unicode, 16))
    drawn = []
    heb = hebrew.DisplayHebrew(font, SCALE)  # Hebrew RC2 hook
    widths = {}
    for glyph in font.glyphs:
        char = chars.get(glyph.name, "")
        for layer in list(glyph.layers):
            is_master = layer.layerId == layer.associatedMasterId and layer.layerId in master_ids
            brace = layer.attributes.get("coordinates")
            bracket = layer.attributes.get("axisRules")
            if not (is_master or brace or bracket):
                continue
            lo, hi = font.masters[0].axes[0], font.masters[-1].axes[0]
            if brace:
                t = (brace[0] - lo) / (hi - lo)
            else:
                t = master_ids[layer.associatedMasterId] / (len(font.masters) - 1)
            extra = gain(char, t) if char and is_master and signature.draw(char, 600, RecordingPen()) else 0
            recording = signature_master(char, layer.width + extra, t) if char and is_master else None
            if recording is not None:  # Hebrew RC2 hook: spacing, he leg
                recording, extra = heb.signature(glyph.name, layer, recording, extra, t)
            if recording is not None:
                old = layer.width
                layer.width = layer.width + extra
                ratio = layer.width / old
                for anchor in layer.anchors:
                    anchor.position = (round(anchor.position[0] * ratio), anchor.position[1])
                widths[(glyph.name, layer.layerId)] = extra * SCALE
                layer.shapes = []
                # Glyphs stores outer contours counter-clockwise.
                recording.replay(ReverseContourPen(layer.getPen()))
                for path in layer.paths:
                    for node in path.nodes:
                        node.position = (round(node.position.x), round(node.position.y))
                if t == 0:
                    drawn.append(char)
            else:
                for path in layer.paths:
                    for node in path.nodes:
                        node.position = (node.position.x * SCALE, node.position.y)
                compensate(layer, stem_compensation(layer, char, t))
            for component in layer.components:
                a, b, c, e, x, y = component.transform
                component.transform = Transform(a, b / SCALE, c * SCALE, e, round(x * SCALE), y)
            for anchor in layer.anchors:
                ax, ay = anchor.position
                anchor.position = (round(ax * SCALE), ay)
            layer.width = round(layer.width * SCALE)
        if char in drawn:
            # Drop backup layers whose outlines no longer match the masters.
            glyph.layers = [l for l in glyph.layers if l.layerId in master_ids
                            and l.layerId == l.associatedMasterId]
    _follow_bases(font, widths)
    heb.finish(font)  # Hebrew RC2 hook: anchors and composites of respaced letters
    for pairs in font.kerning.values():
        for seconds in pairs.values():
            for right, value in seconds.items():
                seconds[right] = round(value * SCALE)
    latin_rc2.repair_corners(font, skip=set(drawn))
    return drawn


def _follow_bases(font, widths):
    """Composites built on a widened Signature base take its new advance.

    Marks and other attached components move by half the change, which keeps
    centred accents, dagesh and niqqud over the widened base.
    """
    for glyph in font.glyphs:
        for layer in glyph.layers:
            comps = layer.components
            if not comps or layer.paths:
                continue
            delta = widths.get((comps[0].name, layer.associatedMasterId))
            if not delta or comps[0].transform[4] != 0:
                continue
            layer.width = round(layer.width + delta)
            for comp in comps[1:]:
                a, b, c, e, x, y = comp.transform
                # A vertical caron (ď) hangs off the stem: it follows the
                # right edge. Centred marks follow the middle.
                shift = delta if comp.name == "caroncomb.alt" else delta / 2
                comp.transform = Transform(a, b, c, e, round(x + shift), y)
            for anchor in layer.anchors:
                anchor.position = (round(anchor.position[0] + delta / 2), anchor.position[1])


# Display-only pair adjustments on top of the inherited Text kerning, in
# final units and logical order. Hebrew pairs are stored in visual order.
PAIRS = [("AV", -16), ("To", -12), ("Fo", -10), ("rm", -6),
         ("מה", -8), ("נב", -7), ("נה", -6), ("לב", -7)]


def add_pairs(font, pairs=PAIRS):
    """Append one PairPos lookup to every kern feature; marks are untouched."""
    from fontTools.otlLib.builder import buildLookup, buildPairPosGlyphsSubtable
    from fontTools.ttLib.tables import otTables
    cmap = font.getBestCmap()
    table = {}
    for text, value in pairs:
        a, b = text if text.isascii() else text[::-1]
        record = otTables.ValueRecord()
        record.XAdvance = value
        table[(cmap[ord(a)], cmap[ord(b)])] = (record, None)
    sub = buildPairPosGlyphsSubtable(table, font.getReverseGlyphMap(), valueFormat1=4, valueFormat2=0)
    gpos = font["GPOS"].table
    index = len(gpos.LookupList.Lookup)
    gpos.LookupList.Lookup.append(buildLookup([sub]))
    gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)
    for feature in gpos.FeatureList.FeatureRecord:
        if feature.FeatureTag == "kern":
            feature.Feature.LookupListIndex.append(index)
            feature.Feature.LookupCount = len(feature.Feature.LookupListIndex)
    latin_rc2.add_pairs(font)  # RC2: measured Latin pairs, own lookup
