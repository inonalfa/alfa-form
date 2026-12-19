"""Build native Glyphs sources, prototype VFs and the ALFA FORM Text and Display families.

Run from any directory with the pinned tools in requirements-build.txt.
No network or installed system fonts are used by the build.
"""
import argparse
import datetime
import os
from pathlib import Path
import subprocess
import sys

from fontTools.otlLib.builder import buildStatTable
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables.ttProgram import Program
from fontTools.varLib.instancer import instantiateVariableFont, OverlapMode
from glyphsLib import GSFont
from glyphsLib.types import Transform
from geometry import DESIGNS, custom_paths, replace_contours, tune_native
from shared_coverage import add_gasp, add_shared_glyphs, restore_fixed_widths
import hebrew


ROOT = Path(__file__).resolve().parents[1]
SCRATCH = ROOT / ".work"
STYLES = {300:"Light",400:"Regular",500:"Medium",600:"SemiBold",700:"Bold",800:"ExtraBold",900:"Black"}
VERSION = "1.000"
RELEASE = "RC3"
DATE = datetime.datetime(2026,11,29)
SOURCE_EPOCH = 1795910400
FAMILIES = {"text": ("ALFA FORM Text", "ALFAFORMText"), "display": ("ALFA FORM Display", "ALFAFORMDisplay")}
COPYRIGHT = "Copyright 2015 The Rubik Project Authors (https://github.com/googlefonts/rubik). Copyright 2026 The ALFA FORM Project Authors."
LICENSE = "This Font Software is licensed under the SIL Open Font License, Version 1.1. This license is available with a FAQ at: https://openfontlicense.org"


def write_source(direction, italic, family, path, shared=False):
    source = ROOT / "sources/upstream" / ("Rubik-Italic.glyphs" if italic else "Rubik.glyphs")
    font = GSFont(str(source))
    d = DESIGNS[direction]
    hebrew.ENABLED = family == FAMILIES["text"][0]  # Hebrew RC2: release Text only
    font.familyName = family
    font.versionMajor, font.versionMinor = (int(x) for x in VERSION.split("."))
    font.date = DATE
    font.copyright = COPYRIGHT
    font.designer = "ALFA FORM Project Authors; based on the work of the Rubik Project Authors"
    font.manufacturer = "ALFA FORM Project Authors"
    font.manufacturerURL = ""
    font.designerURL = ""
    font.customParameters["vendorID"] = "NONE"
    # The upstream Arabic eight reflects seven across a horizontal axis. A
    # concrete reversed contour avoids platform differences on reflected TTF
    # components. Persian eight references this glyph and inherits the repair.
    for layer in font.glyphs["eight-ar"].layers:
        component=layer.components[0]
        seven=font.glyphs[component.componentName].layers[layer.associatedMasterId]
        outlines=[]
        for src in seven.paths:
            contour=src.clone()
            contour.applyTransform(component.transform)
            contour.reverse()
            outlines.append(contour)
        layer.shapes=outlines
    for master in font.masters:
        master.customParameters["winAscent"]=1140
        master.customParameters["winDescent"]=560
    for g in font.glyphs:
        for layer in g.layers:
            t = 1 if layer.associatedMasterId == font.masters[-1].id else 0
            drawings = custom_paths(g.name, layer.width, t, d)
            if drawings:
                replace_contours(layer, drawings, italic, d.xscale)
            else:
                tune_native(layer, g.name, d, italic, t)
            for component in layer.components:
                a,b,c,e,x,y = component.transform
                component.transform = Transform(a,b/d.xscale,c*d.xscale,e,round(x*d.xscale),y)
            for anchor in layer.anchors:
                ax,ay=anchor.position
                anchor.position=(round(ax*d.xscale),ay)
            layer.width = round(layer.width*d.xscale)
    for pairs in font.kerning.values():
        for seconds in pairs.values():
            for right, value in seconds.items():
                seconds[right] = round(value*d.xscale)
    hebrew.text_source(font, italic)  # Hebrew RC2 hook (scripts/hebrew.py)
    if shared:
        # RC2: script-neutral controls, spaces, hyphens, primes and arrows.
        # After the Hebrew hook, so the primes use the final geresh.
        add_shared_glyphs(font, italic)
    path.parent.mkdir(parents=True,exist_ok=True)
    font.save(str(path))


