# OmaOffice

**Omarchy themes your desktop. OmaOffice carries the same palette into
LibreOffice: the page you write on, the background around it, the toolbars and
dialogs. It is a Catppuccin-shaped extender: Catppuccin's official LibreOffice
port decides where every color goes, and your Omarchy theme fills them in.**

![OmaOffice on Catppuccin: a real LibreOffice Writer window in the Tabbed layout](preview.png)

Stock Omarchy colors Qt apps through its `qtengine` but leaves LibreOffice on
its GTK default, with a white page in every theme. OmaOffice closes that gap
with a picker of mock Writer windows, one per installed theme, and an apply
step that writes what LibreOffice understands. Pick once, or let
`omarchy theme set` keep LibreOffice in step after that.

![Appearance → Extenders → LibreOffice mockup for Hackerman](mockup.png)

## Catppuccin-shaped

The Oma extenders share one rule. Where a program has an official Catppuccin
port, that port decides which palette color goes where. OmaOffice uses the
port's color layout and fills it from your theme's `colors.toml`, so it works
with every installed theme: stock, your own, and third-party.

| Part | Where its colors come from |
|------|----------------------------|
| Page, text, links, spelling, field shading, Calc grid, Basic and SQL syntax | [catppuccin/libreoffice](https://github.com/catppuccin/libreoffice), role for role. `tests/catppuccin_parity.py` feeds Catppuccin's own Mocha and Latte palettes in and compares all 92 values with the files Catppuccin ships. |
| Menus, toolbars, sidebar, dialogs, buttons | Omarchy itself. LibreOffice runs on its Qt backend, so Omarchy's `qtengine` colors it like every other Qt app. Nothing extra to install. |
| Color picker palette | An "omarchy" palette with the theme's colors, the way the Catppuccin and Dracula ports ship one. |
| Picker mockups | Laid out like Dracula's LibreOffice screenshot: a themed page with a two-color title, byline, colored lead-in and a red closing line, inside Writer chrome. Illustrations, not captures. |

Where Catppuccin's layout no longer matches LibreOffice, OmaOffice adapts it
and the test lists why. Two roles use Catppuccin's mauve, and Omarchy has a
single magenta slot. Two others are gone from LibreOffice 26.8.

## What you get

- **Appearance → Extenders → LibreOffice** in the Omarchy menu, the same
  image-picker flow as the other Appearance screens.
- **Every theme** with a `colors.toml`. Stock themes built for other hardware
  are hidden, matching `omarchy theme list`.
- **Theme mixing.** `omaoffice set tokyo-night` puts LibreOffice on any theme
  while the desktop stays where it is. The next desktop theme switch brings it
  back in step.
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

The Qt switch reaches apps started from keybinds right away. The app launcher
picks it up after your next login, the same as OmaCursor's cursor.

## How it works

1. On a theme change (hook) or a pick (menu), `omaoffice set` writes an
   `Omarchy` color scheme into LibreOffice's settings file
   (`registrymodifications.xcu`, in every native and Flatpak profile), selects
   it, and drops the Tabbed tint. It edits only its own entries.
2. It sets `SAL_USE_VCLPLUGIN=qt6` the way OmaCursor sets `XCURSOR_THEME`:
   a generated `~/.config/hypr/omaoffice-envs.lua`, an `environment.d` entry
   and the running session's environment. Only LibreOffice reads that
   variable.
3. If LibreOffice is open, the theme is queued and applied when it closes.

```sh
omaoffice list
omaoffice set tokyo-night     # apply any theme
omaoffice sync                # apply the desktop's theme
omaoffice preview [theme]     # render mockups
omaoffice chrome [qt|gtk|libreoffice]
omaoffice restore             # take it all out and put back your settings
```

`omaoffice chrome gtk` leaves LibreOffice on GTK, so whatever GTK theme you
use draws the chrome (Chroma, if installed). `omaoffice chrome libreoffice`
uses LibreOffice's own UI theming on GTK. That mode hardcodes a few colors,
such as GNOME's red on "Don't Save". `tests/lo_gtk_contrast.py` checks the
colors around them against every theme Omarchy ships.

## Disable vs remove

| Action | What happens |
|--------|--------------|
| `omarchy plugin disable …` | The shell service stops. The theme-set hook still keeps LibreOffice in step. |
| `./uninstall.sh` | Removes the menu row, the hook, the Qt switch, the Omarchy scheme and palette, and puts back the color scheme settings you had before. Close LibreOffice first. With `--yes` it also removes the plugin and drops only packages this install pulled. |

## Limits, honestly

- **Document colors are not live.** LibreOffice reads its color scheme at
  startup. Reopen it after a theme switch, or let the queue apply it when you
  close it.
- **Style previews in the Tabbed layout** ("Default Paragraph Style", "Body
  Text") are drawn on white paper whatever the theme is.
- **Flatpak LibreOffice** gets the colors but not the Qt switch, because
  Flatpak apps do not see your session environment. To add it:
  `flatpak override --user --env=SAL_USE_VCLPLUGIN=qt6 org.libreoffice.LibreOffice`.

## Check

```sh
bash ~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaoffice/check.sh
```

Runs in a throwaway profile, never yours. It covers apply, re-apply, the
open-LibreOffice queue, restore, the Qt switch, Catppuccin parity against the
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
- [Omarchy](https://omarchy.org/) — `colors.toml`, `qtengine`, the Appearance
  image picker and the `theme-set` hooks.

## License

MIT — see [LICENSE](LICENSE). `tests/reference/` holds Catppuccin's files under
their own MIT license.
