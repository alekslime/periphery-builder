<p align="center"><img src="previews/system/boot.gif" width="480" alt="The boot animation: a dot of light weaves the Periphery logo"></p>

<h1 align="center">Periphery OS</h1>

<p align="center">A computer for students who want to learn it themselves.</p>

Periphery is a Linux system, based on Ubuntu 26.04 LTS, where AI is blocked from
the first start. What you'd need instead is built in: hints, good books and
courses, and the tools for your subject. It's for any student, with computer
science and engineering first.

The name is the idea. The quick answer sits in the middle of the circle. You
learn by working your way around the edge.

![The desktop with the Library open](previews/system/library.png)

## Not a cage

It's your computer, so you can turn anything off. Turning AI back on takes a
reason and a minute of waiting, which is long enough to ask yourself if you need
it. You can also take a break, and the block comes back by itself.

## What's in it

### Focus: no AI, everywhere

Blocks chatbots, code assistants, AI search, homework sites and more, in the
whole system and in the browsers. [How it works](FOCUS.md)

| The switches | The minute of waiting |
|---|---|
| ![Focus with its categories](previews/system/focus.png) | ![A ring filling up, with one button to keep blocking](previews/system/focus-minute.png) |

### I'm Stuck: hints, never the answer

Write down what you tried and get one hint at a time, with things to read. It
remembers your problems and what solved them. It covers C, Python and maths so
far. [More](STUCK.md)

![A problem with two hints and things to read](previews/system/stuck.png)

### Library: where to learn it

Free books, courses and practice for 22 subjects, with 136 book covers on the
shelves. The Python and C manuals work offline.

### Welcome: your tools, installed

Pick what you study and it installs what you need, from 17 fields and 88 tools.
[More](WELCOME_APP.md)

![Choosing what you study](previews/system/welcome.png)

### The desktop

GNOME, with light and dark windows, help in the corner of the screen and a
desert that follows the time of day. [How it looks, and why](BRANDING.md)

| Light | Dark |
|---|---|
| ![The desktop in light mode](previews/system/desktop-light.png) | ![The desktop in dark mode](previews/system/desktop-dark.png) |
| **Help in the corner** | **All apps** |
| ![Hints, Library, Manuals and My Notes in the corner](previews/system/corner.png) | ![The app grid](previews/system/all-apps.png) |
| **The login screen** | **The installer** |
| ![A ring clock over the desert](previews/system/login.png) | ![Choosing a disk](previews/system/installer.png) |

![The desert at dawn, day, golden hour, dusk and night](previews/gnome/desert-all-day.png)

## Where it stands

In development. There is no download yet, so you build the ISO yourself. It has
only run in virtual machines so far, not on real hardware.

| Installing | Installs | Starts afterwards |
|---|---|---|
| Encrypted disk, UEFI with Secure Boot | yes | yes |
| Whole disk, BIOS | yes | yes |
| Whole disk, UEFI, not encrypted, no internet | yes | yes |
| Next to Windows (a stand-in, not real Windows) | yes | yes, and the Windows files were untouched |

Starting a real Windows from the menu is untested, so don't install it next to a
Windows you care about yet.

## Build it

On Ubuntu 26.04, with about 30 GB free:

```bash
sudo apt install mmdebstrap squashfs-tools xorriso mtools grub-pc-bin grub-common rsync
sudo rootfs/build-rootfs.sh build/rootfs    # the base system, once
sudo ./full-build.sh                        # the ISO
```

[BUILDING.md](BUILDING.md) has the folders, the tests and how the installer works.

## Change the design

| To change | Edit |
|---|---|
| Logo | `branding/logos/` |
| Boot animation | `branding/make-boot-images.py` and `overlay/usr/share/plymouth/themes/periphery/` |
| Start menu | `branding/make-images.py` and `overlay/usr/share/grub/themes/periphery/` |
| Panel, dock and corner | `overlay/usr/share/gnome-shell/extensions/periphery@periphery-os/` |
| Login screen | `overlay/usr/share/gnome-shell/extensions/periphery-login@periphery-os/` |
| Shell theme and icons | `branding/make-shell-theme.py`, `branding/make-icons.py` |
| Window buttons and colours | `overlay/etc/skel/.config/gtk-4.0/gtk.css` |
| Wallpapers | `overlay/usr/share/backgrounds/periphery/` |

Then run `full-build.sh` again to see it.