def compile_source(source, target, format_name):
    target.parent.mkdir(parents=True,exist_ok=True)
    tag = source.stem+"-"+format_name
    cmd=[sys.executable,"-m","fontmake","-g",str(source),"-o",format_name,
         "--master-dir",str(SCRATCH / (tag+"-masters")),"--verbose","WARNING"]
    if format_name == 'otf':
        cmd += ["-i","--instance-dir",str(SCRATCH / (tag+"-instances")),"--output-dir",str(target)]
    else:
        cmd += ["--output-path",str(target)]
    logfile=SCRATCH/(tag+".log")
    env=dict(os.environ,PYTHONUTF8="1",SOURCE_DATE_EPOCH=str(SOURCE_EPOCH))
    with logfile.open("w",encoding="utf8") as log:
        result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env,cwd=SCRATCH)
    if result.returncode:
        raise RuntimeError(logfile.read_text(encoding="utf8",errors="replace")[-5000:])


def set_name(font, name_id, text):
    table=font["name"]
    table.removeNames(nameID=name_id)
    table.setName(text,name_id,3,1,0x409)


def names(font,family,w,italic,variable=False):
    style = STYLES[w]
    if italic:
        style = "Italic" if w==400 else style+" Italic"
    # Supply both RIBBI legacy names and typographic family/subfamily names.
    legacy = family if w in (400,700) or variable else family+" "+STYLES[w]
    if variable:
        style = "Italic" if italic else "Regular"
    legacy_style = ("Bold" if w==700 else "") + (" Italic" if italic else "")
    ps = family.replace(" ","")+"-"+style.replace(" ","")
    full = family+" "+style
    for key,value in {0:COPYRIGHT,1:legacy,2:legacy_style.strip() or "Regular",3:VERSION+";NONE;"+ps,
                      4:full,5:"Version "+VERSION+"; "+RELEASE,6:ps,8:"ALFA FORM Project Authors",
                      9:"ALFA FORM Project Authors, based on Rubik",13:LICENSE,14:"https://openfontlicense.org",
                      16:family,17:style}.items():
        set_name(font,key,value)
    for obsolete in (11,12,25):
        font["name"].removeNames(nameID=obsolete)
    if variable:
        set_name(font,25,family.replace(" ","")+("Italic" if italic else ""))
    font["name"].names=[n for n in font["name"].names if n.platformID!=1]
    os2=font["OS/2"]
    os2.achVendID="NONE"
    os2.usWeightClass=w
    # Shared clipping extents include above/below marks at the Black end.
    # Typographic line spacing stays controlled by the source typo metrics.
    os2.usWinAscent,os2.usWinDescent=1140,560
    if "glyf" in font:
        # Rubik's scan converter setup, reconstructed from its OFL prep table.
        # The contours themselves contain no manually placed hint instructions.
        font["prep"]=newTable("prep")
        font["prep"].program=Program()
        font["prep"].program.fromAssembly(["PUSHW[ ]","511","SCANCTRL[ ]",
                                          "PUSHB[ ]","4","SCANTYPE[ ]"])
        font["maxp"].maxZones=2
        font["maxp"].maxStackElements=max(1,font["maxp"].maxStackElements)
        add_gasp(font)
    os2.fsSelection &= ~(1|32|64)
    os2.fsSelection |= (1 if italic else 0)|(32 if w==700 else 0)|(64 if not italic and w!=700 else 0)
    font["head"].macStyle=(2 if italic else 0)|(1 if w==700 else 0)
    font["head"].created=font["head"].modified=SOURCE_EPOCH+2082844800
    font.recalcTimestamp=False
    if "CFF " in font:
        cff=font["CFF "].cff
        cff.fontNames=[ps]
        top=cff.topDictIndex[0]
        top.FullName=full
        top.FamilyName=family
        top.Weight=STYLES[w]
        top.Notice=COPYRIGHT
        top.version=VERSION


def stat(font, italic, variable, w=400):
    weights=STYLES if variable else {w:STYLES[w]}
    vals=[dict(value=k,name=v,**({"flags":2,"linkedValue":700} if k==400 else {})) for k,v in weights.items()]
    axes=[dict(tag="wght",name="Weight",values=vals),
          dict(tag="ital",name="Italic",values=[dict(value=int(italic),name="Italic" if italic else "Roman",
               **({} if italic else {"flags":2,"linkedValue":1}))])]
    buildStatTable(font,axes,elidedFallbackName="Regular",macNames=False)


