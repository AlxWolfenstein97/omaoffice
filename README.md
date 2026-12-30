# OmaOffice

**LibreOffice gives you a white page in every Omarchy theme. OmaOffice colors
the page from your theme: the paper, the text, links, spelling marks, the
spreadsheet grid and the color pickers. Pair it with
[Chroma](https://github.com/AlxWolfenstein97/chroma) and the toolbars follow
too.**

Catppuccin-inspired: the colors follow [Catppuccin's LibreOffice port](https://github.com/catppuccin/libreoffice), and it works with every Omarchy theme.

![OmaOffice on Hackerman, live: with Chroma top left, OmaOffice alone bottom right](preview.png)

## Install

LibreOffice comes with Omarchy. If you removed it, put it back first with
`omarchy pkg add libreoffice-fresh`.

For themed toolbars and menus too, install
[Chroma](https://github.com/AlxWolfenstein97/chroma) as well (or use the
built-in option under [Toolbars without Chroma](#toolbars-without-chroma)).

Then add OmaOffice by pasting this into a terminal:

```bash
omarchy plugin add https://github.com/AlxWolfenstein97/omaoffice.git --enable
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaoffice/install.sh
```

The second line asks before it adds an Office entry to your Appearance
menu and keeps LibreOffice in step with theme switches. If Pillow
(`python-pillow`, which draws the picker's pictures) isn't installed yet, it
offers to install that too. Add `--yes` to answer yes to everything.

## Use it

- **Switch themes as usual.** Open LibreOffice windows repaint right away,
  page and toolbars, through a small LibreOffice extension OmaOffice adds.
- **Pick a look by hand** in **Appearance > Extenders > Office**. It's
  the same image picker as Theme and Background, with one picture per
  installed theme.
- **Mix themes.** Pick a different theme there than your desktop's, and
  LibreOffice keeps it when you change the desktop theme: a light theme for
  writing on paper-white pages, say, while your desktop stays dark. Pick your desktop's
  own theme again, or run `omaoffice follow`, to follow it once more.
- **Use the theme's colors in documents.** The color pickers for text and
  fill get an "omarchy" palette with the theme's red, orange, yellow, green,
  cyan, purple and the rest.

Never opened LibreOffice yet? OmaOffice sets up its settings folder so the
very first launch is already themed. The Tabbed toolbar layout keeps the theme
too: LibreOffice normally tints it blue for Writer and green for Calc.

![OmaOffice on Catppuccin Latte, live: with Chroma top left, OmaOffice alone bottom right](preview-latte.png)

## Page and toolbars

LibreOffice has two parts to color, and they come from different places:

- **The page** (paper, text, links, spelling marks, the Calc grid, code
  colors) is LibreOffice's own color scheme. That's what OmaOffice does.
- **The toolbars, menus and dialogs** are drawn by GTK, like any GTK app.
  With Chroma they follow your theme, light themes included. Without it they
  stay the dark gray Omarchy ships for LibreOffice.

Each picture here is split along the diagonal: with Chroma top left,
OmaOffice alone bottom right. The picker draws whichever you have, and
redraws when you add or remove Chroma.

| Live Writer on Hackerman | The picker's pictures for Hackerman |
|---|---|
| ![Live LibreOffice Writer on Hackerman, both ways](preview.png) | ![OmaOffice's drawn pictures for Hackerman, both ways](mockup.png) |

### Toolbars without Chroma

Two built-in options change who draws the toolbars:

- `omaoffice chrome qt` moves LibreOffice to its Qt look, which Omarchy
  already colors from your theme. It takes effect after your next login.
- `omaoffice chrome libreoffice` uses LibreOffice's own coloring on GTK. A
  few of its colors are fixed, such as the red "Don't Save" button.

`omaoffice chrome gtk` goes back to the default.

## Turn it off or remove it

| You want to | Do this |
|-------------|---------|
| Put back your own LibreOffice colors | Close LibreOffice, then run `omaoffice restore`. It stays that way through theme switches |
| Turn OmaOffice back on | Run `omaoffice follow`, or pick a theme in the picker |
| Remove OmaOffice completely | Close LibreOffice, then run `~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaoffice/uninstall.sh --yes` |

Removing it puts back the color settings you had before, and undoes the Qt
option if you turned it on. LibreOffice stays installed.

## Good to know

- **Updating:** `omarchy update` doesn't update plugins; `omarchy plugin
  update` does. So none slips by, the end of `omarchy update` tells you
  (in the terminal and as a notification) when OmaOffice or my other plugins
  have a newer version. It only looks, from a post-update hook at
  `~/.config/omarchy/hooks/post-update.d/io.github.alxwolfenstein97.omaoffice-update-notice`.
  `install.sh` asks first (`--yes` counts as yes); the quiet start-up never
  turns it on by itself, and it leaves alone any hook of that name it didn't
  write.
  After updating there's nothing to run: the shell reloads its plugins and
  OmaOffice picks up from there.
- **Style previews in the Tabbed layout** ("Default Paragraph Style", "Body
  Text") are always drawn on white paper. That's LibreOffice.
- **LibreOffice from Flathub** works too, beside or instead of the one
  Omarchy ships: it gets the page colors at its next start. Open windows don't
  repaint live, because the live extension goes into the regular LibreOffice,
  and `chrome qt` doesn't reach it: Flatpak apps don't see your session's
  settings.

## Siblings

Same idea for other parts of the desktop, one plugin each:
[Chroma](https://github.com/AlxWolfenstein97/chroma) (GTK apps, matched to
Qt), [OmaBoot](https://github.com/AlxWolfenstein97/omaboot) (the Limine boot
menu), [OmaVT](https://github.com/AlxWolfenstein97/omavt) (the text console),
[OmaOBS](https://github.com/AlxWolfenstein97/omaobs) (OBS Studio),
[OmaHud](https://github.com/AlxWolfenstein97/omahud) (MangoHud),
[OmaCursor](https://github.com/AlxWolfenstein97/omacursor) (the mouse
pointer), [OmaWeb](https://github.com/AlxWolfenstein97/omaweb) (websites),
[OmaSteam](https://github.com/AlxWolfenstein97/omasteam) (Steam) and
[OmaChat](https://github.com/AlxWolfenstein97/omachat) (Discord).
[OmaMenu](https://github.com/AlxWolfenstein97/omamenu) makes long names in the
Omarchy menu scroll. None of them needs another. [Chroma's
README](https://github.com/AlxWolfenstein97/chroma#why-these-plugins-exist-no-reason-left-for-gray)
tells the longer story.

<details>
<summary><strong>How it works</strong> (for the curious)</summary>

**Not in Omarchy's plugin marketplace,** so it hasn't passed a review there. The
marketplace's own public security scanner, run on OmaOffice 1.0.21 on 2026-12-31,
had no findings; as for any plugin with an installer, it asks for a person to
read the code too. What there is to read is below.

### What it writes

- **A link to `omaoffice`** in `~/.local/bin`, so the commands below work as
  written. Uninstall removes it.
- **An `Omarchy` color scheme** in LibreOffice's settings file,
  `registrymodifications.xcu`, in every LibreOffice profile it finds (the
  normal one and Flatpak's). It selects that scheme and sets
  `NotebookbarColorTransparency` so the Tabbed layout drops its per-app tint.
  Only OmaOffice's own entries are added or changed. Before the first change,
  the settings it touches are saved, and `omaoffice restore` puts them back.
- **A color palette**, `omarchy.soc`, next to it in each profile.
- **A new profile**, `~/.config/libreoffice/4/user`, if LibreOffice has never
  run, so the first launch is themed.
- **A LibreOffice extension, "OmaOffice live colors"** (`extension/`,
  added with `unopkg` to your user profile, and removed by the uninstaller).
  It starts with LibreOffice and watches
  `~/.local/state/omarchy/omaoffice/live.json`. When you switch themes with
  LibreOffice open, OmaOffice writes the same values there and the extension
  sets them through LibreOffice's settings, the way Tools > Options does, so
  open windows repaint. It also makes LibreOffice pick its icon set again,
  which it otherwise keeps from the old theme until a restart.
- **While LibreOffice is open**, the settings file isn't edited directly,
  because LibreOffice rewrites it on exit. The theme is also queued in
  `~/.local/state/omarchy/omaoffice/pending`, and one waiting process writes
  it after the last window closes: that keeps a LibreOffice without the
  extension (Flatpak's, for one) in step at its next start.
- **Only with `omaoffice chrome qt`:** `SAL_USE_VCLPLUGIN=qt6` (read only by
  LibreOffice) in a generated `~/.config/hypr/omaoffice-envs.lua` and in
  `environment.d`, the same way OmaCursor sets its pointer.
- **The Appearance menu entry**, between `// omaoffice:start` markers. Install
  keeps the Extenders in one order (`Boot Menu`, `Console`, `OBS Studio`, `Office`, `Game Overlay`,
  `Pointer`; [Chroma's README](https://github.com/AlxWolfenstein97/chroma#the-extenders-menu) says why) under a shared lock, and removes leftover rows of siblings
  whose folder was deleted without their uninstaller.
- **A theme-set hook** at `~/.config/omarchy/hooks/theme-set.d/omaoffice`,
  which runs `omaoffice sync` after every theme change. It's marked
  `# omaoffice:managed-hook v1`. A same-named hook from someone else is backed up
  to `omaoffice.pre-omaoffice.<timestamp>` before it's replaced, and left alone on
  uninstall.
- **Picker pictures** in `~/.cache/omarchy/omaoffice/previews/`.

### Colors

Where a program has an official Catppuccin port, the Oma plugins let that
port decide which color goes where, and fill it from your theme's
`colors.toml`. Catppuccin's LibreOffice port is two files per flavor: an
`.xcu` color scheme for the page and an `.soc` palette for the color pickers.
OmaOffice writes the same two, role for role. The palette keeps the port's 11
swatches by name and order (the names come from Dracula's palette). The
toolbars are left to GTK, as in Catppuccin's port.

`tests/catppuccin_parity.py` feeds Catppuccin's own Mocha and Latte palettes
in and compares 108 colors with the files Catppuccin ships (kept in
`tests/reference/` with their MIT license and source commit). Where Omarchy
has no slot for a Catppuccin color, the nearest one stands in and the test
lists it: mauve and pink share Omarchy's one magenta, rosewater uses the
foreground, sky uses cyan. Two scheme roles no longer exist in LibreOffice
26.8. `tests/lo_gtk_contrast.py` checks the colors around LibreOffice's fixed
ones (for `chrome libreoffice`) against every theme Omarchy ships.

### Pictures

Pillow draws Writer zoomed to a magazine page: a two-color title, a byline, a
colored lead-in, a spelling mark, a red closing line and a link, in two text
columns (the text is the one in Dracula's LibreOffice screenshot). Between the
columns sit the theme's first wallpaper as a picture and, under it, a small
table filled with the color-picker palette, so the picker's narrow side
stripes show the theme's colors. The window sits on the same wallpaper,
framed by Hyprland's 2 px border in the theme's active-border color, as in
Omarchy 4.6.1's own theme previews. The toolbars are themed when Chroma's
theme hook is installed or a `chrome` option is on, and stock gray otherwise.
They're illustrations, not captures. Stock themes made for other hardware are
left out, as in `omarchy theme list`.

### Setup, consent and removal

`omarchy plugin add` only copies the code. The menu entry and the hook change
your Omarchy config, so `install.sh` asks first; `--yes` answers yes to both.
When the shell starts, OmaOffice's service only restores what you already
agreed to. Family shortcuts live in Chroma:
`chroma/tools/arm-all-family.sh` sets up every installed sibling, and
`chroma/tools/wipe-all-family.sh` runs each one's `uninstall.sh --yes`.

`uninstall.sh --yes` runs `omaoffice restore` (if LibreOffice is open it
says so and tells you to run that later), removes the menu entry, hook, Qt
option, cache and state, removes Pillow only if this install pulled it in and
nothing else needs it, then removes the plugin. Without `--yes` it asks about
the package in the terminal. It leaves a small note at
`~/.local/state/omarchy/omaoffice/uninstalled` that the next install reads and
deletes; `wipe-all-family.sh --purge-tombstones` removes the notes too.
Three tiny files the Extenders plugins share to take turns on the menu
(`~/.local/state/omarchy/style-extenders/`) stay as well.

`omarchy plugin disable` stops the shell service only: the theme-set hook
keeps theming LibreOffice until you uninstall.

### Command line

```sh
omaoffice list                     # themes with a colors.toml
omaoffice set tokyo-night          # apply; pins unless it's the desktop's theme
omaoffice follow                   # stop pinning, follow the desktop (and on again)
omaoffice sync                     # apply the pin, or the desktop's theme
omaoffice restore                  # off: take it all out, put back your settings
omaoffice chrome [gtk|qt|libreoffice]
omaoffice live install|remove      # the extension that repaints open windows
omaoffice preview [theme]          # draw the pictures
omaoffice switcher                 # open the picker, print the chosen theme
omaoffice current                  # the theme last applied
bash ~/.config/omarchy/plugins/io.github.alxwolfenstein97.omaoffice/check.sh
```

`check.sh` runs in a throwaway profile, never yours: apply, re-apply, the
queue while LibreOffice is open, the live extension setting exactly what the
settings file gets, restore, the `chrome` options, Catppuccin
parity and contrast across every stock theme.

A weekly job also compares the Catppuccin files those checks use with Catppuccin's current LibreOffice port (`tests/upstream.txt`), so a change on their side shows up on its own. It also watches LibreOffice itself: when a new LibreOffice release adds or drops one of its Application Colors entries (`tests/app-watch.txt`), the job fails so somebody looks.

### Credits

- [catppuccin/libreoffice](https://github.com/catppuccin/libreoffice): the
  color layout, and the reference files in the tests.
- [dracula/libreoffice](https://github.com/dracula/libreoffice): the
  screenshot the pictures are shaped after.
- [Omarchy](https://omarchy.org/): `colors.toml`, the image picker and
  `theme-set` hooks.

</details>

## License

MIT, see [LICENSE](LICENSE). `tests/reference/` holds Catppuccin's files under
their own MIT license.
