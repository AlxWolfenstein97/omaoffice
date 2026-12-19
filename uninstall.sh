#!/usr/bin/env bash
#
# Full clean-slate: menu, theme-set hook, the Omarchy LibreOffice color scheme
# and palette, cache/state. Leaves LibreOffice and your documents alone. Optional
# package drop prompts in this TTY (this TTY).
#
set -euo pipefail

assume_yes=0
for arg in "$@"; do
  case $arg in --yes|-y) assume_yes=1 ;; esac
done

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$here/bin/oma-update-notice" --disarm io.github.alxwolfenstein97.omaoffice >/dev/null 2>&1 || true
[[ $(readlink "$HOME/.local/bin/omaoffice" 2>/dev/null) == "$here/bin/omaoffice" ]] && rm -f "$HOME/.local/bin/omaoffice"
plugin_id="io.github.alxwolfenstein97.omaoffice"
hooks="$HOME/.config/omarchy/hooks/theme-set.d"
state="$HOME/.local/state/omarchy/omaoffice"
cache="$HOME/.cache/omarchy/omaoffice"
menu_lock="$HOME/.local/state/omarchy/style-extenders/menu.lock"

note() { printf 'omaoffice: %s\n' "$1"; }

# A theme-set hook is ours only when it carries our marker (or the signature of
# a pre-marker release). Same-named files from other projects are left alone.
hook_is_ours() {
  local f="$1"
  [[ -f $f ]] || return 1
  grep -qF 'omaoffice:managed-hook' "$f" 2>/dev/null && return 0
  grep -qE 'OMAOFFICE_PLUGIN_DIR|omaoffice-sync' "$f" 2>/dev/null
}

try_pkg_drop() {
  # Best-effort: drop packages we may have pulled. If something else still
  # needs them, pacman refuses and we leave them — that is fine.
  local pkg
  for pkg in "$@"; do
    pacman -Q "$pkg" &>/dev/null || continue
    if command -v omarchy >/dev/null 2>&1 && omarchy pkg drop "$pkg"; then
      note "dropped $pkg"
    else
      note "kept $pkg (still required elsewhere or drop failed — fine)"
    fi
  done
}

ask_pkg_drop() {
  # Interactive — prompts in this terminal (this TTY).
  local -a have=()
  local pkg a req
  for pkg in "$@"; do
    pacman -Q "$pkg" &>/dev/null && have+=("$pkg")
  done
  ((${#have[@]})) || return 0
  note "optional package drops — n / Enter keeps; pacman may refuse if still required"
  for pkg in "${have[@]}"; do
    case $pkg in
      python-pillow)
        note "python-pillow — Appearance carousel mockups (shared); Lutris needs it too"
        req=$(pacman -Qi python-pillow 2>/dev/null | awk -F': ' '/^Required By/{print $2}')
        note "  pacman Required By: ${req:-none}"
        ;;
      python-numpy)
        note "python-numpy — OmaCursor Adwaita remaps"
        req=$(pacman -Qi python-numpy 2>/dev/null | awk -F': ' '/^Required By/{print $2}')
        note "  pacman Required By: ${req:-none}"
        ;;
      adw-gtk-theme)
        note "adw-gtk-theme — GTK theme Chroma paints over"
        ;;
      *)
        note "package: $pkg"
        ;;
    esac
    read -r -p "Drop $pkg? [y/N] " a || a=
    case $a in
      [yY]|[yY][eE][sS]) try_pkg_drop "$pkg" ;;
      *) note "kept $pkg" ;;
    esac
  done
}



export OMAOFFICE_PLUGIN_DIR="$here"

# Tombstone + disable first so Service --quiet cannot resurrect the Extender row.
mkdir -p "$state"
touch "$state/uninstalled"
if command -v omarchy >/dev/null 2>&1; then
  omarchy plugin disable "$plugin_id" >/dev/null 2>&1 || true
fi

mkdir -p "$(dirname "$menu_lock")"
(
  flock 9
  "$here/bin/omaoffice" uninstall-menu || true
) 9>"$menu_lock"
if hook_is_ours "$hooks/omaoffice"; then
  rm -f "$hooks/omaoffice"
elif [[ -f "$hooks/omaoffice" ]]; then
  note "keeping $hooks/omaoffice (not a OmaOffice hook)"
fi
rm -f "$state/armed-theme-hook" "$state/armed-style-menu" "$state/pin"
note "removed theme-set hook"

# Take the Omarchy scheme back out of every LibreOffice profile and put back
# the scheme / theming values that were there before OmaOffice. LibreOffice
# rewrites its settings on exit, so it has to be closed for this to stick.
"$here/bin/omaoffice" live remove >/dev/null 2>&1 \
  && note "removed the live colors extension" \
  || note "live colors extension left in LibreOffice — close it, then run: unopkg remove io.github.alxwolfenstein97.omaoffice.live"
restored=0
if "$here/bin/omaoffice" restore; then
  restored=1
  note "restored LibreOffice settings"
else
  note "LibreOffice settings not restored — close LibreOffice, then run: $here/bin/omaoffice restore"
fi

rm -rf "$cache"
mapfile -t pkgs_we_pulled < <(grep -v '^[[:space:]]*$' "$state/pkgs-installed" 2>/dev/null || true)
if (( restored )); then
  find "$state" -mindepth 1 ! -name uninstalled -delete 2>/dev/null || true
else
  # Keep what restore needs (your pre-OmaOffice values and the profile backup).
  find "$state" -mindepth 1 -maxdepth 1 ! -name uninstalled ! -name previous ! -name backup \
    -exec rm -rf {} + 2>/dev/null || true
fi
touch "$state/uninstalled"
note "cleared state/cache (tombstone left so quiet install cannot resurrect)"

omarchy-shell -q omarchy.menu refresh >/dev/null 2>&1 || true
omarchy-shell -q shell rescanPlugins >/dev/null 2>&1 || true

if (( ! assume_yes )); then
  if ((${#pkgs_we_pulled[@]})); then
    ask_pkg_drop "${pkgs_we_pulled[@]}"
  else
    note "no package ledger — skipping pkg drop (nothing this install recorded pulling)"
  fi
else
  if ((${#pkgs_we_pulled[@]})); then
    note "full wipe (--yes): dropping only packages this install recorded pulling"
    try_pkg_drop "${pkgs_we_pulled[@]}"
  else
    note "no package ledger — skipping pkg drop (nothing this install recorded pulling)"
  fi
fi

note "done — no omaoffice menu/hook/color scheme left; LibreOffice is back on its own colors"
if (( assume_yes )); then
  note "full wipe (--yes): removing plugin $plugin_id"
  if command -v omarchy >/dev/null 2>&1; then
    # Leave the tree before Omarchy deletes it out from under us.
    cd "${HOME:-/}" || cd /
    omarchy plugin remove "$plugin_id" --yes \
      || note "plugin remove failed — try: omarchy plugin remove $plugin_id --yes"
  else
    note "omarchy CLI missing — delete by hand: $here"
  fi
else
  note "plugin files remain at $here until you omit/remove the plugin"
  note "  omarchy plugin remove $plugin_id"
fi

exit 0