def bake_required_alternates(font):
    """Map the cmap of a static instance straight to its `rvrn` alternates.

    Euro, yen and U+20B4 have bracket-layer designs from about weight 462 up.
    The variable font reaches them through GSUB FeatureVariations, and the
    instancer turns that into an unconditional `rvrn` lookup in each static
    instance. A shaping engine applies it, but a renderer that draws the cmap
    glyph without OpenType layout shows the light design at Medium to Black,
    while the static OTF (fontmake instances) carries the bracket design in its
    cmap glyph. RC3: point the static TTF/WOFF2 cmap at the substituted glyph,
    so cmap and shaped output agree in every format. The `rvrn` lookup stays and
    becomes a no-op. Returns the remapped glyph names.
    """
    if "GSUB" not in font:
        return {}
    gsub = font["GSUB"].table
    mapping = {}
    for record in gsub.FeatureList.FeatureRecord:
        if record.FeatureTag != "rvrn":
            continue
        for index in record.Feature.LookupListIndex:
            lookup = gsub.LookupList.Lookup[index]
            if lookup.LookupType != 1:
                raise RuntimeError("rvrn lookup is not a single substitution")
            for sub in lookup.SubTable:
                mapping.update(sub.mapping)
    if not mapping:
        return {}
    for table in font["cmap"].tables:
        for code, name in list(table.cmap.items()):
            if name in mapping:
                table.cmap[code] = mapping[name]
    return mapping


def clean_static(font):
    """Drop repeated points left by overlap removal in static TrueType outlines.

    A point equal to its predecessor in the same contour draws nothing; some
    rasterisers and FontBakery's overlapping-segment check flag it. Static
    instances need no interpolation compatibility, so removal is safe.
    """
    if "glyf" not in font:
        return 0
    from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
    glyf, removed = font["glyf"], 0
    for name in font.getGlyphOrder():
        g = glyf[name]
        if g.isComposite() or g.numberOfContours <= 0:
            continue
        coords, flags, ends = list(g.coordinates), list(g.flags), g.endPtsOfContours
        new_c, new_f, new_e, start = [], [], [], 0
        for end in ends:
            points = list(zip(coords[start:end + 1], flags[start:end + 1]))
            kept = []
            for i, (pt, fl) in enumerate(points):
                if kept and pt == kept[-1][0] and (fl & 1) == (kept[-1][1] & 1):
                    continue
                if kept and pt == kept[-1][0] and not (fl & 1):
                    continue  # off-curve on its own start point: a straight segment
                kept.append((pt, fl))
            while len(kept) > 1 and kept[-1][0] == kept[0][0]:
                kept.pop()
            removed += len(points) - len(kept)
            if len(kept) >= 3:
                new_c += [p for p, _ in kept]
                new_f += [f for _, f in kept]
                new_e.append(len(new_c) - 1)
            start = end + 1
        g.coordinates, g.flags, g.endPtsOfContours = GlyphCoordinates(new_c), bytearray(new_f), new_e
        g.numberOfContours = len(new_e)
        g.recalcBounds(glyf)
    sync_lsb(font)
    return removed


def sync_lsb(font):
    """Set every glyph's hmtx left side bearing to its xMin after overlap removal.

    RC3 (qa/rc3/format_parity.py): overlap removal rewrites outlines and moves
    xMin, but the instancer leaves hmtx untouched, and composites keep the lsb of
    the original outline. FreeType places TrueType glyphs from the lsb (phantom
    points), so in RC1/RC2 static TTF/WOFF2 files composites such as onesuperior,
    the fractions, Tcaron or Aacute were drawn up to 8 units off their VF position.
    Simple glyphs first, composites after (their bounds come from the components).
    """
    glyf, hmtx = font["glyf"], font["hmtx"]
    names = font.getGlyphOrder()
    fixed = 0
    for composite in (False, True):
        for name in names:
            g = glyf[name]
            if g.numberOfContours == 0 or g.isComposite() != composite:
                continue
            g.recalcBounds(glyf)
            advance, lsb = hmtx[name]
            if lsb != g.xMin:
                hmtx[name] = (advance, g.xMin)
                fixed += 1
    return fixed


