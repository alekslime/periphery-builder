# Periphery OS

An Ubuntu 26.04 LTS system for students who want to learn things properly. AI
is blocked from the first start, and what you'd need instead is built in:
hints, good books and courses, and the tools for your subject.

It's the student's own computer, so anything can be turned off. Turning AI back
on takes a reason and a minute of waiting, and that's all.

![The desktop with the Library open](previews/system/library.png)

## What's in it

| | |
|---|---|
| **Focus** | Blocks AI chatbots, code assistants, AI search, homework sites and more, in the whole system and in the browsers. [FOCUS.md](FOCUS.md) |
| **I'm Stuck** | Describe the problem, get hints one at a time and never the answer. It remembers your problems and what solved them. C, Python and maths so far. [STUCK.md](STUCK.md) |
| **Library** | Free books, courses and practice for 22 subjects. 136 books with covers. The Python and C manuals work offline. |
| **Welcome** | Pick what you study and it installs the tools: 17 fields, 88 tools. [WELCOME_APP.md](WELCOME_APP.md) |
| **The desktop** | GNOME with plain light and dark windows, help in the corner of the screen, a ring clock on the login screen, and a desert that follows the time of day. [BRANDING.md](BRANDING.md) |

| I'm Stuck | Focus, during the minute of waiting |
|---|---|
| ![A problem with two hints and things to read](previews/system/stuck.png) | ![A ring filling up, with one button to keep blocking](previews/system/focus-minute.png) |
| **The login screen** | **The installer** |
| ![A ring clock over the desert](previews/system/login.png) | ![Choosing a disk](previews/system/installer.png) |

More in [previews/system](previews/system).

## Where it stands

In development. There is no download yet, so you build the ISO yourself. It has
only run in virtual machines so far, not on real hardware.

| Installing | Installs | Starts afterwards |
|---|---|---|
| Encrypted disk, UEFI with Secure Boot | yes | yes |
| Whole disk, BIOS | yes | yes |
| Whole disk, UEFI, not encrypted | yes | not tested yet |
| Next to Windows (a stand-in, not real Windows) | yes | not tested yet |

Don't install it next to a Windows you care about yet.

## Build it

You need an Ubuntu 26.04 machine or virtual machine with about 30 GB free.

```bash
sudo apt install mmdebstrap squashfs-tools xorriso mtools grub-pc-bin grub-common rsync
sudo rootfs/build-rootfs.sh build/rootfs    # the base system, once
sudo ./full-build.sh                        # the ISO, about a minute
sudo ./full-build.sh --release              # the same, slower and smaller
```

The base is never changed. Every build works in its own new folder,
`build/run-<date>`, which also gets the ISO. Nothing is deleted for you, so
remove old runs when you need the space.

| Path | |
|---|---|
| `rootfs/` | The base: package list, apt sources, shell extensions |
| `overlay/` | Everything Periphery adds, at its real path. Our apps are in `usr/share/periphery-*` |
| `apply-overlay.sh` | Copies `overlay/` into a system folder |
| `full-build.sh`, `build.sh` | Base + overlay → system image → ISO |
| `branding/` | Scripts that draw the icons, boot animation, start menu and shell theme |
| `tests/` | See below |

The ISO starts on UEFI, with Secure Boot on, and on BIOS. It uses
Ubuntu's signed shim, GRUB and kernel.

## Tests

```bash
python3 tests/test_focus.py     # the blocker, on a throwaway folder
python3 tests/test_stuck.py     # I'm Stuck; its window tests need a display
python3 tests/test_library.py   # the Library's list and window
python3 tests/test_installer.py # the installer's decisions; touches no disk
python3 tests/check_links.py    # every link in Library and I'm Stuck
python3 tests/check_tools.py    # every tool in Welcome; run it on Ubuntu 26.04
```

## The installer

Our own, in `overlay/usr/share/periphery-installer/`. The window
(`periphery_installer.py`) asks the questions, and `engine.py` does the work with
Ubuntu's standard tools: `sfdisk`, `cryptsetup`, `unsquashfs`, `grub-install`. It
can use a whole disk or make room next to Windows, with or without encryption,
and everything it must have is on the ISO. Online, it also suggests your
time zone and fetches your language's translations. Its log ends up in `/var/log/installer/`.

Calamares is still on the ISO for people who want to choose their partitions
themselves ("Choose partitions yourself…" on the disk page).

Both finish with `overlay/usr/libexec/periphery-finish-install`, inside the new
system. It takes the installers off the disk and makes sure AI is blocked.

[HANDOFF.md](HANDOFF.md) is the log of the earlier KDE-based version.
