# OmaOffice

**Omarchy themes your desktop. OmaOffice carries the same palette into
LibreOffice's page: the paper you write on, its text, links and marks, and the
background around it. It is a Catppuccin-shaped extender: Catppuccin's
official LibreOffice port decides where every color goes, and your Omarchy
theme fills them in. Pair it with [Chroma](https://github.com/AlxWolfenstein97/chroma)
and the toolbars follow too.**

![OmaOffice on Hackerman, live: with Chroma top left, OmaOffice alone bottom right](preview.png)

Stock Omarchy leaves LibreOffice on its defaults, with a white page in every
theme. OmaOffice closes that gap with a picker of mock Writer windows, one per
installed theme, and an apply step that writes what LibreOffice understands.
Pick once, or let `omarchy theme set` keep LibreOffice in step after that.

## Two surfaces, two plugins

LibreOffice is two things to theme. The **page** (paper, text, links,
spelling marks, Calc grid, code colors) is LibreOffice's own color scheme.
The **toolbars, menus and dialogs** are drawn by the GTK toolkit, like any GTK
app. Catppuccin's port draws the same line: it ships page colors only and
leaves the toolbars to your GTK theme.

So OmaOffice does the page, and the toolbars are whatever paints GTK on your
machine. With [Chroma](https://github.com/AlxWolfenstein97/chroma) that is
your theme, light themes included. Without it, the Adwaita-dark grey Omarchy
ships for LibreOffice, light themes included. Either works; together is the
intended look. Each image here splits on the diagonal, Catppuccin-style: with
Chroma top left, OmaOffice alone bottom right.

![OmaOffice on Catppuccin Latte, live: with Chroma top left, OmaOffice alone bottom right](preview-latte.png)

The picker draws the path you actually have: themed toolbars when Chroma's
theme hook is installed (or a `chrome` opt-in below is on), stock grey
otherwise. Install or remove Chroma and the tiles redraw.

| Live Writer on Hackerman, default layout | Picker mockups for Hackerman, drawn from `colors.toml` |
|---|---|
| ![Live LibreOffice Writer on Hackerman, both paths](preview.png) | ![Appearance → Extenders → LibreOffice mockups for Hackerman, both paths](mockup.png) |

## Catppuccin-shaped

The Oma extenders share one rule. Where a program has an official Catppuccin
port, that port decides which palette color goes where. OmaOffice uses the
port's color layout and fills it from your theme's `colors.toml`, so it works
with every installed theme: stock, your own, and third-party.

Catppuccin's port is two files per flavor: an `.xcu` color scheme for the page
and an `.soc` palette for the color pickers. OmaOffice writes the same two.

| Part | Where its colors come from |
|------|----------------------------|
| Page, text, links, spelling, field shading, Calc grid, Basic and SQL syntax | Catppuccin's `.xcu`, role for role. |
| Color picker palette | Catppuccin's `.soc`: the same 11 swatches by name and order (their names come from Dracula's palette), saved as the "omarchy" palette. |
| Menus, toolbars, sidebar, dialogs, buttons | Your GTK theme, as in Catppuccin's port. OmaOffice never swaps LibreOffice's backend unless you ask. |
| Picker mockups | Writer with the page zoomed to the window and laid out like a magazine page: two-color title, byline, colored lead-in, spelling mark, red closing line and link in two text columns (the text as in Dracula's LibreOffice screenshot), with the theme's first wallpaper as a picture between them and a small table filled with the color-picker palette under it, where the picker's side stripes land. Illustrations, not captures. |

`tests/catppuccin_parity.py` feeds Catppuccin's own Mocha and Latte palettes
in and compares 108 colors with the `.xcu` and `.soc` files Catppuccin ships.
Where Omarchy has no slot for a Catppuccin color, the nearest slot stands in
and the test lists it: mauve and pink share Omarchy's one magenta slot,
rosewater uses the foreground, sky uses cyan. Two scheme roles are gone from
LibreOffice 26.8.

## What you get

- **Appearance → Extenders → LibreOffice** in the Omarchy menu, the same
  image-picker flow as the other Appearance screens.
- **Every theme** with a `colors.toml`. Stock themes built for other hardware
  are hidden, matching `omarchy theme list`.
- **Theme mixing.** Pick a different theme than the desktop's and LibreOffice
  keeps it through desktop theme switches. Pick the desktop's own theme, or
  run `omaoffice follow`, and it follows the desktop again.
- **A matching color palette.** LibreOffice's color pickers get an Omarchy
  palette (`omarchy.soc`) shaped like Catppuccin's, so text and fill colors
  come from the theme too.
- **The Tabbed layout** keeps the theme. LibreOffice normally tints it with a
  fixed color per app: blue for Writer, green for Calc.
- **Safe with LibreOffice open.** LibreOffice rewrites its settings when it
  quits, so OmaOffice waits until the last LibreOffice window closes, then
  applies the theme.
- **A first launch that is already themed.** If LibreOffice has never been
  opened, OmaOffice sets up its profile.

## Install

LibreOffice comes with Omarchy. If you removed it, put it back first with
`omarchy pkg add libreoffice-fresh`.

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
   it, drops the Tabbed tint, and writes the `omarchy.soc` palette next to it.
   It edits only its own entries.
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
