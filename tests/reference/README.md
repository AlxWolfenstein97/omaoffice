Reference files from catppuccin/libreoffice (MIT, see LICENSE-catppuccin),
commit ffcbb74 (2025-12-02):
themes/mocha/blue/catppuccin-mocha-blue.xcu and themes/latte/blue/catppuccin-latte-blue.xcu.

The themes/mocha and themes/latte colors.toml files are Catppuccin's own Mocha and Latte palettes written in
Omarchy's colors.toml slots (base → background, mantle → dark_background,
crust → darker_background, surface0/1/2 → lighter_background/selection/muted,
text → foreground, overlay0 → dark_foreground, subtext1 → light_foreground,
peach → orange, teal → cyan, pink → magenta). tests/catppuccin_parity.py feeds
them to OmaOffice and compares every color against the files Catppuccin ships.
To refresh: copy the two .xcu files from a newer Catppuccin commit and update
the commit line above.
