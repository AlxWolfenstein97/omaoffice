#!/usr/bin/env bash
# Lightweight self-check for OmaOffice. Never touches your real LibreOffice profile.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fail=0
pass() { printf 'ok  %s\n' "$1"; }
bad()  { printf 'FAIL %s\n' "$1"; fail=1; }

[[ -x $here/bin/omaoffice ]] || bad "omaoffice not executable"
[[ -x $here/bin/omaoffice-switcher ]] || bad "omaoffice-switcher not executable"
[[ -f $here/manifest.json ]] || bad "manifest.json missing"

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
# Stand-ins so the "applies when you close LibreOffice" tests don't put real
# notifications on the desktop this runs on.
mkdir -p "$tmp/session-bin"
for c in omarchy-notification-send notify-send; do
  printf '#!/bin/sh\nexit 0\n' >"$tmp/session-bin/$c"; chmod +x "$tmp/session-bin/$c"
done
export PATH="$tmp/session-bin:$PATH"
real_omarchy="${OMARCHY_PATH:-/usr/share/omarchy}"
mkdir -p "$tmp/.config/hypr"
printf 'require("hypr.autostart")\n' >"$tmp/.config/hypr/hyprland.lua"
mkdir -p "$tmp/themes/fixture" "$tmp/.config/omarchy/themes" "$tmp/.local/state/omarchy/current" \
  "$tmp/profile" "$tmp/flatpak-profile"
cat >"$tmp/themes/fixture/colors.toml" <<'TOML'
mode = "dark"
accent = "#FF3D9A"  # a note after the value
background = "#0B0618"
foreground = "#F2E8FF"
dark_background = "#070412"
darker_background = "#04020C"
lighter_background = "#1A1030"
muted = "#5A4A78"
selection = "#2A1848"
red = "#FF3355"
green = "#3DFF9A"
yellow = "#FFD400"
orange = "#FF8800"
blue = "#5B7CFF"
magenta = "#FF3D9A"
cyan = "#00E8FF"
TOML
printf 'fixture\n' >"$tmp/.local/state/omarchy/current/theme.name"
# An existing profile with the user's own scheme choice, and one LibreOffice never wrote.
cat >"$tmp/profile/registrymodifications.xcu" <<'XCU'
<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<item oor:path="/org.openoffice.Office.Common/Misc"><prop oor:name="FirstRun" oor:op="fuse"><value>false</value></prop></item>
<item oor:path="/org.openoffice.Office.UI/ColorScheme"><prop oor:name="CurrentColorScheme" oor:op="fuse"><value>Dracula</value></prop></item>
</oor:items>
XCU

export OMAOFFICE_HOME="$tmp" OMAOFFICE_PLUGIN_DIR="$here" OMARCHY_PATH="$tmp"
export OMAOFFICE_STATE_DIR="$tmp/state" OMAOFFICE_CACHE_DIR="$tmp/cache"
export OMAOFFICE_PROFILE_DIRS="$tmp/profile:$tmp/flatpak-profile"
export OMAOFFICE_ASSUME_RUNNING=0 OMAOFFICE_NO_WAITER=1
xcu="$tmp/profile/registrymodifications.xcu"

"$here/bin/omaoffice" sync --quiet && pass "sync fixture" || bad "sync fixture"
python3 - "$xcu" <<'PY' && pass "xcu is well-formed XML" || bad "xcu is well-formed XML"
import sys, xml.dom.minidom; xml.dom.minidom.parse(sys.argv[1])
PY
grep -q '<node oor:name="Omarchy" oor:op="replace">' "$xcu" && pass "Omarchy scheme" || bad "Omarchy scheme"
grep -q '<value>Omarchy</value>' "$xcu" && pass "scheme selected" || bad "scheme selected"
grep -q 'Dracula' "$xcu" && bad "old selection replaced" || pass "old selection replaced"
grep -q 'FirstRun' "$xcu" && pass "other settings kept" || bad "other settings kept"
# DocColor = background #0b0618 = 722456; AppBackground = darker_background #04020c = 262668
grep -q '<node oor:name="DocColor"><prop oor:name="Color" oor:op="fuse"><value>722456</value>' "$xcu" \
  && pass "page uses background" || bad "page uses background"
