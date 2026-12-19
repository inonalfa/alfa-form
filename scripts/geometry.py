"""Contour recipes in a 1000-unit em. All designs share the two Rubik weight masters.

Draw in an unslanted coordinate system before applying the source italic angle.
The native skeleton, anchors, kerning, substitutions and interpolation supply
the structure for the remaining glyphs. All changes are deterministic.
"""
from dataclasses import dataclass
from math import hypot, tan, radians

from fontTools.pens.areaPen import AreaPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.transformPen import TransformPen

import hebrew  # Hebrew-only RC2 parameters (scripts/hebrew.py)


@dataclass(frozen=True)
class Direction:
    xscale: float
    bend: float
    cut: float
    square: float
    heel: int
    radius: int


DESIGNS = {
    "A": Direction(.988, .06, .19, .52, 76, 13),
    "B": Direction(.967, .15, 72 / 142, .40, 96, 6),
    "C": Direction(.930, .26, .72, .28, 109, 2),
}


# RC2, Latin only. At the Black master the Text wall of I l L T E F (209) and o O Q (183/204)
# was 15-25% thinner than H n h, where Rubik keeps o equal to n and l within 6% of h.
# Measured at wght 900: o/n 0.75 and l/h 0.84; the values below restore o/n >= 0.92 and
# l/h >= 0.90 without touching the Light master, the I and l shapes (beyond the reach below)
# or any Hebrew glyph.
RC2_LATIN_STEM_BLACK = 230      # I l L T E F vertical stem (was 209)
RC2_O_WALL_BLACK = 226          # o side wall (was 183)
RC2_O_CAP_WALL_BLACK = 228      # O and Q side wall (was 204)
RC2_O_BAR_BLACK = 158           # o top/bottom (was 147)
RC2_O_CAP_BAR_BLACK = 182       # O and Q top/bottom (was 171)
# A thicker stem narrows what separates I (slab) and l (tail) from each other, so both keep
# more reach: the l tail may end 4 units closer to its advance, the I slab 4 units wider per side.
RC2_L_TAIL_MARGIN = 9           # was 13
RC2_I_EDGE_BLACK = 13           # was 17
# Tabular four at the Black master was drawn to within 9/10 units of its cell, so '44' under
# tnum left 19 units between the digits (400: 60). Narrow it about the cell centre; Light is untouched.
RC2_TNUM_FOUR_BLACK = .974
# RC3, Latin only. D (202 units, 0.84 of H) and b d p q (214-222, 0.91-0.94 of n) had the thinnest
# vertical stems at the Black master. D used the generic Black stem; b d p q lost wall to the counter
# widening in tune_native. The values below bring D to >= 0.93 of H and b d p q to >= 0.95 of n at
# wght 900 (roman and italic). Light is untouched, as are Hebrew glyphs (D shares its branch with final mem).
RC3_D_STEM_BLACK = 236          # D vertical stem (was the generic 209)
RC3_BDPQ_STEM_RELIEF = 10       # units the stem-side counter edge of b d p q is pulled back at Black


def blend(light, black, t):
    return light + (black - light) * t


def polygon(pen, vertices, radius):
    """Ease sharp milling corners without rounding off a structural terminal.

    Clip along each adjoining segment and use a quadratic fillet represented
    exactly as a cubic. The same path structure is used at both masters.
    """
    corners = []
    for i, (x, y) in enumerate(vertices):
        a, b = vertices[i - 1], vertices[(i + 1) % len(vertices)]
        da, db = hypot(a[0]-x, a[1]-y), hypot(b[0]-x, b[1]-y)
        d = min(radius, da * .22, db * .22)
        lead = (x + (a[0]-x)*d/da, y + (a[1]-y)*d/da)
        tail = (x + (b[0]-x)*d/db, y + (b[1]-y)*d/db)
        c1 = ((lead[0]+2*x)/3, (lead[1]+2*y)/3)
        c2 = ((tail[0]+2*x)/3, (tail[1]+2*y)/3)
        corners.append((lead, c1, c2, tail))
    pen.moveTo(corners[0][0])
    for i, (lead, c1, c2, tail) in enumerate(corners):
        if i:
            pen.lineTo(lead)
        pen.curveTo(c1, c2, tail)
    pen.closePath()


