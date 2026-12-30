#!/usr/bin/env python3
"""OmaOffice — a Catppuccin-shaped LibreOffice extender for Omarchy.

Writes one "Omarchy" color scheme into the LibreOffice profile
(registrymodifications.xcu) with Catppuccin's LibreOffice port's color layout,
filled from the theme's colors.toml (tests/catppuccin_parity.py compares it
with the files Catppuccin ships). LibreOffice stays on the backend Omarchy
ships (GTK); the GTK theme, Chroma when installed, draws the chrome.
A matching .soc palette lands in user/config for the color pickers.
Mockups are illustrative Writer chrome, not live captures.
"""

from __future__ import annotations

import argparse
import fcntl
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape, unescape

import omakit
from omakit import (
    active_border_colors,
    paint_wallpaper,
    window_border,
    atomic_write,
    contrast_ratio,
    ensure_extender_parent,
    hex_to_rgb,
    input_token as _input_token,
    mix,
    normalize_style_extender_menu_order,
    omarchy_path,
    parse_hex,
    pretty_name,
    preview_fresh as _preview_fresh,
    preview_meta_path as _preview_meta_path,
    preview_pool as _preview_pool,
    prewarm_picker_cache as _prewarm_picker_cache,
    remove_marked,
    slugify,
    write_preview_meta as _write_preview_meta,
)


class _PilProxy:
    """Lazy PIL module stand-in — set/sync never need Pillow."""

    __slots__ = ("_name", "_mod")

    def __init__(self, name: str):
        object.__setattr__(self, "_name", name)
        object.__setattr__(self, "_mod", None)

    def _load(self):
        mod = object.__getattribute__(self, "_mod")
        if mod is not None:
            return mod
        from PIL import Image as _Image, ImageDraw as _ImageDraw, ImageFont as _ImageFont

        mapping = {"Image": _Image, "ImageDraw": _ImageDraw, "ImageFont": _ImageFont}
        for key, value in mapping.items():
            object.__setattr__(globals()[key], "_mod", value)
        return object.__getattribute__(self, "_mod")

    def __getattr__(self, item: str):
        return getattr(self._load(), item)


Image = _PilProxy("Image")
ImageDraw = _PilProxy("ImageDraw")
ImageFont = _PilProxy("ImageFont")

PLUGIN_ID = "io.github.alxwolfenstein97.omaoffice"
SCHEME_NAME = "Omarchy"
PALETTE_FILE = "omarchy.soc"
# Marker so uninstall only removes a palette file OmaOffice wrote.
PALETTE_MARKER = f"<!-- {PLUGIN_ID} -->"

# LibreOffice enums (include/vcl/themecolors.hxx): ThemeState ENABLED = 1,
# AppearanceMode LIGHT = 1 / DARK = 2.
THEME_DISABLED = 0
THEME_ENABLED = 1
APPEARANCE_AUTO = 0
APPEARANCE_LIGHT = 1
APPEARANCE_DARK = 2

XCU_HEAD = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<oor:items xmlns:oor="http://openoffice.org/2001/registry" '
    'xmlns:xs="http://www.w3.org/2001/XMLSchema" '
    'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">\n'
)
XCU_TAIL = "</oor:items>\n"

SCHEME_PATH = "/org.openoffice.Office.UI/ColorScheme/ColorSchemes"
CURRENT_PATH = "/org.openoffice.Office.UI/ColorScheme"
APPEARANCE_PATH = "/org.openoffice.Office.Common/Appearance"
MISC_PATH = "/org.openoffice.Office.Common/Misc"
# Single-prop items OmaOffice owns: (item path, prop name).
OWNED_PROPS = (
    (CURRENT_PATH, "CurrentColorScheme"),
    (APPEARANCE_PATH, "LibreOfficeTheme"),
    (APPEARANCE_PATH, "ApplicationAppearance"),
    (APPEARANCE_PATH, "UseOnlyWhiteDocBackground"),
    (MISC_PATH, "NotebookbarColorTransparency"),
)
# Ink LibreOffice's GTK theme hardcodes on checked radios and checkboxes
# (vcl/unx/gtk3/custom-theme.cxx: rgba(17, 17, 27, 0.87)).
LO_CHECK_INK = "#11111b"


def home() -> Path:
    return Path(os.environ.get("OMAOFFICE_HOME", Path.home())).expanduser()


def plugin_dir() -> Path:
    override = os.environ.get("OMAOFFICE_PLUGIN_DIR")
    if override:
        return Path(override).expanduser()
    return Path(__file__).resolve().parent.parent


def paths() -> dict[str, Path]:
    h = home()
    return {
        "user_themes": h / ".config/omarchy/themes",
        "stock_themes": omarchy_path() / "themes",
        "state": Path(os.environ.get("OMAOFFICE_STATE_DIR", h / ".local/state/omarchy/omaoffice")),
        "cache": Path(os.environ.get("OMAOFFICE_CACHE_DIR", h / ".cache/omarchy/omaoffice")),
        "menu": h / ".config/omarchy/extensions/omarchy-menu.jsonc",
        "current_theme_name": h / ".local/state/omarchy/current/theme.name",
        "hyprland": h / ".config/hypr/hyprland.lua",
        "hypr_envs": h / ".config/hypr/omaoffice-envs.lua",
        "env_d": h / ".config/environment.d/99-omaoffice.conf",
    }


def note(msg: str) -> None:
    print(f"omaoffice: {msg}", file=sys.stderr)


# --------------------------------------------------------------------------- profiles


def profile_dirs() -> list[Path]:
    """Every LibreOffice user profile (native and Flatpak), creating the native one.

    LibreOffice keeps its profile under a numbered folder (``4`` today); the
    references glob it, and so do we. When LibreOffice has never been started
    there is no profile yet: seed ``libreoffice/4/user`` so the first launch
    already comes up themed. LibreOffice merges an existing
    registrymodifications.xcu into the profile it builds.
    """
    override = os.environ.get("OMAOFFICE_PROFILE_DIRS")
    if override:
        return [Path(p) for p in override.split(":") if p]
    h = home()
    config = Path(os.environ.get("XDG_CONFIG_HOME", h / ".config"))
    found: list[Path] = []
    for pattern in (
        str(config / "libreoffice" / "*" / "user"),
        str(h / ".var/app/org.libreoffice.LibreOffice/config/libreoffice/*/user"),
    ):
        found.extend(Path(p) for p in sorted(glob.glob(pattern)) if Path(p).is_dir())
    if not any(str(p).startswith(str(config)) for p in found):
        native = config / "libreoffice" / "4" / "user"
        if shutil.which("soffice") or shutil.which("libreoffice") or native.parent.is_dir():
            native.mkdir(parents=True, exist_ok=True)
            found.insert(0, native)
    return found