grep -q '<node oor:name="AppBackground"><prop oor:name="Color" oor:op="fuse"><value>262668</value>' "$xcu" \
  && pass "app background uses darker_background" || bad "app background uses darker_background"
grep -q 'oor:name="LibreOfficeTheme" oor:op="fuse"><value>0<' "$xcu" && pass "LibreOffice UI theming off by default" || bad "LibreOffice UI theming off by default"
grep -q 'oor:name="ApplicationAppearance" oor:op="fuse"><value>0<' "$xcu" && pass "appearance left to the toolkit" || bad "appearance left to the toolkit"
grep -q 'oor:name="UseOnlyWhiteDocBackground" oor:op="fuse"><value>false<' "$xcu" && pass "page not forced white" || bad "page not forced white"
grep -q '<node oor:name="MenuHighlightTextColor"><prop oor:name="Color" oor:op="fuse"><value>722456<' "$xcu" \
  && pass "dark ink on loud accent" || bad "dark ink on loud accent"
[[ -f $tmp/flatpak-profile/registrymodifications.xcu ]] && pass "empty profile seeded" || bad "empty profile seeded"
grep -q 'NotebookbarColorTransparency" oor:op="fuse"><value>255<' "$xcu" \
  && pass "Tabbed UI keeps theme color" || bad "Tabbed UI keeps theme color"
grep -q 'draw:color="#ff3d9a"' "$tmp/profile/config/omarchy.soc" && pass "palette .soc" || bad "palette .soc"

[[ ! -e $tmp/.config/hypr/omaoffice-envs.lua ]] && ! grep -q omaoffice "$tmp/.config/hypr/hyprland.lua" \
  && pass "backend left as Omarchy ships it by default" || bad "backend left as Omarchy ships it by default"
"$here/bin/omaoffice" chrome qt --quiet
grep -q 'hl.env("SAL_USE_VCLPLUGIN", "qt6")' "$tmp/.config/hypr/omaoffice-envs.lua" 2>/dev/null \
  && pass "chrome qt sets the Qt backend" || bad "chrome qt sets the Qt backend"
grep -q 'require("hypr.omaoffice-envs")' "$tmp/.config/hypr/hyprland.lua" && pass "hyprland.lua requires env file" || bad "hyprland.lua requires env file"
grep -qx 'SAL_USE_VCLPLUGIN=qt6' "$tmp/.config/environment.d/99-omaoffice.conf" && pass "environment.d entry" || bad "environment.d entry"
"$here/bin/omaoffice" sync --quiet
[[ $(grep -c 'omaoffice:start' "$tmp/.config/hypr/hyprland.lua") == 1 ]] && pass "env block written once" || bad "env block written once"
grep -q 'oor:name="LibreOfficeTheme" oor:op="fuse"><value>0<' "$xcu" && pass "chrome qt keeps LibreOffice UI theming off" || bad "chrome qt keeps LibreOffice UI theming off"
"$here/bin/omaoffice" chrome gtk --quiet
[[ ! -e $tmp/.config/hypr/omaoffice-envs.lua ]] && ! grep -q omaoffice "$tmp/.config/hypr/hyprland.lua" \
  && pass "chrome gtk drops the Qt env" || bad "chrome gtk drops the Qt env"
"$here/bin/omaoffice" chrome libreoffice --quiet
grep -q 'oor:name="LibreOfficeTheme" oor:op="fuse"><value>1<' "$xcu" && pass "chrome libreoffice turns UI theming on" || bad "chrome libreoffice turns UI theming on"
grep -q 'oor:name="ApplicationAppearance" oor:op="fuse"><value>2<' "$xcu" && pass "chrome libreoffice forces the theme's dark mode" || bad "chrome libreoffice forces the theme's dark mode"
"$here/bin/omaoffice" chrome gtk --quiet
grep -q 'oor:name="ApplicationAppearance" oor:op="fuse"><value>0<' "$xcu" && pass "chrome gtk hands the mode back" || bad "chrome gtk hands the mode back"
grep -q 'oor:name="LibreOfficeTheme" oor:op="fuse"><value>0<' "$xcu" && pass "chrome gtk turns it off" || bad "chrome gtk turns it off"
"$here/bin/omaoffice" chrome qt --quiet  # restore below must take the Qt env out too

