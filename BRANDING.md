# Periphery OS — Branding Assets

Built from your uploaded desert wallpaper photo and the two-color "eclipse mark"
logo (a solid circle with a cutout hole — not a separate dot color, confirmed by
pixel inspection: both logo variants use exactly two colors, background + shape).

Palette used (sourced from your screenshot):
| Hex | Use |
|---|---|
| `#28443A` | Dark green — logo/panel fill |
| `#F1EEE4` | Cream — logo/text on dark |
| `#D6A85D` | Gold — accent (progress bar, GRUB highlight) |
| `#17231F` | Near-black green — GRUB background |
| `#82B6C7` | Sky blue (present in photo, not separately applied) |
| `#789B88` | Sage (present in photo, not separately applied) |

## What this covers

| Surface | Path | Confidence |
|---|---|---|
| Plasma wallpaper picker entry | `/usr/share/wallpapers/Periphery/` | ✅ Solid — standard KDE wallpaper package format |
| Generic background refs | `/usr/share/backgrounds/periphery/` | ✅ Solid |
| App icon / distributor logo | `/usr/share/icons/hicolor/*/apps/` | ✅ Solid — standard hicolor theme, all common sizes |
| Pixmap fallback logo | `/usr/share/pixmaps/periphery-logo.png` | ✅ Solid |
| `/etc/os-release` branding | `LOGO=periphery-logo` references the hicolor icon | ✅ Solid, but **placeholder URLs** — edit `HOME_URL`/`SUPPORT_URL`/`PRIVACY_POLICY_URL` before shipping |
| SDDM login screen | `/usr/share/sddm/themes/periphery/` + `/etc/sddm.conf.d/60-periphery.conf` | ⚠️ Verify — custom QML theme (pure QtQuick, stub-tested, needs a real boot to confirm login); revert = delete 60-periphery.conf |
| Plymouth boot splash | `/usr/share/plymouth/themes/periphery/` | ⚠️ Verify — real script-theme (background + panel + wordmark + progress bar), but needs `update-alternatives` to activate (see below) and a real boot test — Plymouth script syntax can't be tested outside a real boot |
| GRUB boot menu | `build.sh` + `overlay/.../periphery-grub.jpg` | ⚠️ Verify — darkened desert photo bg with gold highlight; GRUB falls back to the solid-color menu if the image is missing |
| Calamares installer | `/etc/calamares/branding/periphery/` | ⚠️ Verify — branding.desc + QML slideshow + sidebar colors; needs a live-ISO run to confirm |
| Default wallpaper for new users | `/etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc` | ❌ **Confirmed not working** — tested via a full Calamares install on real hardware/VM disk (not just live session). New users land on Plasma's default wallpaper, not Periphery. The skel config isn't taking effect, likely because Plasma regenerates its containment config from its own internal defaults on first login rather than reading whatever's pre-seeded in `~/.config`. **Current fallback: one manual click** — System Settings → Appearance → Wallpaper → Periphery. Package itself is confirmed correctly registered and selectable (see Phase 4). If this needs to be fully automatic later, the more reliable approach is a Calamares `shellprocess` module step that runs post-install (after the user account exists) and directly sets the wallpaper via `kwriteconfig` / `plasma-apply-wallpaperimage`, rather than relying on skel being read at first login. Not implemented — low priority, since manual selection is a single click. |

## Install

```bash
cd ~/periphery-builder
cp -r /path/to/branding-overlay/overlay/* overlay/
cp /path/to/branding-overlay/build.sh build.sh   # replaces existing build.sh with GRUB branding added

git add overlay/ build.sh
git commit -m "Add branding: wallpaper, logo, SDDM/Plymouth/GRUB theming"
```

Then run the normal pipeline:

```bash
sudo ROOTFS=/home/aleks/periphery/build/rootfs ./apply-overlay.sh
sudo mksquashfs build/rootfs build/iso/casper/filesystem.squashfs -comp gzip -noappend
sudo ./build.sh
```

