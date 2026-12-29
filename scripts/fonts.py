"""Makes the small font files in frontend/app/fonts from the open-licence Fontsource packages (SIL OFL 1.1).
Only the letters, weights and widths that the store uses are kept, which takes the fonts from about 275 KB to under 100 KB a page.
Run after an update of the packages:  pip install fonttools brotli && python scripts/fonts.py"""
from io import BytesIO
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parents[1] / "frontend"
SRC, OUT = ROOT / "node_modules/@fontsource-variable", ROOT / "app/fonts"
LATIN = [*range(0x20, 0x7F), *range(0xA0, 0x180), 0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2026, 0x2122, 0x2190, 0x2191, 0x2192, 0x2193, 0x2212, 0x2248, 0x2260, 0x2264, 0x2265]
JOBS = [  # source, output, characters, axis limits
    ("inter/files/inter-latin-wght-normal", "inter", LATIN, {"wght": (400, 700)}),
    ("inter/files/inter-latin-ext-wght-normal", "inter-rupee", [0x20B9], {"wght": (400, 700)}),
    ("inter/files/inter-greek-wght-normal", "inter-omega", [0x3A9, 0x3BC], {"wght": (400, 700)}),
    ("archivo/files/archivo-latin-wdth-normal", "archivo", LATIN, {"wdth": 104, "wght": (500, 750)}),
    ("archivo/files/archivo-latin-ext-wdth-normal", "archivo-rupee", [0x20B9], {"wdth": 104, "wght": (500, 750)}),
    ("jetbrains-mono/files/jetbrains-mono-latin-wght-normal", "mono", LATIN, {"wght": (400, 600)}),
]
for src, name, chars, axes in JOBS:
    font = TTFont(SRC / f"{src}.woff2")
    o = subset.Options(layout_features=["kern", "liga", "tnum", "ccmp", "locl", "mark", "mkmk", "calt"] if name != "mono" else ["ccmp", "mark"], name_IDs=["*"], notdef_outline=True)
    s = subset.Subsetter(o)
    s.populate(unicodes=chars)
    s.subset(font)
    raw = BytesIO()
    font.save(raw)
    font = instantiateVariableFont(TTFont(BytesIO(raw.getvalue())), axes)
    font.flavor = "woff2"
    font.save(OUT / f"{name}.woff2")
    print(f"{name}: {(OUT / f'{name}.woff2').stat().st_size / 1024:.1f} KB, {len(font.getBestCmap())} characters")
