# OmaOffice

**Omarchy themes your desktop. OmaOffice carries the same palette into
LibreOffice: the page you write on, its text, links and marks, and the
background around it. It is a Catppuccin-shaped extender: Catppuccin's
official LibreOffice port decides where every color goes, and your Omarchy
theme fills them in. The toolbars stay with your GTK theme.**

![OmaOffice on Hackerman: a live LibreOffice Writer window, OmaOffice alone on stock Omarchy](preview.png)

Stock Omarchy leaves LibreOffice on its defaults, with a white page in every
theme. OmaOffice closes that gap
with a picker of mock Writer windows, one per installed theme, and an apply
step that writes what LibreOffice understands. Pick once, or let
`omarchy theme set` keep LibreOffice in step after that.

## Catppuccin-shaped

The Oma extenders share one rule. Where a program has an official Catppuccin
port, that port decides which palette color goes where. OmaOffice uses the
port's color layout and fills it from your theme's `colors.toml`, so it works
with every installed theme: stock, your own, and third-party.

| Part | Where its colors come from |
|------|----------------------------|
| Page, text, links, spelling, field shading, Calc grid, Basic and SQL syntax | [catppuccin/libreoffice](https://github.com/catppuccin/libreoffice), role for role. `tests/catppuccin_parity.py` feeds Catppuccin's own Mocha and Latte palettes in and compares all 92 values with the files Catppuccin ships. |
| Menus, toolbars, sidebar, dialogs, buttons | Left to your desktop. LibreOffice stays on the GTK backend Omarchy ships, so the GTK theme draws its chrome: [Chroma](https://github.com/AlxWolfenstein97/chroma) when installed (theme colors, theme red on "Don't Save"), stock Adwaita otherwise. OmaOffice never swaps the backend unless you ask. |
| Color picker palette | An "omarchy" palette with the theme's colors, the way the Catppuccin and Dracula ports ship one. |
| Picker mockups | Writer the way a new user sees it with OmaOffice alone: stock Omarchy toolbars, the theme on the page. The page text is laid out like Dracula's LibreOffice screenshot: two-color title, byline, colored lead-in, spelling mark, red closing line, link. Illustrations, not captures. |

Where Catppuccin's layout no longer matches LibreOffice, OmaOffice adapts it
and the test lists why. Two roles use Catppuccin's mauve, and Omarchy has a
single magenta slot. Two others are gone from LibreOffice 26.8.

## Mockups: the plain path

The picker shows what OmaOffice does on its own. The toolbars stay the
Adwaita-dark grey Omarchy ships for LibreOffice, light themes included, and
the page and the area around it wear the theme. With
[Chroma](https://github.com/AlxWolfenstein97/chroma) installed the toolbars
follow the theme too; the mockups don't assume it.

| Live Writer on Hackerman (OmaOffice only, default layout) | Picker mockup, drawn from `colors.toml` |
|---|---|
| ![Live LibreOffice Writer on Hackerman](preview.png) | ![Appearance → Extenders → LibreOffice mockup for Hackerman](mockup.png) |

## What you get

- **Appearance → Extenders → LibreOffice** in the Omarchy menu, the same
  image-picker flow as the other Appearance screens.
- **Every theme** with a `colors.toml`. Stock themes built for other hardware
  are hidden, matching `omarchy theme list`.
- **Theme mixing.** Pick a different theme than the desktop's and LibreOffice
  keeps it through desktop theme switches. Pick the desktop's own theme, or
  run `omaoffice follow`, and it follows the desktop again.
- **The Tabbed layout** keeps the theme. LibreOffice normally tints it with a
  fixed color per app: blue for Writer, green for Calc.
- **Safe with LibreOffice open.** LibreOffice rewrites its settings when it
  quits, so OmaOffice waits until the last LibreOffice window closes, then
  applies the theme.
- **A first launch that is already themed.** If LibreOffice has never been
  opened, OmaOffice sets up its profile.

## Install

```bash
omarchy plugin add https://github.com/AlxWolfenstein97/omaoffice.git --enable
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaoffice/install.sh
```

The installer asks before it adds the theme-set hook and the Appearance menu
row. `--yes` adds both without asking. It installs `python-pillow` if it is
missing, because the mockups are drawn with it. After that, shell restarts only
put back what you agreed to.

## How it works

1. On a theme change (hook) or a pick (menu), `omaoffice set` writes an
   `Omarchy` color scheme into LibreOffice's settings file
   (`registrymodifications.xcu`, in every native and Flatpak profile), selects
   it, and drops the Tabbed tint. It edits only its own entries.
2. If LibreOffice is open, the theme is queued and applied when it closes.

```sh
omaoffice list
omaoffice set tokyo-night     # pin a theme (the desktop's own theme unpins)
omaoffice follow              # stop pinning, follow the desktop
omaoffice sync                # apply the pin, or the desktop's theme
omaoffice preview [theme]     # render mockups
omaoffice chrome [gtk|qt|libreoffice]
omaoffice restore             # take it all out and put back your settings
```

Two opt-ins change who draws the chrome. `omaoffice chrome qt` moves
LibreOffice to its Qt backend so Omarchy's `qtengine` colors it. It sets
`SAL_USE_VCLPLUGIN=qt6` (read only by LibreOffice) the way OmaCursor sets
`XCURSOR_THEME`: a generated `~/.config/hypr/omaoffice-envs.lua` and an
`environment.d` entry. The app launcher sees it after your next login.
`omaoffice chrome libreoffice` uses LibreOffice's own UI theming on GTK. It
hardcodes a few colors, such as GNOME's red on "Don't Save", and
`tests/lo_gtk_contrast.py` checks the colors around them against every theme
Omarchy ships. `omaoffice chrome gtk` goes back to the default.

## Disable vs remove

| Action | What happens |
|--------|--------------|
| `omarchy plugin disable …` | The shell service stops. The theme-set hook still keeps LibreOffice in step. |
| `./uninstall.sh` | Removes the menu row, the hook, the Qt opt-in if set, the Omarchy scheme and palette, and puts back the color scheme settings you had before. Close LibreOffice first. With `--yes` it also removes the plugin and drops only packages this install pulled. |

## Limits, honestly

- **Document colors are not live.** LibreOffice reads its color scheme at
  startup. Reopen it after a theme switch, or let the queue apply it when you
  close it.
- **Style previews in the Tabbed layout** ("Default Paragraph Style", "Body
  Text") are drawn on white paper whatever the theme is.
- **Flatpak LibreOffice** gets the colors, but not the `chrome qt` opt-in,
  because Flatpak apps do not see your session environment.

## Check

```sh
bash ~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaoffice/check.sh
```

Runs in a throwaway profile, never yours. It covers apply, re-apply, the
open-LibreOffice queue, restore, the chrome opt-ins, Catppuccin parity against the
shipped port files (`tests/reference/`, with their MIT license and source
commit), and contrast across every theme Omarchy ships.

## Credits

- [catppuccin/libreoffice](https://github.com/catppuccin/libreoffice) — the
  color layout this plugin follows, and the reference files in its tests.
- [dracula/libreoffice](https://github.com/dracula/libreoffice) — the
  screenshot the picker mockups are shaped after.
- Sibling extenders: [OmaCursor](https://github.com/AlxWolfenstein97/omacursor),
  [OmaOBS](https://github.com/AlxWolfenstein97/omaobs),
  [OmaBoot](https://github.com/AlxWolfenstein97/omaboot),
  [OmaVT](https://github.com/AlxWolfenstein97/omavt),
  [OmaHud](https://github.com/AlxWolfenstein97/omahud),
  [OmaWeb](https://github.com/AlxWolfenstein97/omaweb),
  [Chroma](https://github.com/AlxWolfenstein97/chroma).
- [Omarchy](https://omarchy.org/) — `colors.toml`, the Appearance
  image picker and the `theme-set` hooks.

## License

MIT — see [LICENSE](LICENSE). `tests/reference/` holds Catppuccin's files under
their own MIT license.