def shoulder_box(p, left, bottom, right, top, rx, ry):
    """Closed bowl with straight crowns, vertical sides and tangent shoulders."""
    k = .552285
    p.moveTo((left+rx,bottom))
    p.lineTo((right-rx,bottom))
    p.curveTo((right-rx+k*rx,bottom),(right,bottom+ry-k*ry),(right,bottom+ry))
    p.lineTo((right,top-ry))
    p.curveTo((right,top-ry+k*ry),(right-rx+k*rx,top),(right-rx,top))
    p.lineTo((left+rx,top))
    p.curveTo((left+rx-k*rx,top),(left,top-ry+k*ry),(left,top-ry))
    p.lineTo((left,bottom+ry))
    p.curveTo((left,bottom+ry-k*ry),(left+rx-k*rx,bottom),(left+rx,bottom))
    p.closePath()


def custom_paths(name, width, t, d):
    """Return cubic pen recordings with explicit counter/outer winding."""
    contours = []

    def path(hole=False):
        p = RecordingPen()
        contours.append((p, hole))
        return p

    def poly(points, hole=False):
        polygon(path(hole), points, d.radius)

    cap = 700
    h = 571
    bar = blend(59, 168, t)
    stem = blend(64, 209, t)
    inset = blend(76, 45, t)
    left = inset
    right = width - blend(55, 32, t)
    if name in ('bet-hb','kaf-hb','resh-hb','he-hb','het-hb'):
        # Hebrew crowns have their own height and stroke gain. The shoulder
        # starts sooner in resh and kaf. Bet has a substantial vertical wall.
        left = blend(61, 34, t)
        right = width - blend(51, 31, t)
        cut = min(bar*d.cut, blend(31, 55, t))
        if name == 'bet-hb':
            # RC1: a longer heel at the Light end keeps bet/kaf apart at 12 px.
            wall = right - d.heel - blend(26, 8, t)
            inside = wall - blend(62, 192, t)
            radx = blend(125, 107, t) + 40*(d.square-.40)
            rady = blend(149, 145, t)
            shoulder = wall-radx
            p = path()
            p.moveTo((left,0))
            p.lineTo((right,0))
            p.lineTo((right-min(bar*d.cut,42),bar))
            p.lineTo((wall,bar))
            p.lineTo((wall,h-rady))
            p.curveTo((wall,h-rady*.38),(wall-radx*.38,h),(shoulder,h))
            p.lineTo((left,h))
            p.lineTo((left+cut,h-bar))
            end = min(inside-28,shoulder-2)
            p.lineTo((end,h-bar))
            p.curveTo((inside-18,h-bar),(inside,h-bar-25),(inside,h-bar-68))
            p.lineTo((inside,bar))
            p.lineTo((left+cut*.65,bar))
            p.closePath()
        elif name == 'kaf-hb':
            # Smooth rounded right side, no heel. Separate inward-facing lips.
            rad = (right-left)*(.45+d.square*.19)
            inner = right-blend(62, 183, t)
            mid = h/2
            capx = right-rad
            tip = min(capx-25, inner-32)
            p = path()
            p.moveTo((left,0)); p.lineTo((capx,0))
            p.curveTo((right-.31*rad,0),(right,mid*.43),(right,mid))
            p.curveTo((right,h-mid*.43),(right-.31*rad,h),(capx,h))
            p.lineTo((left,h)); p.lineTo((left+cut,h-bar)); p.lineTo((tip,h-bar))
            p.curveTo((inner-18,h-bar),(inner,mid+58),(inner,mid))
            p.curveTo((inner,mid-58),(inner-18,bar),(tip,bar))
            p.lineTo((left+cut,bar)); p.closePath()
        else:
            # Hebrew RC2: resh alone takes its own stem inset and shoulder (scripts/hebrew.py).
            if name == 'resh-hb':
                right -= hebrew.resh_inset(t)
            # RC1: resh/kaf shoulders turn sooner at Light, against the dalet roof.
            radx = min((right-left)*(.36+d.square*.13)*blend(1.14,1,t),blend(206,200,t))
            inner = right - blend(62,200,t)
            drop, radx, c1, c2, idrop, ihx, ihy = (hebrew.resh_shoulder(radx, t) if name == 'resh-hb'
                                                   else (193, radx, .357, .32, 109, 25, 49))
            end = min(right-radx-3,inner-37)
            p = path()
            p.moveTo((right,0)); p.lineTo((right,h-drop))
            p.curveTo((right,h-drop*c1),(right-radx*c2,h),(right-radx,h))
            p.lineTo((left,h))
            if name == 'het-hb':
                p.lineTo((left,0)); p.lineTo((left+stem,0)); p.lineTo((left+stem,h-bar))
            else:
                p.lineTo((left+cut,h-bar))
            p.lineTo((end,h-bar))
            p.curveTo((inner-ihx,h-bar),(inner,h-bar-ihy),(inner,h-bar-idrop))
            p.lineTo((inner,0)); p.closePath()
            if name == 'he-hb':
                leg = h-bar-blend(118,100,t)
                poly([(left,0),(left+stem,0),(left+stem,leg+13),(left,leg)])
    elif name == 'dalet-hb':
        right = width-blend(42,27,t)
        # RC1: the roof projects 128 units at Light (about 1.5 px at 12 px).
        wall = right-blend(128,88,t)
        # Projecting roof, single contour avoids the source's crossing strokes.
        poly([(wall-stem,0),(wall,0),(wall,h-bar),
              (right-min(bar*d.cut,36),h-bar),(right,h),(left-25,h),
              (left-25+min(bar*d.cut,42),h-bar),(wall-stem,h-bar)])
    elif name in ('finalmem-hb','D','D-croat'):
        heb = name == 'finalmem-hb'
        top = h if heb else cap
        l = blend(74,44,t)
        r = width-blend(65,39,t)
        if heb:  # Hebrew RC2 hook (scripts/hebrew.py)
            l, r = hebrew.finalmem_box(l, r, t)
        outer = path()
        # Final mem sits on a level floor. D turns gradually into its baseline.
        lower_rx = blend(9,16,t) if heb else (r-l)*(.32+d.square*.18)
        upper_rx = (r-l)*(.29+d.square*.18)
        lower_ry = lower_rx if heb else top*.34
        upper_ry = top*(.32 if heb else .35)
        outer.moveTo((l,0)); outer.lineTo((r-lower_rx,0))
        outer.curveTo((r-lower_rx*.34,0),(r,lower_ry*.34),(r,lower_ry))
        outer.lineTo((r,top-upper_ry))
        outer.curveTo((r,top-upper_ry*.34),(r-upper_rx*.34,top),(r-upper_rx,top))
        outer.lineTo((l,top)); outer.closePath()
        inside = path(True)
        dstem = stem if heb else blend(64,RC3_D_STEM_BLACK,t)  # RC3: Latin D only
        il=l+dstem; ir=r-dstem; ib=bar; it=top-bar
        rx=min((ir-il)*.60,upper_rx*.88); ry=(it-ib)*.40
        inside.moveTo((il,ib))
        if heb:
            inside.lineTo((ir,ib))
        else:
            inside.lineTo((ir-rx,ib))
            inside.curveTo((ir-rx*.34,ib),(ir,ib+ry*.34),(ir,ib+ry))
        inside.lineTo((ir,it-ry))
        inside.curveTo((ir,it-ry*.34),(ir-rx*.34,it),(ir-rx,it))
        inside.lineTo((il,it)); inside.closePath()
    elif name == 'zayin-hb':
        l=width/2-stem/2; r=l+stem
        edge=blend(53,25,t); tip=min(bar*d.cut,37)
        edge, head = hebrew.zayin_head(edge, bar, t)  # Hebrew RC2 hook (scripts/hebrew.py)
        # Hebrew RC3 hook: asymmetric zayin (scripts/hebrew.py).
        poly(hebrew.zayin_outline(width, l, r, h, edge, tip, head, t))
    elif name in ('vav-hb','yod-hb'):
        bottom = blend(244,258,t) if name == 'yod-hb' else 0
        l = width/2-stem/2
        r = l+stem
        beak = blend(23,17,t)*(1.3 if name=='yod-hb' else .8)
        poly([(l,bottom),(r,bottom+min(14,bar*d.cut*.28)),(r,h),
              (l-beak,h),(l,h-bar*.80)])
    elif name == 'A':
        l = blend(19,8,t); r = width-l; m=width/2
        crown = blend(43,112,t)
        cross = blend(192,132,t)
        foot = blend(72,189,t)
        # Flat crown, oblique legs and a raised horizontal crossbar.
        inner_at_bar = foot+cross*.36
        poly([(l,0),(l+foot,0),(l+inner_at_bar,cross),
              (r-inner_at_bar,cross),(r-foot,0),(r,0),(m+crown,cap),(m-crown,cap)])
        # A flat-tipped counter preserves the white apex.
        yl = cross+bar; base = l+foot+yl*.36
        yt = blend(622,495,t)
        poly([(base,yl),(m-6,yt),(m+6,yt),(width-base,yl)],True)
    elif name in ('E','F','L','T','I','l'):
        stem = blend(64,RC2_LATIN_STEM_BLACK,t)
        cut = min(bar*d.cut,blend(45,76,t))
        if name in ('E','F'):
            mid = blend(306,251,t); upper = cap-bar
            tip = right-blend(48,39,t)
            pts=[(left,0),(right-cut,0),(right,bar),(left+stem,bar)] if name=='E' else [(left,0),(left+stem,0)]
            pts += [(left+stem,mid),(tip-cut,mid),(tip,mid+bar),
                    (left+stem,mid+bar),(left+stem,upper),(right-cut,upper),
                    (right,cap),(left,cap)]
        elif name == 'L':
            pts=[(left,0),(right-cut,0),(right,bar),(left+stem,bar),(left+stem,cap),(left,cap)]
        elif name == 'T':
            l = width/2-stem/2; r=l+stem
            pts=[(l,0),(r,0),(r,cap-bar),(width-24-cut,cap-bar),(width-24,cap),
                 (24,cap),(24+cut,cap-bar),(l,cap-bar)]
        elif name == 'I':
            l=width/2-stem/2; r=l+stem
            edge=blend(30,RC2_I_EDGE_BLACK,t); flange=bar*.68
            pts=[(edge,0),(width-edge,0),(width-edge,flange),(r,flange),
                 (r,cap-flange),(width-edge,cap-flange),(width-edge,cap),
                 (edge,cap),(edge,cap-flange),(l,cap-flange),(l,flange),(edge,flange)]
        else:
            l=blend(65,38,t); r=l+stem
            reach=min(width-RC2_L_TAIL_MARGIN,r+52)
            pts=[(l,0),(reach,0),(reach,bar*.70),
                 (r,bar*.70),(r,710),(l,710)]
        poly(pts)
    elif name in ('P','R'):
        l=left; r=right; il=l+stem
        mid=blend(295,232,t)
        shoulder=(r-l)*(.32+d.square*.10)
        ir=r-stem; it=cap-bar; ib=mid+bar
        cx=min(ir-18,r-shoulder)
        p=path()
        p.moveTo((l,0)); p.lineTo((il,0)); p.lineTo((il,mid))
        if name=='R':
            # Thrust the leg from the lower bowl; leave room on its inside.
            joint=blend(l+(r-l)*.52,l+(r-l)*.49,t)
            foot=right+blend(11,8,t)
            p.lineTo((joint,mid)); p.lineTo((foot-stem*.91,0))
            p.lineTo((foot,0)); p.lineTo((max(joint+36,r-shoulder*.63),mid+18))
        else:
            p.lineTo((r-shoulder,mid))
        belly=(mid+cap)/2
        p.curveTo((r-shoulder*.26,mid+15),(r,belly-81),(r,belly))
        p.curveTo((r,cap-72),(r-shoulder*.36,cap),(r-shoulder,cap))
        p.lineTo((l,cap)); p.closePath()
        p=path(True)
        p.moveTo((il,ib)); p.lineTo((cx,ib))
        p.curveTo((ir-14,ib),(ir,ib+(it-ib)*.23),(ir,(ib+it)/2))
        p.curveTo((ir,it-(it-ib)*.23),(ir-14,it),(cx,it))
        p.lineTo((il,it)); p.closePath()
    elif name == 'e':
        l=blend(49,28,t); r=width-l; mid=blend(231,206,t)
        il=l+blend(61,184,t); ir=r-blend(61,161,t)
        it=530-blend(58,134,t); ib=mid+blend(58,99,t)
        center=width/2; low=-10; bottom=low+blend(58,132,t)
        p=path()
        p.moveTo((r,mid)); p.lineTo((il,mid))
        p.curveTo((il,bottom+42),(center-56,bottom),(center+6,bottom))
        p.curveTo((center+58,bottom),(r-44,bottom+18),(r-27,bottom+40))
        p.lineTo((r-9,bottom+40-blend(39,92,t)))
        p.curveTo((r-34,low+19),(center+79,low),(center+4,low))
        p.curveTo((l+80,low),(l,72),(l,253))
        p.curveTo((l,432),(l+84,530),(center,530))
        p.curveTo((r-72,530),(r,439),(r,286))
        p.closePath()
        p=path(True);p.moveTo((il,ib));p.lineTo((ir,ib))
        p.curveTo((ir,it-35),(center+53,it),(center,it))
        p.curveTo((center-62,it),(il,it-39),(il,ib));p.closePath()
    elif name in ('O','Q','o','zero','zero.tf'):
        low = name=='o'
        top = 530 if low else 710
        l = blend(52 if low else 57,32,t)
        r = width-l
        # Zero is narrower inside its tabular cell and more upright than O.
        if name.startswith('zero'):
            l += 14 if name=='zero' else 27
            r -= 14 if name=='zero' else 27
        zero = name.startswith('zero')
        wall = (183 if low else 204) if zero else (RC2_O_WALL_BLACK if low else RC2_O_CAP_WALL_BLACK)
        bar_b = (147 if low else 171) if zero else (RC2_O_BAR_BLACK if low else RC2_O_CAP_BAR_BLACK)
        il=l+blend(62,wall,t); ir=r-(il-l)
        b=-10; ib=b+blend(58,bar_b,t); it=top-(ib-b)
        rx=(r-l)*min(.48,d.square); ry=(top-b)*min(.44,d.square*.87)
        if name.startswith('zero'):
            ry*=1.10
        shoulder_box(path(),l,b,r,top,rx,ry)
        shoulder_box(path(True),il,ib,ir,it,(ir-il)*min(.48,d.square+.05),(it-ib)*min(.48,d.square+.01))
        if name=='Q':
            dx=blend(64,128,t)
            poly([(width*.54,83),(width*.54+dx,83),(width*.83,-65),
                  (width*.83-dx,-65)])
    return contours


