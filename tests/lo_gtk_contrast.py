"""Every theme Omarchy ships must keep LibreOffice's GTK-drawn controls readable.

LibreOffice 26.8 builds GTK CSS from the scheme's UI colors
(vcl/unx/gtk3/custom-theme.cxx): checked radios/checkboxes are filled with
ActiveColor under a hardcoded rgba(17, 17, 27, 0.87) mark, and their outline
is SeparatorColor. Both need 3:1 (WCAG 1.4.11 non-text contrast).
Only Omarchy's stock themes are checked ($OMARCHY_PATH/themes), never user
themes, so a new Omarchy theme is covered as soon as it ships and a failure
means the mapping needs work. These roles matter in `omaoffice chrome
libreoffice` mode; in the default gtk mode the GTK theme draws the controls.
Run: python3 tests/lo_gtk_contrast.py  (exit 1 on any failure)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
import omaoffice  # noqa: E402
from omakit import contrast_ratio  # noqa: E402

bad = []
import omakit  # noqa: E402

stock = omakit.omarchy_path() / "themes"
themes = omakit.list_theme_slugs(Path("/nonexistent"), stock)
if not themes:
    print(f"no stock themes under {stock}")
    sys.exit(1)
for slug in themes:
    p = omaoffice.palette_from_theme(slug)
    ui = {role: p[key] for role, key in omaoffice.UI_ROLES}
    checks = {
        "checked radio fill vs mark": contrast_ratio(ui["ActiveColor"], omaoffice.LO_CHECK_INK),
        "radio outline vs window": contrast_ratio(ui["SeparatorColor"], ui["WindowColor"]),
        "menu highlight text": contrast_ratio(ui["MenuHighlightTextColor"], ui["MenuHighlightColor"]),
    }
    for name, ratio in checks.items():
        floor = 4.5 if name.endswith("text") else 3.0
        if ratio < floor:
            bad.append(f"{slug}: {name} {ratio:.2f}:1 < {floor}:1")
if bad:
    print("\n".join(bad))
    sys.exit(1)
print(f"gtk contrast: {len(themes)} Omarchy themes pass")
