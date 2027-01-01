# How Periphery looks

Windows are plain white by day and dark grey by night. Colour comes from the
desert, the icons and one green for the things you press.

| Colour | Light | Dark | Used for |
|---|---|---|---|
| Window | `#FFFFFF` | `#1E1E20` | Windows |
| Sidebar | `#F1F1F3` | `#28282B` | Sidebars |
| Text | `#1D1D1F` | `#F5F5F7` | Text |
| Button green | `#2F7D61` | `#368467` | Switches, main buttons, selection |

The boot screens are near black (`#0B0B0D`). Calamares still uses the older dark green
(`#14201B`), sand (`#C8B08A`) and cream (`#F1EEE4`).

The logo is a green disc with a **cream** dot, between the centre and the edge.
Dot position in disc radii: 0.442 right, 0.388 up, radius 0.228.

| Part | Path in `overlay/` |
|---|---|
| Top bar, search, the Corner, dock lens, light by day and dark by night, Focus tile | `usr/share/gnome-shell/extensions/periphery@periphery-os/modules/` |
| Shell colours, light and dark | Made by `branding/make-shell-theme.py` |
| Defaults: dock, fonts, blur, pinned apps, login screen | `usr/share/glib-2.0/schemas/90_periphery.gschema.override` |
| App colours and window buttons | `etc/skel/.config/gtk-4.0/gtk.css`, `gtk-3.0/gtk.css` |
| Icons | `usr/share/icons/Periphery/`, drawn by `branding/make-icons.py` |
| Window open and close: the Focus effect, 340 ms | `etc/skel/.config/burn-my-windows/` |
| Terminal palette, prompt, `fastfetch` | `etc/skel/.local/share/org.gnome.Ptyxis/palettes/`, `usr/share/periphery/`, `etc/fastfetch/` |
| Boot animation | `usr/share/plymouth/themes/periphery/`, drawn by `branding/make-boot-images.py` |
| Start menu | `usr/share/grub/themes/periphery/` |
| Login and lock screens: the ring clock | `usr/share/gnome-shell/extensions/periphery-login@periphery-os/` |
| Installer | `usr/share/periphery-installer/` |
| The ring in our own apps | Drawn by `usr/share/periphery-common/ring.py` |
| Book covers in the Library | Drawn by `usr/share/periphery-library/covers.py` |
| Installer for choosing partitions (Calamares) | `etc/calamares/branding/periphery/` |

The images for the start menu and Calamares are drawn by `branding/make-images.py`.

The boot animation is about 50 small pictures, 0.3 MB together, that the boot
screen moves around by the clock, so a slow computer skips frames but never
plays in slow motion. It doesn't make starting longer: it stops when the
computer is ready, wherever it is. The ring closes only if there is time left.

Every movement in the desktop uses the springs in `modules/spring.js`. GNOME turns
animations off on computers without graphics acceleration.

Shortcuts: `Super+/` opens search, `Super+F1` opens the Corner.

With Secure Boot on, GRUB refuses fonts that aren't signed and uses its own, so
the start menu has to look right with both.

## Wallpapers

The default, `desert-day.xml`, is one desert photo in five lights (dawn, day,
golden hour, dusk, night) that fade into each other over 24 hours. The times are
fixed clock times, not the real sunrise and sunset. Each light is also in the
picker on its own, along with Eclipse, Edge, Mars over Dunes, Artemis Eclipse
and Moonrise. Sources: `usr/share/backgrounds/periphery/CREDITS.md`.