def libreoffice_running() -> bool:
    if os.environ.get("OMAOFFICE_ASSUME_RUNNING") is not None:
        return os.environ["OMAOFFICE_ASSUME_RUNNING"] == "1"
    # Match the process name, never the command line: -f also matches any
    # shell or editor whose arguments merely mention soffice.bin.
    for name in ("soffice.bin", "oosplash"):
        try:
            result = subprocess.run(
                ["pgrep", "-u", str(os.getuid()), "-x", name],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        except FileNotFoundError:
            return False
        if result.returncode == 0:
            return True
    return False


# --------------------------------------------------------------------------- palette


def on_color(base: str, candidates: list[str]) -> str:
    """Best-reading candidate on ``base`` by WCAG contrast (Chroma's rule).

    Falls back to black or white only when the theme's own text colors cannot
    reach 4.5:1 and plain ink does better."""
    best = max(candidates, key=lambda c: contrast_ratio(c, base))
    if contrast_ratio(best, base) < 4.5:
        plain = max(("#000000", "#ffffff"), key=lambda c: contrast_ratio(c, base))
        if contrast_ratio(plain, base) > contrast_ratio(best, base):
            best = plain
    return best


def theme_dir(slug: str) -> Path | None:
    return omakit.theme_dir(slug, paths()["user_themes"], paths()["stock_themes"])


def list_theme_slugs() -> list[str]:
    return omakit.list_theme_slugs(paths()["user_themes"], paths()["stock_themes"])


def current_omarchy_slug() -> str | None:
    return omakit.current_omarchy_slug(paths()["current_theme_name"])


def current_omaoffice_slug() -> str | None:
    current = paths()["state"] / "current"
    if current.is_file():
        return slugify(current.read_text(encoding="utf-8").strip())
    return None


def palette_from_theme(slug: str) -> dict[str, Any]:
    directory = theme_dir(slug)
    if directory is None:
        raise FileNotFoundError(f"theme not found or missing colors.toml: {slug}")
    raw = omakit.resolved_colors(directory / "colors.toml")
    mode = (raw.get("mode") or raw.get("theme_type") or "dark").strip().lower()
    dark = mode != "light"

    def col(fallback: str, *keys: str) -> str:
        for key in keys:
            if raw.get(key):
                return parse_hex(raw[key], fallback)
        return parse_hex("", fallback)

    background = col("#1e1e2e", "background")
    foreground = col("#cdd6f4", "foreground")
    accent = col("#89b4fa", "accent", "blue")
    t = {
        "background": background,
        "foreground": foreground,
        "accent": accent,
        "dark_background": col(omakit.darken(background, 0.15), "dark_background"),
        "darker_background": col(omakit.darken(background, 0.35), "darker_background"),
        "lighter_background": col(omakit.lighten(background, 0.12), "lighter_background"),
        "selection": col(omakit.lighten(background, 0.18), "selection", "selection_background"),
        "muted": col("#585b70", "muted", "color8"),
        "dark_foreground": col("#6c7086", "dark_foreground", "muted"),
        "light_foreground": col(foreground, "light_foreground", "foreground"),
        "red": col(accent, "red", "color1"),
        "green": col(accent, "green", "color2"),
        "yellow": col(accent, "yellow", "color3"),
        "blue": col(accent, "blue", "color4"),
        "magenta": col(accent, "magenta", "purple", "color5"),
        "cyan": col(accent, "cyan", "color6"),
        "orange": col(accent, "orange", "yellow"),
    }

    # UI surfaces: Omarchy's own layout (qtengine.colors.tpl), which Chroma
    # follows too: chrome on dark_background, content on background.
    window_bg = t["dark_background"]
    view_bg = t["background"]
    surface_bg = t["background"]
    headerbar_bg = t["dark_background"]
    border = mix(window_bg, foreground, 0.18 if dark else 0.22)
    ink = [t["background"], t["foreground"]]
    # The open menubar item sits on the menubar; light palettes often put
    # selection and darker_background within a shade of each other, so the
    # highlight vanished. Fall back to an accent wash when it does.
    menubar_hl = t["selection"]
    if contrast_ratio(menubar_hl, headerbar_bg) < 1.25:
        menubar_hl = mix(accent, headerbar_bg, 0.55)

    # Non-text contrast (WCAG 1.4.11, 3:1). LibreOffice's GTK theme draws
    # check/radio outlines in SeparatorColor and fills checked ones with
    # ActiveColor under a hardcoded near-black mark, so both must hold up.
    outline = next(
        (c for c in (t["muted"], t["dark_foreground"], foreground) if contrast_ratio(c, window_bg) >= 3),
        foreground,
    )
    active = accent
    for step in range(11):
        if contrast_ratio(active, LO_CHECK_INK) >= 3:
            break
        active = mix(accent, "#ffffff", step / 10)

    return {
        "slug": slugify(slug),
        "name": pretty_name(slug),
        "dark": dark,
        **t,
        "window_bg": window_bg,
        "view_bg": view_bg,
        "surface_bg": surface_bg,
        "headerbar_bg": headerbar_bg,
        "border": border,
        "outline": outline,
        "active": active,
        "on_accent": on_color(accent, ink),
        "on_selection": on_color(t["selection"], ink),
        "menubar_hl": menubar_hl,
        "on_menubar_hl": on_color(menubar_hl, ink),
    }


# Document roles — Catppuccin's LibreOffice port (templates/libreoffice-xcu.tera),
# with Catppuccin slots translated to Omarchy ones (base → background,
# crust → darker_background, surface0 → lighter_background, surface2 → muted,
# text → foreground, teal → cyan, pink/mauve → magenta, peach → orange).
# (role, palette key, IsVisible or None)
DOC_ROLES: tuple[tuple[str, str, bool | None], ...] = (
    ("DocColor", "background", None),
    ("DocBoundaries", "background", True),
    ("AppBackground", "darker_background", None),
    ("TableBoundaries", "background", True),
    ("FontColor", "foreground", None),
    ("Links", "accent", True),
    ("LinksVisited", "magenta", True),
    ("Spell", "red", None),
    ("SmartTags", "magenta", None),
    ("Shadow", "foreground", True),
    ("WriterTextGrid", "background", None),
    ("WriterFieldShadings", "background", True),
    ("WriterIdxShadings", "background", True),
    ("WriterDirectCursor", "foreground", True),
    ("WriterSectionBoundaries", "background", True),
    ("WriterHeaderFooterMark", "cyan", None),
    ("WriterPageBreaks", "blue", None),
    ("HTMLSGML", "blue", None),
    ("HTMLComment", "green", None),
    ("HTMLKeyword", "red", None),
    ("HTMLUnknown", "foreground", None),
    ("CalcGrid", "muted", None),
    ("CalcPageBreak", "blue", None),
    ("CalcPageBreakManual", "blue", None),
    ("CalcPageBreakAutomatic", "background", None),
    ("CalcDetective", "cyan", None),
    ("CalcDetectiveError", "red", None),
    ("CalcReference", "magenta", None),
    ("CalcNotesBackground", "background", None),
    ("CalcValue", "blue", None),
    ("CalcFormula", "green", None),
    ("CalcText", "accent", None),
    ("CalcProtectedBackground", "background", None),
    ("DrawGrid", "lighter_background", True),
    ("BASICIdentifier", "cyan", None),
    ("BASICComment", "blue", None),
    ("BASICNumber", "magenta", None),
    ("BASICString", "yellow", None),
    ("BASICOperator", "green", None),
    ("BASICKeyword", "orange", None),
    ("BASICError", "red", None),
    ("SQLIdentifier", "green", None),
    ("SQLNumber", "green", None),
    ("SQLString", "yellow", None),
    ("SQLOperator", "foreground", None),
    ("SQLKeyword", "cyan", None),
    ("SQLParameter", "orange", None),
    ("SQLComment", "blue", None),
)

# UI roles (LibreOffice 24.8+ theming). No upstream port sets these; they
# follow Chroma's GTK mapping. (role, palette key)
UI_ROLES: tuple[tuple[str, str], ...] = (
    ("WindowColor", "window_bg"),
    ("WindowTextColor", "foreground"),
    ("BaseColor", "view_bg"),
    ("ButtonColor", "surface_bg"),
    ("ButtonTextColor", "foreground"),
    ("AccentColor", "accent"),
    ("DisabledColor", "muted"),
    ("DisabledTextColor", "dark_foreground"),
    ("ShadowColor", "darker_background"),
    ("SeparatorColor", "outline"),
    ("FaceColor", "window_bg"),
    ("ActiveColor", "active"),
    ("ActiveTextColor", "foreground"),
    ("ActiveBorderColor", "border"),
    ("FieldColor", "view_bg"),
    ("MenuBarColor", "headerbar_bg"),
    ("MenuBarTextColor", "foreground"),
    ("MenuBarHighlightColor", "menubar_hl"),
    ("MenuBarHighlightTextColor", "on_menubar_hl"),
    ("MenuColor", "surface_bg"),
    ("MenuTextColor", "foreground"),
    ("MenuHighlightColor", "accent"),
    ("MenuHighlightTextColor", "on_accent"),
    ("MenuBorderColor", "border"),
    ("InactiveColor", "window_bg"),
    ("InactiveTextColor", "dark_foreground"),
    ("InactiveBorderColor", "border"),
)


def lo_int(color: str) -> int:
    r, g, b = hex_to_rgb(color)
    return (r << 16) | (g << 8) | b


def render_scheme_item(palette: dict[str, Any]) -> str:
    nodes: list[str] = []
    for role, key, visible in DOC_ROLES:
        props = f'<prop oor:name="Color" oor:op="fuse"><value>{lo_int(palette[key])}</value></prop>'
        if visible is not None:
            props += (
                f'<prop oor:name="IsVisible" oor:op="fuse"><value>{"true" if visible else "false"}'
                "</value></prop>"
            )
        nodes.append(f'<node oor:name="{role}">{props}</node>')
    for role, key in UI_ROLES:
        nodes.append(
            f'<node oor:name="{role}"><prop oor:name="Color" oor:op="fuse">'
            f"<value>{lo_int(palette[key])}</value></prop></node>"
        )
    return (
        f'<item oor:path="{SCHEME_PATH}"><node oor:name="{SCHEME_NAME}" oor:op="replace">'
        + "".join(nodes)
        + "</node></item>"
    )


def prop_item(path: str, name: str, value: str) -> str:
    return (
        f'<item oor:path="{path}"><prop oor:name="{name}" oor:op="fuse">'
        f"<value>{escape(value)}</value></prop></item>"
    )


CHROME_MODES = ("gtk", "qt", "libreoffice")
DEFAULT_CHROME = "gtk"


def chrome_mode() -> str:
    """Who draws LibreOffice's window chrome (menus, toolbars, dialogs).

    gtk (default): LibreOffice stays on the backend Omarchy ships (GTK), so
    the GTK theme draws the chrome: stock Adwaita, or Chroma when installed.
    OmaOffice changes only colors, never the backend, unless asked.
    qt: opt-in. LibreOffice runs on its Qt backend, so Omarchy's qtengine
    colors it like other Qt apps (sets SAL_USE_VCLPLUGIN=qt6).
    libreoffice: GTK backend with LibreOffice's own UI theming painting the
    chrome from the scheme's UI colors. It hardcodes a few details, such as
    GNOME's red on "Don't Save"."""
    try:
        mode = (paths()["state"] / "chrome").read_text(encoding="utf-8").strip()
    except OSError:
        return DEFAULT_CHROME
    return mode if mode in CHROME_MODES else DEFAULT_CHROME


HYPR_START = "-- omaoffice:start"
HYPR_END = "-- omaoffice:end"
ENV_NAME = "SAL_USE_VCLPLUGIN"  # read by LibreOffice only


def _drop_owned(path: Path) -> None:
    try:
        if "Generated by OmaOffice" in path.read_text(encoding="utf-8"):
            path.unlink()
    except OSError:
        pass


def _systemd_env(value: str | None) -> None:
    """Make the next launch see the change without a re-login (live session only)."""
    if home() != Path.home():
        return
    cmd = (["systemctl", "--user", "set-environment", f"{ENV_NAME}={value}"] if value
           else ["systemctl", "--user", "unset-environment", ENV_NAME])
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        pass


def ensure_chrome_env() -> None:
    """Qt mode sets SAL_USE_VCLPLUGIN=qt6 the way OmaCursor sets XCURSOR_THEME:
    a generated Hyprland env file required from hyprland.lua, plus
    environment.d for uwsm/systemd launches. Other modes remove it."""
    p = paths()
    if chrome_mode() != "qt":
        remove_chrome_env()
        return
    header = f"Generated by OmaOffice ({PLUGIN_ID}); do not edit by hand."
    lua = f'-- {header}\nhl.env("{ENV_NAME}", "qt6")\n'
    conf = f"# {header}\n{ENV_NAME}=qt6\n"
    # Written only when they change: Hyprland reloads its config when a file
    # it reads is written, and a reload drops the screen zoom.
    for path, text in ((p["hypr_envs"], lua), (p["env_d"], conf)):
        omakit.write_if_changed(path, text)
    hl = p["hyprland"]
    if hl.is_file():
        content = hl.read_text(encoding="utf-8")
        block = f'{HYPR_START}\nrequire("hypr.omaoffice-envs")\n{HYPR_END}\n'
        content = omakit.insert_after_autostart(
            omakit.remove_marked_block(content, HYPR_START, HYPR_END), block)
        omakit.write_if_changed(hl, content)
    _systemd_env("qt6")


def remove_chrome_env() -> None:
    p = paths()
    had = p["hypr_envs"].exists() or p["env_d"].exists()
    _drop_owned(p["hypr_envs"])
    _drop_owned(p["env_d"])
    hl = p["hyprland"]
    if hl.is_file():
        content = hl.read_text(encoding="utf-8")
        if HYPR_START in content:
            had = True
            atomic_write(hl, omakit.remove_marked_block(content, HYPR_START, HYPR_END))
    if not had:
        return
    _systemd_env(None)
    # Hyprland keeps an env it once set even after the line is gone from its
    # config; blank it so keybind launches fall back to LibreOffice's default
    # backend now (an empty SAL_USE_VCLPLUGIN counts as unset). Login clears it.
    if home() == Path.home() and shutil.which("hyprctl") and os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        try:
            subprocess.run(["hyprctl", "eval", f'hl.env("{ENV_NAME}", "")'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            pass


def appearance_for(palette: dict[str, Any]) -> int:
    """LibreOffice's light/dark mode, which also picks its icon set.

    Only LibreOffice's own UI theming needs it forced to the theme. Under GTK
    or Qt the toolkit draws the toolbars, so Automatic follows the toolkit:
    stock Omarchy keeps GTK dark on light themes too, and a forced Light there
    gave dark icons on a dark toolbar."""
    if chrome_mode() != "libreoffice":
        return APPEARANCE_AUTO
    return APPEARANCE_DARK if palette["dark"] else APPEARANCE_LIGHT


def owned_items(palette: dict[str, Any]) -> list[str]:
    return [
        render_scheme_item(palette),
        prop_item(CURRENT_PATH, "CurrentColorScheme", SCHEME_NAME),
        prop_item(
            APPEARANCE_PATH,
            "LibreOfficeTheme",
            str(THEME_ENABLED if chrome_mode() == "libreoffice" else THEME_DISABLED),
        ),
        prop_item(
            APPEARANCE_PATH,
            "ApplicationAppearance",
            str(appearance_for(palette)),
        ),
        # Default true keeps the page white whatever the scheme says; the
        # references paint the page, so let DocColor through.
        prop_item(APPEARANCE_PATH, "UseOnlyWhiteDocBackground", "false"),
        # The Tabbed UI merges a fixed per-app color (Writer blue #1a85d1,
        # Calc green, ...) into its background; 255 keeps the theme's own.
        prop_item(MISC_PATH, "NotebookbarColorTransparency", "255"),
    ]


def live_payload(palette: dict[str, Any]) -> dict[str, Any]:
    """owned_items() for the live extension: the same values, typed for
    LibreOffice's configuration API (extension/omaoffice_live.py)."""
    roles: dict[str, dict[str, Any]] = {}
    for role, key, visible in DOC_ROLES:
        roles[role] = {"Color": lo_int(palette[key])}
        if visible is not None:
            roles[role]["IsVisible"] = visible
    for role, key in UI_ROLES:
        roles[role] = {"Color": lo_int(palette[key])}
    theme = THEME_ENABLED if chrome_mode() == "libreoffice" else THEME_DISABLED
    return {
        "scheme_path": SCHEME_PATH,
        "scheme_name": SCHEME_NAME,
        "roles": roles,
        "props": [
            [CURRENT_PATH, "CurrentColorScheme", "string", SCHEME_NAME],
            [APPEARANCE_PATH, "LibreOfficeTheme", "short", theme],
            [APPEARANCE_PATH, "ApplicationAppearance", "short", appearance_for(palette)],
            [APPEARANCE_PATH, "UseOnlyWhiteDocBackground", "boolean", False],
            [MISC_PATH, "NotebookbarColorTransparency", "long", 255],
        ],
    }


LIVE_ID = "io.github.alxwolfenstein97.omaoffice.live"


def live_oxt() -> Path:
    """Zip extension/ into the cache as the .oxt unopkg installs."""
    import zipfile
    src = plugin_dir() / "extension"
    out = paths()["cache"] / "omaoffice-live.oxt"
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(src.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                z.write(f, f.relative_to(src).as_posix())
    return out


def live_install(*, quiet: bool = False) -> bool:
    """Register the live extension with LibreOffice (user scope). unopkg
    can't while LibreOffice runs, so the close-waiter retries then."""
    unopkg = shutil.which("unopkg")
    if not unopkg:
        return False
    import hashlib
    digest = hashlib.sha256()
    for f in sorted((plugin_dir() / "extension").rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts:
            digest.update(f.relative_to(plugin_dir()).as_posix().encode() + f.read_bytes())
    stamp = paths()["state"] / "live-installed"
    if stamp.is_file() and stamp.read_text().strip() == digest.hexdigest():
        return True
    if libreoffice_running():
        atomic_write(paths()["state"] / "live-pending", "install\n")
        spawn_waiter()
        if not quiet:
            note("live colors: added when LibreOffice closes")
        return False
    r = subprocess.run([unopkg, "add", "--force", "--suppress-license", str(live_oxt())],
                       capture_output=True, text=True, timeout=120)
    (paths()["state"] / "live-pending").unlink(missing_ok=True)
    if r.returncode == 0:
        atomic_write(stamp, digest.hexdigest() + "\n")
    if not quiet:
        note("live colors: extension added to LibreOffice" if r.returncode == 0
             else f"live colors: unopkg failed: {(r.stderr or r.stdout).strip()[-200:]}")
    return r.returncode == 0


def live_remove() -> bool:
    unopkg = shutil.which("unopkg")
    if not unopkg or libreoffice_running():
        return False
    r = subprocess.run([unopkg, "remove", LIVE_ID], capture_output=True, text=True, timeout=120)
    for name in ("live.json", "live.alive", "live.error", "live-pending", "live-installed"):
        (paths()["state"] / name).unlink(missing_ok=True)
    return r.returncode == 0 or "no such" in (r.stderr + r.stdout).lower()


def live_extension_running() -> bool:
    """The extension touches live.alive every second while LibreOffice runs."""
    try:
        return time.time() - (paths()["state"] / "live.alive").stat().st_mtime < 5
    except OSError:
        return False


# --------------------------------------------------------------------------- xcu editing


def _scheme_re() -> re.Pattern[str]:
    return re.compile(
        r'[ \t]*<item oor:path="' + re.escape(SCHEME_PATH) + r'"><node oor:name="'
        + re.escape(SCHEME_NAME) + r'"[^>]*>.*?</item>[ \t]*\n?',
        re.S,
    )


def _prop_re(path: str, name: str) -> re.Pattern[str]:
    return re.compile(
        r'[ \t]*<item oor:path="' + re.escape(path) + r'"><prop oor:name="' + re.escape(name)
        + r'"[^>]*>.*?</item>[ \t]*\n?',
        re.S,
    )


def read_prop(content: str, path: str, name: str) -> str | None:
    m = _prop_re(path, name).search(content)
    if not m:
        return None
    v = re.search(r"<value>(.*?)</value>", m.group(0), re.S)
    return v.group(1) if v else ""


def strip_owned(content: str) -> str:
    content = _scheme_re().sub("", content)
    for path, name in OWNED_PROPS:
        content = _prop_re(path, name).sub("", content)
    return content


def with_items(content: str, items: list[str]) -> str:
    if not content.strip():
        content = XCU_HEAD + XCU_TAIL
    idx = content.rfind("</oor:items>")
    if idx < 0:
        raise RuntimeError("registrymodifications.xcu has no closing </oor:items>")
    head = content[:idx]
    if not head.endswith("\n"):
        head += "\n"
    return head + "".join(item + "\n" for item in items) + content[idx:]


def previous_values_file(profile: Path) -> Path:
    key = re.sub(r"[^A-Za-z0-9]+", "_", str(profile)).strip("_")
    return paths()["state"] / "previous" / f"{key}.json"


def remember_previous(profile: Path, content: str) -> None:
    """Record the user's own values once, so uninstall can put them back."""
    target = previous_values_file(profile)
    if target.is_file():
        return
    saved = {f"{path}|{name}": read_prop(content, path, name) for path, name in OWNED_PROPS}
    atomic_write(target, json.dumps(saved, indent=2) + "\n")
    backup = paths()["state"] / "backup" / (target.stem + ".registrymodifications.xcu")
    if content and not backup.exists():
        atomic_write(backup, content)


def write_profile(profile: Path, palette: dict[str, Any]) -> None:
    xcu = profile / "registrymodifications.xcu"
    content = xcu.read_text(encoding="utf-8") if xcu.is_file() else ""
    remember_previous(profile, content)
    updated = with_items(strip_owned(content), owned_items(palette))
    if updated != content:
        atomic_write(xcu, updated)
    atomic_write(profile / "config" / PALETTE_FILE, render_soc(palette))


def restore_profile(profile: Path) -> bool:
    xcu = profile / "registrymodifications.xcu"
    if not xcu.is_file():
        return False
    content = xcu.read_text(encoding="utf-8")
    saved_file = previous_values_file(profile)
    if not saved_file.is_file() and not _scheme_re().search(content):
        return False  # already restored, or never painted: these values are yours
    stripped = strip_owned(content)
    restore: list[str] = []
    if saved_file.is_file():
        try:
            saved = json.loads(saved_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        for path, name in OWNED_PROPS:
            value = saved.get(f"{path}|{name}")
            if value is not None:
                restore.append(prop_item(path, name, unescape(value)))
    updated = with_items(stripped, restore) if restore else stripped
    if updated != content:
        atomic_write(xcu, updated)
    soc = profile / "config" / PALETTE_FILE
    if soc.is_file() and PALETTE_MARKER in soc.read_text(encoding="utf-8", errors="ignore"):
        soc.unlink()
    return True


# --------------------------------------------------------------------------- .soc palette


# Catppuccin's .soc palette, name for name and in its order (their names come
# from Dracula's palette). Three of their colors have no Omarchy slot and take
# the nearest one: rosewater -> foreground, sky -> cyan, mauve -> magenta.
SOC_ROLES = (
    ("Background", "background"),
    ("Current Line", "accent"),
    ("Comment", "lighter_background"),
    ("Foreground", "foreground"),
    ("Green", "green"),
    ("Cyan", "cyan"),
    ("Purple", "magenta"),
    ("Pink", "magenta"),
    ("Red", "red"),
    ("Orange", "orange"),
    ("Yellow", "yellow"),
)


def render_soc(palette: dict[str, Any]) -> str:
    rows = "\n".join(
        f'  <draw:color draw:name="{name}" draw:color="{palette[key]}"/>'
        for name, key in SOC_ROLES
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
{PALETTE_MARKER}
<office:color-table xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:svg="http://www.w3.org/2000/svg" xmlns:ooo="http://openoffice.org/2004/office">
{rows}
</office:color-table>
"""


# --------------------------------------------------------------------------- apply


def notify(title: str, body: str) -> None:
    for cmd in (["omarchy-notification-send", title, body], ["notify-send", title, body]):
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False, timeout=5)
            return
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue


def apply_now(slug: str) -> list[Path]:
    palette = palette_from_theme(slug)
    written = []
    for profile in profile_dirs():
        write_profile(profile, palette)
        written.append(profile)
    return written


def spawn_waiter() -> None:
    """LibreOffice rewrites registrymodifications.xcu when it quits, so an edit
    made while it runs would be lost. Queue the theme and apply it on exit."""
    if os.environ.get("OMAOFFICE_NO_WAITER") == "1":  # tests drive the waiter themselves
        return
    subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), "apply-when-closed"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        env={**os.environ, "OMAOFFICE_PLUGIN_DIR": str(plugin_dir())},
    )


def set_theme(slug: str, *, quiet: bool = False) -> int:
    slug = slugify(slug)
    if theme_dir(slug) is None:
        note(f"theme not found: {slug}")
        return 1
    state = paths()["state"]
    state.mkdir(parents=True, exist_ok=True)
    atomic_write(state / "current", slug + "\n")
    ensure_chrome_env()

    if libreoffice_running():
        # The settings file still gets written on exit (LibreOffice rewrites
        # it when it quits); the live extension repaints open windows now.
        atomic_write(state / "pending", slug + "\n")
        spawn_waiter()
        if live_extension_running():
            atomic_write(state / "live.json", json.dumps(live_payload(palette_from_theme(slug))))
            if not quiet:
                note(f"LibreOffice is open — {pretty_name(slug)} applied live")
            return 0
        notify("OmaOffice", f"{pretty_name(slug)} applies when you close LibreOffice.")
        if not quiet:
            note("LibreOffice is open — the theme applies as soon as every LibreOffice window is closed")
        return 0

    (state / "pending").unlink(missing_ok=True)
    written = apply_now(slug)
    if not quiet:
        for profile in written:
            note(f"wrote {profile / 'registrymodifications.xcu'}")
        note(f"LibreOffice color scheme {SCHEME_NAME} ← {pretty_name(slug)}")
    return 0


def cmd_apply_when_closed(_: argparse.Namespace) -> int:
    state = paths()["state"]
    state.mkdir(parents=True, exist_ok=True)
    with open(state / "waiter.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return 0  # another waiter already holds the queue
        deadline = time.monotonic() + 24 * 3600
        while libreoffice_running():
            if time.monotonic() > deadline:
                return 1
            time.sleep(2)
        time.sleep(1)  # let LibreOffice finish flushing its profile
        if (state / "live-pending").is_file():
            live_install(quiet=True)
        return take_turns(apply_pending, _)


def apply_pending(_: argparse.Namespace) -> int:
    pending = paths()["state"] / "pending"
    if not pending.is_file():
        return 0
    slug = slugify(pending.read_text(encoding="utf-8").strip())
    pending.unlink(missing_ok=True)
    if theme_dir(slug) is None:
        return 1
    apply_now(slug)
    return 0


# --------------------------------------------------------------------------- mockups


@lru_cache(maxsize=None)
def try_font(size: int, serif: bool = False, bold: bool = False):
    serif_files = (
        ["/usr/share/fonts/liberation/LiberationSerif-Bold.ttf", "/usr/share/fonts/TTF/LiberationSerif-Bold.ttf",
         "/usr/share/fonts/noto/NotoSerif-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSerif-Bold.ttf"]
        if bold
        else ["/usr/share/fonts/liberation/LiberationSerif-Regular.ttf", "/usr/share/fonts/TTF/LiberationSerif-Regular.ttf",
              "/usr/share/fonts/noto/NotoSerif-Regular.ttf", "/usr/share/fonts/TTF/DejaVuSerif.ttf"]
    )
    sans_files = (
        ["/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", "/usr/share/fonts/noto/NotoSans-Bold.ttf"]
        if bold
        else ["/usr/share/fonts/TTF/DejaVuSans.ttf", "/usr/share/fonts/noto/NotoSans-Regular.ttf",
              "/usr/share/fonts/liberation/LiberationSans-Regular.ttf"]
    )
    for path in serif_files if serif else sans_files:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


# omarchy-menu-images crops 1536×864 sources to 768×475 tiles; keep the window
# chrome inside the safe area so the sides survive the crop.
MOCKUP_SIZE = (1536, 864)
SAFE_X = 120
SAFE_Y = 40
MOCKUP_LAYOUT_VERSION = "7"
# The picker's side stripes show this band of a 1536-wide picture, slant
# included; mockup text stays out of it.
BAND_LEFT, BAND_RIGHT = 604, 932
_WALLPAPER_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")


def _first_wallpaper(slug: str) -> Path | None:
    """The theme's first still wallpaper, the one Omarchy shows first."""
    directory = theme_dir(slug)
    folder = (directory / "backgrounds") if directory else None
    if not folder or not folder.is_dir():
        return None
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() in _WALLPAPER_SUFFIXES and path.is_file():
            return path
    return None


def _cover(image: Image.Image, box_w: int, box_h: int) -> Image.Image:
    image = image.convert("RGB")
    scale = max(box_w / image.width, box_h / image.height)
    resized = image.resize(
        (max(1, int(image.width * scale + 0.5)), max(1, int(image.height * scale + 0.5))),
        Image.Resampling.LANCZOS,
    )
    left = (resized.width - box_w) // 2
    top = (resized.height - box_h) // 2
    return resized.crop((left, top, left + box_w, top + box_h))

# Dracula's LibreOffice screenshot is the shape: a dark page on the darker
# application background, a two-color title, a right-aligned byline, a colored
# lead-in and body text with a red closing line. (Public-domain Stoker text.)
BODY = (
    "I began to fear as I wrote in this book that I was getting too diffuse. But "
    "now I am glad that I went into detail from the first, for there is something "
    "so strange about this place and all in it that I cannot but feel uneasy. I "
    "wish I were safe out of it, or that I had never come."
)
BODY2 = (
    "I only slept a few hours when I went to bed, and feeling that I could not "
    "sleep any more, got up. I had hung my shaving glass by the window, and was "
    "just beginning to shave."
)


def _wrap(draw, text: str, font, width: int, first_indent: int = 0) -> list[tuple[str, int]]:
    lines: list[tuple[str, int]] = []
    words = text.split()
    line = ""
    indent = first_indent
    for word in words:
        trial = (line + " " + word).strip()
        if draw.textlength(trial, font=font) + indent > width and line:
            lines.append((line, indent))
            line, indent = word, 0
        else:
            line = trial
    if line:
        lines.append((line, indent))
    return lines


# Stock LibreOffice chrome on Omarchy: the GTK backend under the Adwaita-dark
# theme Omarchy ships (also on light themes). Sampled from a real Writer
# window; OmaOffice leaves this alone, so the mockup draws it as-is.
STOCK = {
    "bar": "#353535",
    "fg": "#eeeeec",
    "field": "#2d2d2d",
    "field_edge": "#1f1f1f",
    "dim": "#757575",
    "tick": "#919190",
    "font_red": "#e01b24",
    "mark_yellow": "#f6d32d",
}


def mockup_chrome() -> str:
    """Which toolbars the picker should draw: the ones this machine will show.

    "themed" when something paints LibreOffice's chrome from the theme
    (Chroma's theme-set hook for GTK, or the qt / libreoffice opt-ins),
    "stock" for the Adwaita-dark Omarchy ships."""
    if chrome_mode() != "gtk":
        return "themed"
    if (home() / ".config/omarchy/hooks/theme-set.d/chroma").is_file():
        return "themed"
    return "stock"


def chrome_colors(palette: dict[str, Any], kind: str) -> dict[str, tuple[int, int, int]]:
    if kind == "stock":
        return {k: hex_to_rgb(v) for k, v in STOCK.items()}
    bar, fg = palette["window_bg"], palette["foreground"]
    themed = {
        "bar": bar,
        "fg": fg,
        "field": mix(bar, fg, 0.08),
        "field_edge": palette["border"],
        "dim": mix(bar, fg, 0.3),
        "tick": mix(bar, fg, 0.45),
        "font_red": STOCK["font_red"],
        "mark_yellow": STOCK["mark_yellow"],
    }
    return {k: hex_to_rgb(v) for k, v in themed.items()}


def _icon(draw, x: int, y: int, kind: int, fill) -> None:
    """A small outline glyph standing in for a toolbar icon."""
    k = kind % 6
    if k == 0:
        draw.rectangle((x + 2, y + 1, x + 15, y + 17), outline=fill, width=2)
    elif k == 1:
        draw.polygon([(x + 1, y + 5), (x + 7, y + 5), (x + 9, y + 2), (x + 17, y + 2), (x + 17, y + 16), (x + 1, y + 16)], outline=fill)
    elif k == 2:
        draw.ellipse((x + 2, y + 2, x + 16, y + 16), outline=fill, width=2)
    elif k == 3:
        for dy in (3, 8, 13):
            draw.line((x + 2, y + dy, x + 16, y + dy), fill=fill, width=2)
    elif k == 4:
        draw.line((x + 2, y + 16, x + 16, y + 2), fill=fill, width=2)
        draw.line((x + 2, y + 2, x + 8, y + 2), fill=fill, width=2)
    else:
        draw.rounded_rectangle((x + 1, y + 3, x + 17, y + 15), radius=3, outline=fill, width=2)


def render_mockup(palette: dict[str, Any], dest: Path, size: tuple[int, int] = MOCKUP_SIZE,
                  chrome: str | None = None, wallpaper: Path | None = None,
                  border: list[tuple[int, int, int]] | None = None) -> Path:
    """Writer in its default layout, the theme on the page and around it, and
    the toolbars this machine will show: stock Adwaita-dark, or themed when
    Chroma (or a chrome opt-in) paints them. See mockup_chrome()."""
    w, h = size
    rgb = lambda key: hex_to_rgb(palette[key])  # noqa: E731
    st = chrome_colors(palette, chrome or mockup_chrome())
    img = Image.new("RGB", size, rgb("darker_background"))
    # On the theme's own desktop, like Omarchy's theme previews.
    paint_wallpaper(img, wallpaper, rgb("darker_background"))
    draw = ImageDraw.Draw(img)
    ui = try_font(15)
    ui_sm = try_font(13)
    ui_bold = try_font(16, bold=True)

    x0, y0, x1, y1 = SAFE_X, SAFE_Y, w - SAFE_X, h - SAFE_Y
    draw.rectangle((x0, y0, x1, y1), fill=st["bar"])
    window_border(img, (x0, y0, x1, y1), border or [rgb("accent")])

    # Menu bar
    menu_h = 27
    # Text keeps out of the middle band (about x 604-932 of 1536) that the
    # picker's side stripes show; pictures and icons may cross it.
    mx = x0 + 10
    menu = ("File", "Edit", "View", "Insert", "Format", "Styles", "Table", "Form", "Tools", "Window", "Help")
    gap = 18
    while gap > 6 and mx + sum(draw.textlength(m, font=ui) for m in menu) + gap * (len(menu) - 1) > BAND_LEFT - 8:
        gap -= 1
    for label in menu:
        draw.text((mx, y0 + 5), label, font=ui, fill=st["fg"])
        mx += draw.textlength(label, font=ui) + gap

    # Standard toolbar: icon row with a few dropdown arrows and separators
    ty = y0 + menu_h
    bx = x0 + 10
    for i in range(24):
        _icon(draw, bx, ty + 8, i, st["fg"])
        bx += 24
        if i in (2, 5, 9, 13, 18):
            draw.polygon([(bx - 2, ty + 16), (bx + 4, ty + 16), (bx + 1, ty + 19)], fill=st["fg"])
            bx += 10
        if bx > x1 - 40:
            break

    # Formatting toolbar: style, font and size boxes, then B I U S, colors, alignment
    ty2 = ty + 38
    bx = x0 + 6
    for label, wid in (("Default Paragraph Styl", 200), ("Liberation Serif", 210), ("12 pt", 92)):
        if label is None:
            _icon(draw, bx + 4, ty2 + 9, 0, st["fg"])
            _icon(draw, bx + 30, ty2 + 9, 5, st["fg"])
            bx += wid
            continue
        draw.rounded_rectangle((bx, ty2 + 4, bx + wid, ty2 + 32), radius=5, fill=st["field"], outline=st["field_edge"])
        draw.text((bx + 8, ty2 + 10), label, font=ui, fill=st["fg"])
        draw.line((bx + wid - 30, ty2 + 6, bx + wid - 30, ty2 + 30), fill=st["field_edge"])
        draw.polygon([(bx + wid - 20, ty2 + 16), (bx + wid - 10, ty2 + 16), (bx + wid - 15, ty2 + 21)], fill=st["fg"])
        bx += wid + 8
    bx += 6
    for glyph, font in (("B", ui_bold), ("I", try_font(18, serif=True, bold=True)), ("U", ui), ("S", ui)):
        draw.text((bx, ty2 + 8), glyph, font=font, fill=st["fg"])
        if glyph == "U":
            draw.line((bx, ty2 + 27, bx + 11, ty2 + 27), fill=st["fg"])
        if glyph == "S":
            draw.line((bx - 1, ty2 + 18, bx + 12, ty2 + 18), fill=st["fg"], width=2)
        bx += 30
    bx += 8
    draw.text((bx, ty2 + 6), "A", font=ui_bold, fill=st["fg"])
    draw.rectangle((bx - 1, ty2 + 26, bx + 13, ty2 + 29), fill=st["font_red"])
    bx += 40
    draw.line((bx + 2, ty2 + 22, bx + 12, ty2 + 8), fill=st["fg"], width=3)
    draw.rectangle((bx - 1, ty2 + 26, bx + 15, ty2 + 29), fill=st["mark_yellow"])
    bx += 44
    for i in range(4):
        for dy, ln in ((9, 16), (14, 11), (19, 16), (24, 11)):
            off = {0: 0, 1: (16 - ln) // 2, 2: 16 - ln, 3: 0}[i] if ln == 11 else 0
            draw.line((bx + off, ty2 + dy, bx + off + (16 if i == 3 else ln), ty2 + dy), fill=st["fg"], width=2)
        bx += 32
        if bx > x1 - 70:
            break

    # Sidebar tab bar (collapsed, as a fresh profile opens)
    body_top = ty2 + 38
    status_h = 24
    body_bottom = y1 - status_h
    tabs_w = 56
    tabs = (x1 - tabs_w, body_top, x1 - 1, body_bottom)
    draw.rectangle(tabs, fill=st["bar"])
    for i in range(10):
        cy = body_top + 12 + i * 42
        if cy > body_bottom - 30:
            break
        if i == 0:
            for dy in (0, 6, 12):
                draw.line((tabs[0] + 19, cy + 4 + dy, tabs[0] + 37, cy + 4 + dy), fill=st["fg"], width=2)
        else:
            _icon(draw, tabs[0] + 19, cy + 2, i + 2, st["fg"])
    deck = (tabs[0], body_top, tabs[2], body_bottom)

    # Document area: application background (theme), ruler, page. The page
    # is zoomed to the window width and laid out like a magazine page: text in
    # a left and a right column, the theme's own wallpaper as a picture
    # between them, where the picker's stripes land.
    doc = (x0 + 1, body_top, deck[0] - 1, body_bottom)
    draw.rectangle(doc, fill=rgb("darker_background"))  # AppBackground
    ruler_h = 22
    area = (doc[0], doc[1] + ruler_h, doc[2], doc[3])
    px0, px1 = area[0] + 20, area[2] - 20
    py0 = area[1] + 14
    draw.rectangle((px0, doc[1] + 4, px1, doc[1] + ruler_h - 4), fill=st["bar"], outline=st["dim"])
    for i, t in enumerate(range(px0 + 8, px1 - 6, 12)):
        top = doc[1] + (8 if i % 8 == 0 else 11)
        draw.line((t, top, t, doc[1] + ruler_h - 7), fill=st["tick"] if i % 8 == 0 else st["dim"])
    draw.polygon([(px0 + 60, doc[1] + 5), (px0 + 70, doc[1] + 5), (px0 + 65, doc[1] + 11)], fill=st["fg"])
    edge = hex_to_rgb(mix(palette["background"], palette["foreground"], 0.6))
    draw.rectangle((px0, py0, px1, area[3] + 1), fill=rgb("background"), outline=edge)

    col1 = (px0 + 60, BAND_LEFT - 14)
    pic = (BAND_LEFT + 6, BAND_RIGHT - 6)
    col2 = (BAND_RIGHT + 14, px1 - 60)
    top_y = py0 + 44
    bottom_y = area[3] - 24

    # The picture: the theme's first wallpaper, cropped to the column.
    # Under the picture, a small table filled with the color-picker palette
    # OmaOffice writes (omarchy.soc), so the stripes show the theme's colors.
    table_rows = 3
    cell_h = 56
    table_top = bottom_y - table_rows * cell_h
    pic_box = (pic[0], top_y + 8, pic[1], table_top - 18)
    swatch_keys = ("red", "orange", "yellow", "green", "cyan", "accent", "magenta", "foreground", "lighter_background")
    cell_w = (pic[1] - pic[0]) / 3
    for k, key in enumerate(swatch_keys):
        cx0 = int(pic[0] + (k % 3) * cell_w)
        cy0 = table_top + (k // 3) * cell_h
        cx1 = int(pic[0] + (k % 3 + 1) * cell_w)
        draw.rectangle((cx0, cy0, cx1, cy0 + cell_h), fill=rgb(key), outline=edge, width=1)
    picture = None
    if wallpaper is not None:
        try:
            with Image.open(wallpaper) as source:
                source.draft("RGB", ((pic_box[2] - pic_box[0]) * 2, (pic_box[3] - pic_box[1]) * 2))
                picture = _cover(source, pic_box[2] - pic_box[0], pic_box[3] - pic_box[1])
        except (OSError, ValueError):
            picture = None
    if picture is None:
        draw.rectangle(pic_box, fill=rgb("accent"))
    else:
        img.paste(picture, (pic_box[0], pic_box[1]))
    draw.rectangle(pic_box, outline=edge)

    # Left column: title on two lines, byline, first entry.
    tx0, tx1 = col1
    ty = top_y
    f_title = try_font(38, serif=True, bold=True)
    draw.text((tx0, ty), "Omarchy", font=f_title, fill=rgb("green"))
    ty += 50
    name_lines = [t for t, _ in _wrap(draw, palette["name"], f_title, tx1 - tx0)] or [palette["name"]]
    for k, line in enumerate(name_lines[:2]):
        draw.text((tx0, ty), line, font=f_title, fill=rgb("magenta"))
        if k == min(len(name_lines), 2) - 1:
            cur_x = tx0 + draw.textlength(line, font=f_title) + 3
            draw.line((cur_x, ty + 4, cur_x, ty + 46), fill=rgb("foreground"), width=2)
        ty += 50
    f_by = try_font(24, serif=True, bold=True)
    draw.text((tx0, ty + 4), "by Bram Stoker, 1897", font=f_by, fill=rgb("cyan"))
    ty += 58

    f_body = try_font(20, serif=True)
    f_lead = try_font(20, serif=True, bold=True)
    lead = "8 May. "
    draw.text((tx0, ty), lead, font=f_lead, fill=rgb("magenta"))
    for text, indent in _wrap(draw, "- " + BODY, f_body, tx1 - tx0, int(draw.textlength(lead, font=f_lead))):
        if ty > bottom_y - 27:
            break
        draw.text((tx0 + indent, ty), text, font=f_body, fill=rgb("foreground"))
        ty += 27

    # Right column: the next entry, the famous line, the source link.
    tx0, tx1 = col2
    ty = top_y + 6
    for i, (text, _) in enumerate(_wrap(draw, BODY2, f_body, tx1 - tx0)):
        draw.text((tx0, ty), text, font=f_body, fill=rgb("foreground"))
        if "slept" in text:
            # AutoSpellcheck squiggle under one word (Spell = red)
            word = "slept"
            wx = tx0 + draw.textlength(text[: text.find(word)], font=f_body)
            ww = draw.textlength(word, font=f_body)
            pts = [(wx + k * 3, ty + 25 + (2 if k % 2 else 0)) for k in range(int(ww // 3) + 1)]
            draw.line(pts, fill=rgb("red"), width=1)
        ty += 27
    ty += 16
    for text, _ in _wrap(draw, "The castle is a veritable prison, and I am a prisoner!", f_body, tx1 - tx0):
        draw.text((tx0, ty), text, font=f_body, fill=rgb("red"))
        ty += 27
    ty += 14
    href = "gutenberg.org/ebooks/345"
    draw.text((tx0, ty), href, font=f_body, fill=rgb("accent"))
    lw = draw.textlength(href, font=f_body)
    draw.line((tx0, ty + 24, tx0 + lw, ty + 24), fill=rgb("accent"))

    # Status bar
    draw.rectangle((x0 + 1, body_bottom, x1 - 1, y1 - 1), fill=st["bar"])
    sx = x0 + 34
    _icon(draw, x0 + 8, body_bottom + 4, 0, st["fg"])
    for label, gap in (("Page 1 of 1", 130), ("182 words, 1,004 characters", 0)):
        draw.text((sx, body_bottom + 4), label, font=ui_sm, fill=st["fg"])
        sx += gap
    sx = BAND_RIGHT + 14
    for label, gap in (("Default Page Style", 170), ("English (USA)", 0)):
        draw.text((sx, body_bottom + 4), label, font=ui_sm, fill=st["fg"])
        sx += gap
    zoom = "100%"
    draw.text((x1 - 12 - draw.textlength(zoom, font=ui_sm), body_bottom + 4), zoom, font=ui_sm, fill=st["fg"])
    zx = x1 - 190
    draw.line((zx, body_bottom + 12, zx + 120, body_bottom + 12), fill=st["dim"], width=2)
    draw.ellipse((zx + 54, body_bottom + 6, zx + 66, body_bottom + 18), fill=st["fg"])

    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, format="PNG", compress_level=3)
    return dest


def _preview_fingerprint(slug: str) -> str:
    directory = theme_dir(slug)
    colors = (directory / "colors.toml") if directory else None
    wall = _first_wallpaper(slug)
    return (
        f"layout:{MOCKUP_LAYOUT_VERSION}|chrome:{mockup_chrome()}|colors:{_input_token(colors)}"
        f"|wall:{wall.name if wall else ''}:{_input_token(wall) if wall else ''}"
    )


def preview_path(slug: str) -> Path:
    return paths()["cache"] / "previews" / f"{slugify(slug)}.png"


def generate_preview(slug: str, *, force: bool = False) -> Path:
    dest = preview_path(slug)
    fp = _preview_fingerprint(slug)
    if not force and _preview_fresh(dest, fp):
        return dest
    render_mockup(
        palette_from_theme(slug), dest,
        wallpaper=_first_wallpaper(slug),
        border=active_border_colors(theme_dir(slug)),
    )
    _write_preview_meta(dest, fp)
    return dest


def generate_all_previews() -> list[Path]:
    out: list[Path] = []
    preview_root = paths()["cache"] / "previews"
    preview_root.mkdir(parents=True, exist_ok=True)
    wanted = sorted(set(list_theme_slugs()))
    for existing in preview_root.glob("*.png"):
        if existing.stem not in set(wanted):
            existing.unlink(missing_ok=True)
            _preview_meta_path(existing).unlink(missing_ok=True)
    dirty = [s for s in wanted if not _preview_fresh(preview_path(s), _preview_fingerprint(s))]
    if not dirty:
        return out
    Image._load()  # import Pillow before forking so workers inherit it
    cpus = getattr(os, "process_cpu_count", os.cpu_count)() or 2
    from concurrent.futures import as_completed

    with _preview_pool(max(1, min(len(dirty), cpus))) as pool:
        futures = {pool.submit(generate_preview, s, force=True): s for s in dirty}
        for fut in as_completed(futures):
            try:
                out.append(fut.result())
            except Exception as error:  # noqa: BLE001
                note(f"preview {futures[fut]}: {error}")
    return out


# --------------------------------------------------------------------------- commands


def cmd_list(_: argparse.Namespace) -> int:
    for slug in list_theme_slugs():
        print(slug)
    return 0


def cmd_current(_: argparse.Namespace) -> int:
    slug = current_omaoffice_slug()
    if not slug:
        return 1
    print(slug)
    return 0


def cmd_preview(args: argparse.Namespace) -> int:
    if args.theme:
        if theme_dir(args.theme) is None:
            note(f"theme not found: {args.theme}")
            return 1
        path = generate_preview(args.theme)
        _prewarm_picker_cache(path.parent)
        print(path)
        return 0
    written = generate_all_previews()
    _prewarm_picker_cache(paths()["cache"] / "previews")
    print(len(written))
    return 0


def is_off() -> bool:
    """`omaoffice restore` holds through theme switches, until a theme is picked
    or `omaoffice follow`."""
    return (paths()["state"] / "off").is_file()


def turn_on() -> None:
    (paths()["state"] / "off").unlink(missing_ok=True)


def cmd_set(args: argparse.Namespace) -> int:
    if theme_dir(slugify(args.theme)) is not None:
        turn_on()
    rc = set_theme(args.theme, quiet=args.quiet)
    if rc == 0:
        pinned = omakit.record_pick(paths()["state"], omakit.slugify(args.theme), current_omarchy_slug())
        if not args.quiet:
            note(f"pinned to {args.theme}; `omaoffice follow` follows the desktop again"
                 if pinned else "following the desktop theme")
    return rc


def cmd_sync(args: argparse.Namespace) -> int:
    if is_off():
        if not args.quiet:
            note("off since `omaoffice restore`; `omaoffice follow` turns it on")
        return 0
    slug = omakit.sync_slug(paths()["state"], current_omarchy_slug(), lambda s: theme_dir(s) is not None)
    if not slug:
        note("no current Omarchy theme")
        return 1
    return set_theme(slug, quiet=args.quiet)


def cmd_follow(args: argparse.Namespace) -> int:
    turn_on()
    omakit.clear_pin(paths()["state"])
    if not args.quiet:
        note("following the desktop theme")
    return cmd_sync(args)


def cmd_restore(_: argparse.Namespace) -> int:
    remove_chrome_env()  # safe while LibreOffice runs; the profile is not
    if libreoffice_running():
        note("close LibreOffice first — it rewrites its settings when it quits")
        return 1
    for profile in profile_dirs():
        if restore_profile(profile):
            note(f"restored {profile / 'registrymodifications.xcu'}")
            # Your values are back in place; turning it on again saves them afresh.
            previous_values_file(profile).unlink(missing_ok=True)
    (paths()["state"] / "current").unlink(missing_ok=True)
    (paths()["state"] / "pending").unlink(missing_ok=True)
    omakit.clear_pin(paths()["state"])
    atomic_write(paths()["state"] / "off", "")
    return 0


def cmd_chrome(args: argparse.Namespace) -> int:
    if not args.mode:
        print(chrome_mode())
        return 0
    state = paths()["state"]
    state.mkdir(parents=True, exist_ok=True)
    atomic_write(state / "chrome", args.mode + "\n")
    if is_off():
        note("saved; OmaOffice is off since `omaoffice restore`, `omaoffice follow` turns it on")
        return 0
    slug = current_omaoffice_slug() or current_omarchy_slug()
    return set_theme(slug, quiet=args.quiet) if slug else 0


def cmd_switcher(_: argparse.Namespace) -> int:
    generate_all_previews()
    preview_dir = paths()["cache"] / "previews"
    current = current_omaoffice_slug() or current_omarchy_slug()
    cmd = ["omarchy-menu-images", "--lazy-thumbnails", "--print-name", "--show-labels", "--filterable"]
    if current and (preview_dir / f"{current}.png").is_file():
        cmd.extend(["--selected", str(preview_dir / f"{current}.png")])
    cmd.append(str(preview_dir))
    try:
        result = subprocess.run(cmd, check=False, capture_output=True, text=True)
    except FileNotFoundError:
        note("omarchy-menu-images not found")
        return 1
    choice = (result.stdout or "").strip()
    if result.returncode != 0 and not choice:
        return result.returncode or 1
    if choice:
        print(choice)
    return 0


MENU_START = "  // omaoffice:start"
MENU_END = "  // omaoffice:end"


def menu_action() -> str:
    switcher = plugin_dir() / "bin" / "omaoffice-switcher"
    setter = plugin_dir() / "bin" / "omaoffice-set"
    return f'theme="$({switcher})"; [[ -n $theme ]] && {setter} "$theme"'


def install_menu_entry() -> None:
    path = paths()["menu"]
    content = path.read_text(encoding="utf-8") if path.is_file() else "{\n}\n"
    content = remove_marked(content, MENU_START, MENU_END)
    entry = {
        "icon": "\U000f0219",
        "label": "Office",
        "aliases": ["office", "libreoffice", "writer", "calc", "documents"],
        "description": "Give LibreOffice's pages the colors of any Omarchy theme",
        "action": menu_action(),
    }
    brace = content.find("{")
    if brace < 0:
        raise RuntimeError(f"menu config has no root object: {path}")
    block = "\n".join(
        [MENU_START, f'  {json.dumps("appearance.extenders.libreoffice")}: {json.dumps(entry, ensure_ascii=False)},', MENU_END]
    )
    updated = content[: brace + 1] + "\n" + block + "\n" + content[brace + 1 :]
    atomic_write(path, ensure_extender_parent(updated))
    normalize_style_extender_menu_order(path)


def cmd_install_menu(_: argparse.Namespace) -> int:
    install_menu_entry()
    note(f"menu entry → {paths()['menu']}")
    return 0


def cmd_uninstall_menu(_: argparse.Namespace) -> int:
    omakit.uninstall_menu_entry(paths()["menu"], MENU_START, MENU_END)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="omaoffice", description="OmaOffice: LibreOffice in your Omarchy theme's colors.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="List Omarchy theme slugs with colors.toml").set_defaults(func=cmd_list)
    sub.add_parser("current", help="Print the applied OmaOffice theme slug").set_defaults(func=cmd_current)
    preview = sub.add_parser("preview", help="Render mockup PNG(s)")
    preview.add_argument("theme", nargs="?", help="Theme slug; omit for all")
    preview.set_defaults(func=cmd_preview)
    set_cmd = sub.add_parser("set", help="Apply a theme to LibreOffice")
    set_cmd.add_argument("theme")
    set_cmd.add_argument("--quiet", action="store_true")
    set_cmd.set_defaults(func=cmd_set)
    sync = sub.add_parser("sync", help="Apply the pinned theme, or the desktop theme when nothing is pinned")
    sync.add_argument("--quiet", action="store_true")
    sync.set_defaults(func=cmd_sync)
    follow = sub.add_parser("follow", help="Stop pinning a theme and follow the desktop again")
    follow.add_argument("--quiet", action="store_true")
    follow.set_defaults(func=cmd_follow)
    sub.add_parser("restore", help="Remove the Omarchy scheme and put back your own LibreOffice settings").set_defaults(func=cmd_restore)
    chrome = sub.add_parser("chrome", help="Show or set who draws LibreOffice's chrome: gtk (default), qt or libreoffice")
    chrome.add_argument("mode", nargs="?", choices=CHROME_MODES)
    chrome.add_argument("--quiet", action="store_true")
    chrome.set_defaults(func=cmd_chrome)
    sub.add_parser("apply-when-closed", help=argparse.SUPPRESS).set_defaults(func=cmd_apply_when_closed)
    live = sub.add_parser("live", help="Add or remove the extension that repaints open LibreOffice windows")
    live.add_argument("action", choices=["install", "remove"])
    live.set_defaults(func=lambda a: 0 if (live_install() if a.action == "install" else live_remove()) else 1)
    sub.add_parser("switcher", help="Open the mockup picker and print the selected slug").set_defaults(func=cmd_switcher)
    sub.add_parser("install-menu", help="Add Appearance > Extenders > Office").set_defaults(func=cmd_install_menu)
    sub.add_parser("uninstall-menu", help="Remove the Appearance > Extenders > Office entry").set_defaults(func=cmd_uninstall_menu)
    return parser


WRITERS = (cmd_set, cmd_sync, cmd_follow, cmd_restore, cmd_chrome)


def take_turns(func, args: argparse.Namespace) -> int:
    """One paint or restore at a time: a theme switch waits for a running command
    and sees what it left, never a half-done one."""
    state = paths()["state"]
    state.mkdir(parents=True, exist_ok=True)
    with open(state / "colors.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return int(func(args))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.func in WRITERS:
            return take_turns(args.func, args)
        return int(args.func(args))
    except BrokenPipeError:
        return 0
    except Exception as error:  # noqa: BLE001 — CLI boundary
        note(str(error))
        return 1


if __name__ == "__main__":
    sys.exit(main())