def save(font,path,flavor=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    font.flavor=flavor
    font.save(path)
    font.flavor=None


def compile_variable(source, family, italic, intermediate):
    compile_source(source,intermediate,"variable")
    font=TTFont(intermediate,recalcTimestamp=False)
    # The source masters start at Light. Make the installable font open as
    # Regular while keeping the full interval and original nonlinear mapping.
    font=instantiateVariableFont(font,{"wght":(300,400,900)},inplace=True)
    names(font,family,400,italic,True)
    for inst in font["fvar"].instances:
        w=int(inst.coordinates["wght"])
        suffix=STYLES[w]
        if italic:
            suffix="Italic" if w==400 else suffix+" Italic"
        inst.subfamilyNameID=font["name"].addName(suffix,platforms=((3,1,0x409),))
        inst.postscriptNameID=font["name"].addName(family.replace(" ","")+"-"+suffix.replace(" ",""),platforms=((3,1,0x409),))
    stat(font,italic,True)
    return font


def prototype(direction):
    family="ALFA FORM "+{"A":"Quiet","B":"Signature","C":"Display"}[direction]
    source=SCRATCH/("Proof-"+direction+".glyphs")
    write_source(direction,False,family,source)
    f=compile_variable(source,family,False,SCRATCH/("Proof-"+direction+".ttf"))
    save(f,ROOT/"fonts/prototypes"/("ALFAFORM-"+direction+".woff2"),"woff2")


def display_source(path):
    """Derive the Display source from the freshly written Text roman source."""
    from display_source import widen
    font = GSFont(str(ROOT/"sources/ALFAFORMText.glyphs"))
    font.familyName = FAMILIES["display"][0]
    widen(font)
    restore_fixed_widths(font)
    font.save(str(path))


def release(direction, kind, italic):
    family, base = FAMILIES[kind]
    prefix = base+("-Italic" if italic else "")
    source = ROOT/"sources"/(prefix+".glyphs")
    if kind == "text":
        write_source(direction,italic,family,source,shared=True)
    else:
        display_source(source)
    finish = None
    if kind == "display":
        from display_source import add_pairs as finish
    else:
        # RC2 (Latin F7): five Text pairs that touched at Black, applied at integration
        # from qa/latin_rc2/proposed-text-kern-build.patch. Needs display/ on the path.
        sys.path.insert(0, str(ROOT / "display"))
        from recipes.latin_rc2 import add_text_pairs as finish
    f=compile_variable(source,family,italic,SCRATCH/(prefix+".ttf"))
    if finish:
        finish(f)
    variable=ROOT/"fonts/variable"
    save(f,variable/(prefix+"[wght].ttf"))
    save(f,variable/(prefix+"[wght].woff2"),"woff2")
    # Compile CFF directly from the editable cubic masters, preserving curves.
    cubic_dir=SCRATCH/(prefix+"-cff")
    compile_source(source,cubic_dir,"otf")
    native={}
    for otf in cubic_dir.glob("*.otf"):
        obj=TTFont(otf,recalcTimestamp=False)
        native[obj["OS/2"].usWeightClass]=obj
    for w,style in STYLES.items():
        filename=base+"-"+(("Italic" if w==400 else style+"Italic") if italic else style)
        static=instantiateVariableFont(f,{"wght":w},overlap=OverlapMode.REMOVE)
        bake_required_alternates(static)
        clean_static(static)
        names(static,family,w,italic)
        stat(static,italic,False,w)
        save(static,ROOT/"fonts/ttf"/(filename+".ttf"))
        save(static,ROOT/"fonts/woff2"/(filename+".woff2"),"woff2")
        cubic=native[w]
        if finish:
            finish(cubic)
        names(cubic,family,w,italic)
        stat(cubic,italic,False,w)
        save(cubic,ROOT/"fonts/otf"/(filename+".otf"))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target",choices=["all","release","A","B","C","roman","italic","display"],default="release")
    parser.add_argument("--direction",choices=DESIGNS,default="B")
    opts=parser.parse_args()
    SCRATCH.mkdir(exist_ok=True)
    targets={"all":["A","B","C","roman","italic","display"],"release":["roman","italic","display"]}.get(opts.target,[opts.target])
    for target in targets:
        if target in DESIGNS:
            prototype(target)
        else:
            kind="display" if target=="display" else "text"
            release(opts.direction,kind,target=="italic")
        print("Built",target,flush=True)