def replace_contours(layer, contours, italic, scale):
    layer.shapes = []
    slope = tan(radians(12)) if italic else 0
    # Rubik italic is slanted about y=230, verified against the Hebrew masters.
    pen=TransformPen(layer.getPen(),(scale,0,slope*scale,1,-slope*230*scale,0))
    for drawing,hole in contours:
        area=AreaPen(); drawing.replay(area)
        draw_pen = ReverseContourPen(pen) if (area.value < 0) != hole else pen
        drawing.replay(draw_pen)
    for contour in layer.paths:
        for node in contour.nodes:
            node.position = (round(node.position.x),round(node.position.y))


def tune_native(layer, name, d, italic, t):
    """Retune handles on native curves, preserving endpoints and tangency.

    Script-specific optical adjustments take place before global fitting.
    Arabic joins and niqqud retain native curvature and receive affine fitting.
    """
    slant = tan(radians(12)) if italic else 0
    for pi, contour in enumerate(layer.paths):
        original = [(n.position.x,n.position.y) for n in contour.nodes]
        counter_center=(min(v[0] for v in original)+max(v[0] for v in original))/2
        for i,node in enumerate(contour.nodes):
            x,y=original[i]
            if node.type == 'offcurve' and '-ar' not in name and '-farsi' not in name:
                # An off-curve following an on-curve leaves that endpoint.
                # The second handle points back from the next on-curve.
                index = i-1 if contour.nodes[i-1].type!='offcurve' else (i+1)%len(original)
                ax,ay=original[index]
                reach=hypot(x-ax,y-ay)
                gain=d.bend*(1.42 if reach<46 else .78)
                x+=(x-ax)*gain; y+=(y-ay)*gain
            upright_x = x-slant*(y-230)
            if name=='alef-hb':
                y += (1-abs(y-285)/285)*(-18 if pi==1 else 14 if pi==2 else 0)
            elif name in ('R','K','k') and upright_x>layer.width*.52:
                x += max(0,1-y/330)*blend(17,12,t)
            elif name in ('e','ae','oe','e-cy'):
                y += 15*max(0,1-abs(y-245)/175)
            elif name in ('a','s','c','r','f','g'):
                # Slightly lift the outer aperture in the upper-right quadrant.
                y += 12*max(0,1-abs(y-353)/146)*max(0,min(1,(upright_x/layer.width-.45)*3))
            if pi>0 and name in ('b','d','p','q','a','B'):
                # Widen dense dark-master counters after the first optical proof.
                x += (x-counter_center)*(.035+.26*t)
                if name in ('b','d','p','q'):
                    # RC3: that widening thinned the stem; pull the stem-side counter edge back (Black only).
                    # b p carry their stem on the left, d q on the right; the weight falls to 0 at the centre.
                    half=max(1,(max(v[0] for v in original)-min(v[0] for v in original))/2)
                    toward=(counter_center-x) if name in ('b','p') else (x-counter_center)
                    x += RC3_BDPQ_STEM_RELIEF*t*max(0,toward/half)**2*(1 if name in ('b','p') else -1)
            elif name in ('lamed-hb','finalkaf-hb','finalnun-hb'):
                y += max(0,y-571)*.075 if name=='lamed-hb' else min(0,y)*.04
            if name == 'four.tf' and t == 1:
                centre = layer.width/2 + slant*(y-230)
                x = centre + (x-centre)*RC2_TNUM_FOUR_BLACK
            node.position=(round(x*d.xscale),round(y))
