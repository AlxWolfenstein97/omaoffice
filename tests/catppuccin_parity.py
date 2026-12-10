"""OmaOffice against the files Catppuccin's LibreOffice port ships.

Feeds Catppuccin's own Mocha and Latte palettes (tests/reference/*/colors.toml,
in Omarchy slots) to OmaOffice and compares every document color with
catppuccin-{mocha,latte}-blue.xcu from catppuccin/libreoffice, value for value.
Run: python3 tests/catppuccin_parity.py  (exit 1 on any mismatch)
"""
import os
import re
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
ref = here / "reference"
os.environ["OMARCHY_PATH"] = str(ref)          # stock themes = the two flavors
os.environ["OMAOFFICE_HOME"] = str(ref / ".no-home")  # no user themes
sys.path.insert(0, str(here.parent / "lib"))
import omaoffice  # noqa: E402

# Catppuccin roles OmaOffice deliberately does not match, with the reason.
ALLOWED = {
    "LinksVisited": "mauve; Omarchy has a single magenta slot, which carries pink",
    "BASICNumber": "mauve; same reason",
    "ObjectBoundaries": "not in LibreOffice 26.8's ColorScheme schema",
    "WriterScriptIndicator": "not in LibreOffice 26.8's ColorScheme schema",
}


def nodes(xml: str) -> dict[str, tuple[int, bool | None]]:
    out = {}
    for name, body in re.findall(r'<node oor:name="([A-Za-z0-9]+)">(.*?)</node>', xml):
        color = int(re.search(r'"Color"[^>]*><value>(\d+)<', body).group(1))
        vis = re.search(r'"IsVisible"[^>]*><value>(true|false)<', body)
        out[name] = (color, None if vis is None else vis.group(1) == "true")
    return out


def main() -> int:
    bad, checked = [], 0
    for flavor in ("mocha", "latte"):
        want = nodes((ref / f"catppuccin-{flavor}-blue.xcu").read_text(encoding="utf-8"))
        got = nodes(omaoffice.render_scheme_item(omaoffice.palette_from_theme(flavor)))
        for role, (color, visible) in want.items():
            if role in ALLOWED:
                continue
            checked += 1
            if role not in got:
                bad.append(f"{flavor} {role}: missing")
                continue
            if got[role][0] != color:
                bad.append(f"{flavor} {role}: #{got[role][0]:06x}, Catppuccin ships #{color:06x}")
            if visible and got[role][1] is not True:
                bad.append(f"{flavor} {role}: IsVisible should be true")
    if bad:
        print("\n".join(bad))
        return 1
    print(f"catppuccin parity: {checked} roles match the shipped Mocha and Latte files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
