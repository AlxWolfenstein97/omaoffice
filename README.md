# OmaOffice

LibreOffice in your Omarchy theme. OmaOffice turns the current theme's
`colors.toml` into a LibreOffice color scheme named **Omarchy**. It colors the
document area (page, application background, text, links, spelling marks,
field shading, Calc grid, Basic and SQL syntax) and the window chrome (menus,
toolbars, sidebar, dialogs). It also adds the theme's colors to LibreOffice's
color pickers as the "omarchy" palette.

It is an Omarchy shell service plugin with no bar widget. It sits in
**Appearance → Extenders → LibreOffice** next to OmaOBS, OmaCursor, OmaBoot,
OmaVT and OmaHUD. That row opens a picker of mock Writer windows, one per
theme. Its theme-set hook keeps LibreOffice in step whenever you change the
Omarchy theme.

## Install

```bash
omarchy plugin add https://github.com/AlxWolfenstein97/omaoffice --enable
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaoffice/install.sh
```

The installer asks before it adds the theme-set hook and the Appearance menu
row. `--yes` adds both without asking. It installs `python-pillow` if it is
missing, because the picker mockups are drawn with it. At shell start the
service puts back whatever you agreed to and never asks again.

## How it applies

The settings go into `registrymodifications.xcu` in every LibreOffice profile
(native `~/.config/libreoffice/*/user` and Flatpak), the same way the
Catppuccin and Dracula LibreOffice ports do. The difference is that OmaOffice
edits only its own entries:

| Setting | Value |
| --- | --- |
| `ColorScheme/ColorSchemes/Omarchy` | document and UI colors |
| `ColorScheme/CurrentColorScheme` | `Omarchy` |
| `Common/Appearance/LibreOfficeTheme` | `1` (UI theming on) |
| `Common/Appearance/ApplicationAppearance` | `2` dark / `1` light, from the theme's `mode` |
| `Common/Appearance/UseOnlyWhiteDocBackground` | `false`, so the page takes the theme |

LibreOffice rewrites that file when it quits, so an edit made while it is open
would be lost. When LibreOffice is open, OmaOffice queues the theme, sends a
notification, and applies it as soon as the last LibreOffice window closes. If
LibreOffice has never been started, OmaOffice seeds the profile, so the first
launch already comes up themed.

## Color choices

- **Document roles** use the palette slot Catppuccin's LibreOffice port uses
  for each role (base → `background`, crust → `darker_background`,
  surface0 → `lighter_background`, text → `foreground`, and so on).
  `tests/catppuccin_parity.py` checks all 48 roles against stock Catppuccin.
- **UI roles** (window, menus, buttons, fields) are not set by any upstream
  port. They follow Chroma's GTK mapping, so LibreOffice sits with your GTK
  apps. Text on the accent and on highlights is chosen by WCAG contrast.
- **Mockups** follow the layout of Dracula's LibreOffice screenshot: a themed
  page on the darker application background, a two-color title, a
  right-aligned byline, a colored lead-in, body text and a red closing line. The
  page sits inside Writer chrome with a menubar, toolbars, ruler, sidebar and
  status bar. They are illustrations, not captures.

## Known limits

These come from LibreOffice itself. Fixing them would mean patching
LibreOffice, so OmaOffice leaves them alone:

- **Not live.** LibreOffice reads its colors only at startup. A theme change
  lands when you next open LibreOffice, or is queued until you close it.
- **Red "Don't Save" button.** LibreOffice hardcodes GNOME's destructive red
  (`#c01c28`, white text, 6.4:1 contrast) in its GTK styling. No setting
  changes it.
- **Style previews in the Tabbed UI** ("Default Paragraph Style", "Body Text")
  are drawn on white paper whatever the theme is.
- A few other details (menu accelerator text, the checkmark inside a checked
  box) use fixed colors from LibreOffice's GTK styling. OmaOffice chooses
  the colors around them so they keep 3:1 contrast.
  `tests/lo_gtk_contrast.py` checks this for every installed theme.

What OmaOffice does handle: the Tabbed UI's built-in per-app tint (Writer blue,
Calc green, ...) is switched off, so the ribbon takes the theme's color.

## Commands

```bash
bin/omaoffice list            # themes with a colors.toml
bin/omaoffice set <theme>     # apply one theme
bin/omaoffice sync            # apply the current Omarchy theme
bin/omaoffice preview [theme] # render picker mockups
bin/omaoffice restore         # remove Omarchy and put back your own scheme settings
./check.sh                    # self-test in a temp profile
```

## Uninstall

```bash
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaoffice/uninstall.sh
```

Close LibreOffice first. Uninstall removes the menu row, the hook, the Omarchy
scheme and palette. It puts back the color scheme and theming values you had
before. Your first profile file from before OmaOffice is also kept under
`~/.local/state/omarchy/omaoffice/backup/` until uninstall finishes.
