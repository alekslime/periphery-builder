# How Periphery looks

| Colour | Hex | Used for |
|---|---|---|
| Terminal green | `#14201B` | Terminal, top bar, boot screens |
| Window green | `#1A2822` | Windows |
| Card green | `#24362E` | Cards and lists |
| Logo green | `#4A7A68` | The logo's disc |
| Sand | `#C8B08A` | Accent: switches, buttons, selection |
| Cream | `#F1EEE4` | Text, and the logo's dot |

The logo is a green disc with a **cream** dot, between the centre and the edge.
Dot position in disc radii: 0.442 right, 0.388 up, radius 0.228.

| Part | Path in `overlay/` |
|---|---|
| Top bar, menus, dock, overview | `usr/share/themes/Periphery/gnome-shell/` |
| The accents that other extensions would repaint, Focus tile | `usr/share/gnome-shell/extensions/periphery@periphery-os/` |
| Defaults: dock, fonts, blur, pinned apps, login screen | `usr/share/glib-2.0/schemas/90_periphery.gschema.override` |
| App colours (dark style) | `etc/skel/.config/gtk-4.0/gtk.css`, `gtk-3.0/gtk.css` |
| Icons | `usr/share/icons/Periphery/` |
| Window open and close: the Focus effect, 340 ms | `etc/skel/.config/burn-my-windows/` |
| Terminal palette, prompt, `fastfetch` | `etc/skel/.local/share/org.gnome.Ptyxis/palettes/`, `usr/share/periphery/`, `etc/fastfetch/` |
| Boot splash | `usr/share/plymouth/themes/periphery/` |
| Start menu | `usr/share/grub/themes/periphery/` |
| Installer | `etc/calamares/branding/periphery/` |

The images for the boot splash, start menu, login screen and installer are
drawn by `branding/make-images.py`.

With Secure Boot on, GRUB refuses fonts that aren't signed and uses its own, so
the start menu has to look right with both.

## Wallpapers

The default, `desert-day.xml`, is one desert photo in five lights (dawn, day,
golden hour, dusk, night) that fade into each other over 24 hours. The times are
fixed clock times, not the real sunrise and sunset. Each light is also in the
picker on its own, along with Eclipse, Edge, Mars over Dunes, Artemis Eclipse
and Moonrise. Sources: `usr/share/backgrounds/periphery/CREDITS.md`.