## Activating Plymouth (one-time, inside the rootfs)

Copying the theme files isn't enough on its own — Plymouth needs to be told to
use it. Inside `systemd-nspawn`:

```bash
sudo systemd-nspawn -D ~/periphery/build/rootfs /bin/bash -c '
update-alternatives --install /usr/share/plymouth/themes/default.plymouth \
  default.plymouth /usr/share/plymouth/themes/periphery/periphery.plymouth 100
update-alternatives --set default.plymouth /usr/share/plymouth/themes/periphery/periphery.plymouth
update-initramfs -u
'
```

That last step regenerates the initramfs so Plymouth picks up the new theme —
without it, casper's existing `initrd` in `build/iso/casper/` still has the old
theme baked in, and you'd need to re-copy the updated initrd into staging too.

## Verifying SDDM theme name

```bash
sudo systemd-nspawn -D ~/periphery/build/rootfs /bin/bash -c 'ls /usr/share/sddm/themes/'
```

If it's not `breeze`, move `theme.conf.user` to
`overlay/usr/share/sddm/themes/<actual-name>/theme.conf.user` instead.

## Boot-test checklist

- [ ] GRUB menu shows dark green background, gold-highlighted selected entry, readable text
- [ ] Plymouth splash shows desert photo, translucent panel, wordmark, gold progress bar filling left→right
- [ ] SDDM login screen shows the desert wallpaper as background
- [ ] After first login (or manually), Plasma desktop wallpaper is the desert photo — check picker regardless: **System Settings → Appearance → Wallpaper → Periphery**
- [ ] `cat /etc/os-release` shows `PRETTY_NAME="Periphery OS v1"` and correct `LOGO=`
- [ ] KInfoCenter / "About This System" shows the Periphery icon, not a blank/broken image
- [ ] Calamares welcome page shows the Periphery name, banner art, and green/gold sidebar
- [ ] Calamares slideshow cycles Periphery slides over the desert wallpaper during install

## GNOME wallpaper

The default is `desert-day.xml`: one desert photo in five lights (dawn, day,
golden hour, dusk, night) that fade into each other over 24 hours. The times are
fixed clock times, not the real sunrise and sunset. Each light is also in the
picker on its own, along with Eclipse, Edge, Mars over Dunes, Artemis Eclipse
and Moonrise.

- Images and sources: `/usr/share/backgrounds/periphery/` (`CREDITS.md`)
- Picker entries: `/usr/share/gnome-background-properties/periphery.xml`
- Defaults: `/usr/share/glib-2.0/schemas/90_periphery.gschema.override`,
  compiled by `full-build.sh`

## GNOME theme

Base colour is the terminal green `#14201B`, with `#1A2822` windows, `#24362E`
cards, sand `#C8B08A` and cream `#EEEADD`.

| Part | Path |
|---|---|
| Top bar, menus, dock, overview | `/usr/share/themes/Periphery/gnome-shell/` |
| App colours (dark style only) | `/etc/skel/.config/gtk-4.0/gtk.css`, `gtk-3.0/gtk.css` |
| Icons (Terminal, I'm Stuck, Welcome, app grid) | `/usr/share/icons/Periphery/` |
| Terminal palette | `/etc/skel/.local/share/org.gnome.Ptyxis/palettes/` |
| Prompt, `fastfetch` logo | `/usr/share/periphery/`, `/etc/fastfetch/` |
| Defaults (dock, fonts, pinned apps) | `90_periphery.gschema.override` |

The logo is a green disc with a **cream** dot. Dot position in disc radii:
0.442 right, 0.388 up, radius 0.228.

Screenshots in `previews/gnome/` are from a real GNOME Shell 50.1 running
headless. Not themed yet: the login screen (GDM), the Welcome app, and the
Calamares packages for GNOME.