"$here/bin/omaoffice" sync --quiet
[[ $(grep -c 'oor:name="Omarchy"' "$xcu") == 1 ]] && pass "re-apply is idempotent" || bad "re-apply is idempotent"

# LibreOffice open: nothing is written now (it would be lost on exit), the theme is queued.
before=$(sha256sum "$xcu")
OMAOFFICE_ASSUME_RUNNING=1 "$here/bin/omaoffice" set fixture --quiet
[[ $(sha256sum "$xcu") == "$before" ]] && pass "no write while LibreOffice runs" || bad "no write while LibreOffice runs"
[[ -f $tmp/state/pending ]] && pass "theme queued" || bad "theme queued"
OMAOFFICE_ASSUME_RUNNING=0 "$here/bin/omaoffice" apply-when-closed
[[ ! -f $tmp/state/pending ]] && pass "queued theme applied on close" || bad "queued theme applied on close"

# Theme mixing: a different theme pins; the desktop's own theme or `follow` unpins.
mkdir -p "$tmp/themes/second"
sed 's/^background = .*/background = "#F2EEE6"/' "$tmp/themes/fixture/colors.toml" >"$tmp/themes/second/colors.toml"
"$here/bin/omaoffice" set second --quiet
[[ $(cat "$tmp/state/pin" 2>/dev/null) == second ]] && pass "picking another theme pins it" || bad "picking another theme pins it"
"$here/bin/omaoffice" sync --quiet
[[ $("$here/bin/omaoffice" current) == second ]] && pass "desktop sync keeps the pin" || bad "desktop sync keeps the pin"
"$here/bin/omaoffice" set fixture --quiet
[[ ! -e $tmp/state/pin ]] && pass "picking the desktop theme unpins" || bad "picking the desktop theme unpins"
"$here/bin/omaoffice" set second --quiet
"$here/bin/omaoffice" follow --quiet
[[ ! -e $tmp/state/pin && $("$here/bin/omaoffice" current) == fixture ]] && pass "follow unpins and catches up" || bad "follow unpins and catches up"
"$here/bin/omaoffice" set second --quiet
rm -r "$tmp/themes/second"
"$here/bin/omaoffice" sync --quiet
[[ ! -e $tmp/state/pin && $("$here/bin/omaoffice" current) == fixture ]] && pass "a removed pinned theme falls back to the desktop" || bad "a removed pinned theme falls back to the desktop"
"$here/bin/omaoffice" set second --quiet 2>/dev/null || true
[[ ! -e $tmp/state/pin ]] && pass "a failed set does not pin" || bad "a failed set does not pin"

"$here/bin/omaoffice" restore 2>/dev/null
grep -q 'oor:name="Omarchy"' "$xcu" && bad "restore removes scheme" || pass "restore removes scheme"
[[ ! -e $tmp/.config/hypr/omaoffice-envs.lua ]] && ! grep -q omaoffice "$tmp/.config/hypr/hyprland.lua" \
  && pass "restore removes the Qt env" || bad "restore removes the Qt env"
