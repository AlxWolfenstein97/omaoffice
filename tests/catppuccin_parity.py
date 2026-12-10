"""Check that OmaOffice gives every LibreOffice document role the palette slot
Catppuccin's own LibreOffice port gives it (templates/libreoffice-xcu.tera),
using stock Omarchy Catppuccin as input.

Omarchy's Catppuccin palette is not byte-identical to Catppuccin Mocha, so this
compares *slots*: where Catppuccin uses surface0, OmaOffice must use Omarchy's
lighter_background, and so on. Run: python3 tests/catppuccin_parity.py
(exit 1 on any mismatch).
"""
import re
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "lib"))
import omaoffice  # noqa: E402

# Catppuccin slot -> Omarchy slot. Mauve has no Omarchy slot; Omarchy's
# purple resolves to magenta, which is what OmaOffice uses for it.
SLOT = {
    "base": "background", "crust": "darker_background", "surface0": "lighter_background",
    "surface2": "muted", "text": "foreground", "accent": "accent", "blue": "blue",
    "green": "green", "yellow": "yellow", "red": "red", "teal": "cyan",
    "pink": "magenta", "mauve": "magenta", "peach": "orange",
}

# Role -> Catppuccin slot, from catppuccin/libreoffice templates/libreoffice-xcu.tera.
CATPPUCCIN = {
    "Links": "accent", "Spell": "red", "Shadow": "text", "CalcGrid": "surface2",
    "CalcText": "accent", "DocColor": "base", "DrawGrid": "surface0",
    "HTMLSGML": "blue", "CalcValue": "blue", "SQLComment": "blue", "BASICComment": "blue",
    "CalcPageBreak": "blue", "CalcPageBreakManual": "blue", "WriterPageBreaks": "blue",
    "FontColor": "text", "HTMLUnknown": "text", "SQLOperator": "text", "WriterDirectCursor": "text",
    "SQLNumber": "green", "BASICOperator": "green", "CalcFormula": "green", "HTMLComment": "green",
    "SQLIdentifier": "green", "SQLString": "yellow", "BASICString": "yellow",
    "SmartTags": "pink", "CalcReference": "pink", "BASICError": "red", "HTMLKeyword": "red",
    "CalcDetectiveError": "red", "SQLKeyword": "teal", "CalcDetective": "teal",
    "BASICIdentifier": "teal", "WriterHeaderFooterMark": "teal", "BASICNumber": "mauve",
    "BASICKeyword": "peach", "SQLParameter": "peach", "LinksVisited": "mauve",
    "AppBackground": "crust", "DocBoundaries": "base", "TableBoundaries": "base",
    "WriterIdxShadings": "base", "WriterFieldShadings": "base", "WriterSectionBoundaries": "base",
    "WriterTextGrid": "base", "CalcNotesBackground": "base", "CalcPageBreakAutomatic": "base",
    "CalcProtectedBackground": "base",
}
# Catppuccin sets these visibility flags to true.
VISIBLE = {"Links", "Shadow", "DrawGrid", "WriterDirectCursor", "LinksVisited", "DocBoundaries",
           "TableBoundaries", "WriterIdxShadings", "WriterFieldShadings", "WriterSectionBoundaries"}


def main() -> int:
    palette = omaoffice.palette_from_theme("catppuccin")
    item = omaoffice.render_scheme_item(palette)
    nodes = dict(re.findall(r'<node oor:name="([A-Za-z0-9]+)">(.*?)</node>', item))
    bad = []
    for role, cslot in CATPPUCCIN.items():
        body = nodes.get(role)
        if body is None:
            bad.append(f"{role}: missing")
            continue
        got = int(re.search(r'"Color"[^>]*><value>(\d+)<', body).group(1))
        want = omaoffice.lo_int(palette[SLOT[cslot]])
        if got != want:
            bad.append(f"{role}: #{got:06x}, Catppuccin slot {cslot} → #{want:06x}")
        if role in VISIBLE and "<value>true</value>" not in body:
            bad.append(f"{role}: IsVisible should be true")
    if bad:
        print("\n".join(bad))
        return 1
    print(f"catppuccin parity: {len(CATPPUCCIN)} roles match")
    return 0


if __name__ == "__main__":
    sys.exit(main())