grep -q '<value>Dracula</value>' "$xcu" && pass "restore puts back your scheme" || bad "restore puts back your scheme"
grep -q 'LibreOfficeTheme' "$xcu" && bad "restore drops UI theming" || pass "restore drops UI theming"
[[ -f $tmp/profile/config/omarchy.soc ]] && bad "restore removes palette" || pass "restore removes palette"
restored=$(sha256sum "$xcu")
"$here/bin/omaoffice-sync" --quiet
[[ $(sha256sum "$xcu") == "$restored" ]] && pass "restore holds through a theme switch" || bad "a theme switch undid restore"
sed -i 's|<value>Dracula</value>|<value>Nord</value>|' "$xcu"
"$here/bin/omaoffice" follow --quiet
grep -q 'oor:name="Omarchy"' "$xcu" && pass "follow turns it on again" || bad "follow left it off"
"$here/bin/omaoffice" restore 2>/dev/null
grep -q '<value>Nord</value>' "$xcu" && pass "restore puts back the scheme you had last" || bad "restore put back an old scheme"
"$here/bin/omaoffice" restore 2>/dev/null
grep -q '<value>Nord</value>' "$xcu" && pass "a second restore changes nothing" || bad "a second restore lost your scheme"
raced=0
for _ in {1..6}; do
  "$here/bin/omaoffice" follow --quiet
  "$here/bin/omaoffice" restore 2>/dev/null & "$here/bin/omaoffice-sync" --quiet & "$here/bin/omaoffice-sync" --quiet & "$here/bin/omaoffice" restore 2>/dev/null &
  wait
  "$here/bin/omaoffice" restore 2>/dev/null
  grep -q '<value>Nord</value>' "$xcu" && ! grep -q 'oor:name="Omarchy"' "$xcu" || { raced=1; break; }
done
(( raced )) && bad "a theme switch during restore lost your settings" || pass "theme switches during restore never cost your settings"
sed -i 's|<value>Nord</value>|<value>Dracula</value>|' "$xcu"

if "$here/bin/omaoffice" preview fixture >/dev/null 2>&1; then
  [[ -f $tmp/cache/previews/fixture.png ]] && pass "preview png" || bad "preview png"
else
  bad "preview fixture"
fi

stock="$tmp/themes"
mkdir -p "$stock/arm-only"
cp "$stock/fixture/colors.toml" "$stock/arm-only/"
printf 'anduril,bluechip\n' >"$stock/arm-only/hardware"
grep -qx 'arm-only' <<<"$("$here/bin/omaoffice" list)" && bad "stock hardware theme hidden" || pass "stock hardware theme hidden"

if out=$(python3 "$here/tests/live_parity.py" 2>&1); then
  pass "${out##*$'\n'}"
else
  bad "live parity: $out"
fi

if out=$(python3 "$here/tests/catppuccin_parity.py" 2>&1); then
  pass "${out##*$'\n'}"
else
  bad "catppuccin parity: $out"
fi

if [[ -d $real_omarchy/themes ]]; then
  if out=$(OMARCHY_PATH="$real_omarchy" OMAOFFICE_HOME="$tmp/contrast-home" python3 "$here/tests/lo_gtk_contrast.py" 2>&1); then
    pass "${out##*$'\n'}"
  else
    bad "gtk contrast: $out"
  fi
fi

if command -v omarchy >/dev/null 2>&1; then
  omarchy plugin validate "$here" >/dev/null 2>&1 && pass "omarchy plugin validate" || bad "omarchy plugin validate"
fi

# Hook ownership: a foreign file named `omaoffice` must never be replaced or removed
# as if it were ours.
[[ $(grep -c 'omaoffice:managed-hook' "$here/omarchy/theme-set-hook") -eq 1 ]] \
  && pass "hook ownership marker" || bad "hook ownership marker missing"
grep -q 'hook_is_ours' "$here/install.sh" "$here/uninstall.sh" \
  && pass "hook ownership checks wired" || bad "hook ownership checks missing"


# Every message names the menu row by its real label.
label=$(grep -oE '"label": "[^"]+"' "$here/lib/omaoffice.py" | grep -v Extenders | head -1 | cut -d'"' -f4)
stale=$(grep -rhoE 'Extenders (→|>) [A-Za-z]+( [A-Z][a-z]+)?' "$here" --include=*.sh --include=*.md --include=*.py --include=*.qml \
  | sed -E 's/Extenders (→|>) //' | sort -u | grep -vxF "$label" || true)
[[ -n $label && -z $stale ]] && pass "messages name the menu row \"$label\"" || bad "messages name the menu row \"$label\", not: ${stale//$'\n'/, }"

if (( fail )); then echo "omaoffice check: FAILED"; exit 1; fi
echo "omaoffice check: all good"
