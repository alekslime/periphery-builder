#!/usr/bin/env python3
"""
Periphery's installer, the window. It asks the questions; engine.py does the work as root.

Language and keyboard, disk, account, one last look, then a ring that fills up.
"""
import json
import math
import re
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.request
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GnomeDesktop", "4.0")
from gi.repository import Adw, Gdk, Gio, GLib, GnomeDesktop, Gtk  # noqa: E402

ENGINE = ["sudo", "-n", "python3", "-I", str(Path(__file__).resolve().parent / "engine.py")]
LOG = Path("/var/log/periphery-installer.log")
GB = 1000 ** 3
SHORTEST_PASSWORD = 6
TAKEN = {"root", "daemon", "bin", "sys", "sync", "games", "man", "lp", "mail", "news", "nobody", "gdm", "sudo", "admin"}
CSS = """
.disk { padding: 18px 14px 14px; border-radius: 14px; min-width: 150px; }
.disk:checked { background-color: alpha(var(--accent-bg-color), .16); box-shadow: inset 0 0 0 2px var(--accent-bg-color); }
.percent { font-size: 46px; font-weight: 800; font-feature-settings: "tnum"; }
.ring { color: var(--accent-bg-color); }
.summary-icon { color: var(--accent-color); }
"""


# ---------- Small decisions, without a window ----------

def user_name(name):
    """A user name made from a real name: "Élodie Martin" becomes "elodie"."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower().split()
    return re.sub(r"[^a-z0-9]", "", plain[0]).lstrip("0123456789")[:32] if plain else ""


def account_problem(name, user, computer, password, again):
    """What to fix on the account page, or "" when it is ready. None while it is simply unfinished."""
    if user and not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", user):
        return "The user name needs small letters and numbers only, starting with a letter."
    if user in TAKEN:
        return "That user name belongs to the system. Pick another one."
    if computer and not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?", computer):
        return "The computer name needs letters, numbers and dashes only."
    if re.search(r"[:,=]", name):
        return "Your name can't contain : , or ="
    return password_problem(password, again) if name.strip() and user and computer else None


def password_problem(password, again):
    if password and len(password) < SHORTEST_PASSWORD:
        return f"The password needs at least {SHORTEST_PASSWORD} characters."
    if again and not password.startswith(again):
        return "The two passwords are different."
    return "" if password and password == again else None


def size_text(size):
    return f"{size / GB / 1000:.1f} TB" if size >= 1000 * GB else f"{size / GB:.0f} GB"


def time_left(started, first, done, now):
    """A rough "About 2 minutes left", once there is enough to go by."""
    if done - first < 0.08:
        return ""
    minutes = (now - started) / (done - first) * (1 - done) / 60
    return "Less than a minute left" if minutes < 1 else f"About {round(minutes)} minute{'s' if round(minutes) > 1 else ''} left"


# ---------- What can be chosen ----------

def languages():
    """[(locale, name)], by name."""
    found = {}
    for line in Path("/usr/share/i18n/SUPPORTED").read_text().splitlines():
        locale = line.split(" ")[0]
        if "UTF-8" in line and re.fullmatch(r"[a-z]{2,3}_[A-Z]{2}(\.UTF-8)?", locale):
            name = GnomeDesktop.get_language_from_locale(locale, None)
            if name:
                found[locale] = name
    return sorted(found.items(), key=lambda item: item[1])


def keyboards():
    info = GnomeDesktop.XkbInfo()
    found = {k: info.get_layout_info(k)[1] for k in info.get_all_layouts()}
    return sorted(((k, name) for k, name in found.items() if name and re.fullmatch(r"[a-z]+(\+[A-Za-z0-9_-]+)?", k)),
                  key=lambda item: item[1])


def time_zones():
    zones = []
    for line in Path("/usr/share/zoneinfo/tzdata.zi").read_text().splitlines():
        kind, *rest = line.split(" ")
        name = rest[0] if kind == "Z" else rest[1] if kind == "L" else ""
        if re.match(r"(Africa|America|Antarctica|Arctic|Asia|Atlantic|Australia|Europe|Indian|Pacific)/", name):
            region, _slash, city = name.partition("/")
            zones.append((name, f"{city.replace('_', ' ').replace('/', ', ')} ({region})"))
    there = {z for z in zones if Path("/usr/share/zoneinfo", z[0]).is_file()}     # old names can be left out
    return sorted(there, key=lambda item: item[1]) + [("Etc/UTC", "UTC")]


# ---------- Pieces of the window ----------

class Ring(Gtk.Overlay):
    """Progress as a circle, with Periphery's dot travelling along it."""

    def __init__(self):
        super().__init__(halign=Gtk.Align.CENTER)
        self.shown = 0.0
        self.area = Gtk.DrawingArea(content_width=230, content_height=230, css_classes=["ring"])
        self.area.set_draw_func(self._draw)
        self.set_child(self.area)
        self.text = Gtk.Label(label="0%", css_classes=["percent"])
        self.add_overlay(self.text)
        target = Adw.CallbackAnimationTarget.new(self._move)
        self.glide = Adw.SpringAnimation.new(self, 0, 0, Adw.SpringParams.new(1, 1, 22), target)
        self.glide.set_epsilon(0.0005)

    def set(self, done):
        self.glide.pause()
        self.glide.set_value_from(self.shown)
        self.glide.set_value_to(done)
        self.glide.play()

    def _move(self, value):
        self.shown = min(1.0, max(0.0, value))
        self.text.set_label(f"{round(self.shown * 100)}%")
        self.area.queue_draw()

    def _draw(self, area, cr, width, height):
        ink, green = self.text.get_color(), area.get_color()
        radius, top = min(width, height) / 2 - 12, -math.pi / 2
        cr.translate(width / 2, height / 2)
        cr.set_line_width(5)
        cr.set_line_cap(1)      # round
        cr.set_source_rgba(ink.red, ink.green, ink.blue, 0.10)
        cr.arc(0, 0, radius, 0, 2 * math.pi)
        cr.stroke()
        end = top + 2 * math.pi * self.shown
        cr.set_source_rgba(green.red, green.green, green.blue, 1)
        cr.arc(0, 0, radius, top, end)
        cr.stroke()
        cr.arc(math.cos(end) * radius, math.sin(end) * radius, 9, 0, 2 * math.pi)
        cr.fill()


class Choice(Adw.ComboRow):
    """A row that opens a long list with a search box."""

    def __init__(self, title, options, chosen):
        names = Gtk.StringList.new([name for _key, name in options])
        super().__init__(title=title, model=names, enable_search=True, search_match_mode=Gtk.StringFilterMatchMode.SUBSTRING,
                         expression=Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"))
        self.keys = [key for key, _name in options]
        self.choose(chosen)

    def choose(self, key):
        if key in self.keys:
            self.set_selected(self.keys.index(key))

    @property
    def key(self):
        return self.keys[self.get_selected()]

    @property
    def words(self):
        return self.get_selected_item().get_string()


def label(text, *css, **props):
    return Gtk.Label(label=text, wrap=True, justify=Gtk.Justification.CENTER, css_classes=list(css), **props)


def button(text, slot, *css):
    b = Gtk.Button(label=text, css_classes=["pill", *css])
    b.connect("clicked", lambda _b: slot())
    return b


class InstallerWindow(Adw.ApplicationWindow):
    def __init__(self, **kwargs):
        super().__init__(title="Install Periphery", default_width=800, default_height=640, **kwargs)
        css = Gtk.CssProvider()
        css.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.busy = False
        self.disks, self.disk = [], None
        self.nav = Adw.NavigationView()
        self.set_content(self.nav)
        self.connect("close-request", lambda _w: self.busy)     # an install that started must finish
        self.nav.add(self._region_page())
        threading.Thread(target=self._find_time_zone, daemon=True).start()
        self._look_for_disks()

    def _page(self, title, text, content, back=None, forward=None, tag=None):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_start=24, margin_end=24, margin_bottom=20,
                      valign=Gtk.Align.CENTER)
        box.append(label(title, "title-1"))
        if text:
            box.append(label(text, "dim-label", margin_bottom=18))
        box.append(content)
        view = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=Adw.Clamp(child=box, maximum_size=560),
                                                          hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True))
        view.add_top_bar(Adw.HeaderBar(show_title=False, show_back_button=False))
        if back or forward:
            bar = Gtk.CenterBox(margin_start=24, margin_end=24, margin_bottom=22, margin_top=10)
            bar.set_start_widget(back)
            bar.set_end_widget(forward)
            view.add_bottom_bar(bar)
        return Adw.NavigationPage(title=title, child=view, can_pop=bool(back), tag=tag)

    def _back(self):
        return button("Back", self.nav.pop)

    # ---------- Language, keyboard and time ----------

    def _region_page(self):
        self.language = Choice("Language", languages(), "en_US.UTF-8")
        if self.language.key != "en_US.UTF-8":
            self.language.choose("en_US")
        self.keyboard = Choice("Keyboard", keyboards(), "us")
        self.zone = Choice("Time zone", time_zones(), "Europe/London")
        self.zone_touched = False
        self.language.connect("notify::selected", lambda *_a: self._suggest_keyboard())
        self.keyboard.connect("notify::selected", lambda *_a: self._use_keyboard())
        self.zone.connect("notify::selected", lambda *_a: setattr(self, "zone_touched", True))
        group = Adw.PreferencesGroup()
        for row in (self.language, self.keyboard, Adw.EntryRow(title="Try your keyboard here"), self.zone):
            group.add(row)
        return self._page("Language and keyboard", "How do you read, type and tell the time?", group,
                          button("Cancel", self.close), button("Continue", self._show_disks, "suggested-action"))

    def _suggest_keyboard(self):
        found, kind, layout = GnomeDesktop.get_input_source_from_locale(self.language.key)
        if found and kind == "xkb":
            self.keyboard.choose(layout)

    def _use_keyboard(self):
        """The passwords typed on the next pages must come out the same after installing."""
        sources = GLib.Variant("a(ss)", [("xkb", self.keyboard.key)])
        Gio.Settings.new("org.gnome.desktop.input-sources").set_value("sources", sources)

    def _find_time_zone(self):
        """Ubuntu's own service says where this internet connection is. Without an answer, the student picks."""
        try:
            with urllib.request.urlopen("https://geoip.ubuntu.com/lookup", timeout=8) as answer:
                zone = re.search(r"<TimeZone>([\w/+-]+)</TimeZone>", answer.read(4000).decode("utf-8", "replace"))
        except (OSError, ValueError):
            return
        if zone:
            GLib.idle_add(lambda: None if self.zone_touched else self.zone.choose(zone[1]))

    # ---------- Disk ----------

    def _look_for_disks(self):
        def look():
            try:
                found = json.loads(subprocess.run([*ENGINE, "probe"], capture_output=True, text=True, check=True).stdout)["disks"]
            except (OSError, ValueError, subprocess.CalledProcessError):
                found = None
            GLib.idle_add(self._disks_found, found)
        threading.Thread(target=look, daemon=True).start()

    def _disks_found(self, disks):
        self.disks = disks
        if getattr(self, "disk_box", None):
            self._fill_disks()

    def _show_disks(self):
        self.disk_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        self.disk_next = button("Continue", self._show_account, "suggested-action")
        self.nav.push(self._page("Choose a disk", "Periphery will be installed on the disk you select.", self.disk_box,
                                 self._back(), self.disk_next))
        self._fill_disks()

    def _fill_disks(self):
        while child := self.disk_box.get_first_child():
            self.disk_box.remove(child)
        self.disk_next.set_sensitive(False)
        if not self.disks:
            text = ("The disks could not be read." if self.disks is None else
                    "No disk with at least 20 GB was found.")
            self.disk_box.append(label(text))
            self.disk_box.append(button("Look Again", self._look_for_disks))
            return
        cards = Gtk.Box(spacing=14, halign=Gtk.Align.CENTER)
        first = None
        for disk in self.disks:
            inside = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            icon = "drive-removable-media" if disk["usb"] else "drive-harddisk"
            inside.append(Gtk.Image(icon_name=icon, pixel_size=72, margin_bottom=6))
            inside.append(label(disk["name"], "heading", max_width_chars=18))
            inside.append(label(f"{size_text(disk['size'])}, {'empty' if disk['empty'] else 'in use'}", "dim-label", "caption"))
            card = Gtk.ToggleButton(child=inside, css_classes=["flat", "disk"], group=first)
            first = first or card
            card.connect("toggled", lambda c, d=disk: c.get_active() and self._pick_disk(d))
            cards.append(card)
        self.disk_box.append(Gtk.ScrolledWindow(child=cards, vscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_width=True,
                                                halign=Gtk.Align.CENTER))

        self.keep = Adw.SwitchRow()
        self.keep.connect("notify::active", lambda *_a: self._describe_disk())
        self.encrypt = Adw.ExpanderRow(title="Encrypt with a password", show_enable_switch=True, enable_expansion=False,
                                       subtitle="Nobody can read this disk without it. It can't be recovered if you forget it.")
        self.pass1, self.pass2 = Adw.PasswordEntryRow(title="Disk password"), Adw.PasswordEntryRow(title="The same again")
        for row in (self.pass1, self.pass2):
            row.connect("changed", lambda _r: self._check_disk())
            self.encrypt.add_row(row)
        self.encrypt.connect("notify::enable-expansion", lambda *_a: self._check_disk())
        group = Adw.PreferencesGroup()
        group.add(self.keep)
        group.add(self.encrypt)
        self.disk_box.append(group)
        self.disk_note = label("", "caption")
        self.disk_box.append(self.disk_note)
        own = Gtk.Button(label="Choose partitions yourself…", css_classes=["flat"], halign=Gtk.Align.CENTER)
        own.connect("clicked", lambda _b: self._advanced())
        self.disk_box.append(own)
        if len(self.disks) == 1:
            first.set_active(True)
        else:
            group.set_sensitive(False)
        self.disk_group = group

    def _pick_disk(self, disk):
        self.disk = disk
        self.disk_group = getattr(self, "disk_group", None)
        beside = disk["beside"]
        self.keep.set_visible(bool(beside))
        self.keep.set_active(bool(beside))      # the careful choice first
        if beside:
            self.keep.set_title(f"Keep {beside['keeps']} on this disk")
            self.keep.set_subtitle(f"Periphery gets {size_text(beside['size'])}")
        if self.disk_group:
            self.disk_group.set_sensitive(True)
        self._describe_disk()

    def _describe_disk(self):
        disk = self.disk
        if self.keep.get_active() and disk["beside"]:
            text = "Make a copy of your important files first. Nothing changes before the last step."
        elif disk["empty"]:
            text = "This disk is empty."
        else:
            text = f"Everything on this disk will be erased. {disk['why']}".strip()
        self.disk_note.set_label(text)
        self._check_disk()

    def _check_disk(self):
        problem = password_problem(self.pass1.get_text(), self.pass2.get_text()) if self.encrypt.get_enable_expansion() else ""
        self.pass2.set_css_classes(["error"] if problem else [])
        self.pass2.set_tooltip_text(problem or None)
        self.disk_next.set_sensitive(bool(self.disk) and problem == "")

    def _advanced(self):
        """Calamares can do any layout. It asks its own questions."""
        subprocess.Popen(["/usr/bin/calamares-launch-normal"], start_new_session=True)
        self.close()

    # ---------- Account ----------

    def _show_account(self):
        if not getattr(self, "account_page", None):
            self.name = Adw.EntryRow(title="Your name")
            self.user = Adw.EntryRow(title="User name")
            self.computer = Adw.EntryRow(title="Name of this computer")
            self.word1, self.word2 = Adw.PasswordEntryRow(title="Password"), Adw.PasswordEntryRow(title="The same again")
            self.suggested = ("", "")
            group = Adw.PreferencesGroup()
            for row in (self.name, self.user, self.computer, self.word1, self.word2):
                row.connect("changed", lambda _r: self._check_account())
                group.add(row)
            self.name.connect("changed", lambda _r: self._suggest_names())
            self.account_note = label(" ", "caption", margin_top=10)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            box.append(group)
            box.append(self.account_note)
            self.account_next = button("Continue", self._show_summary, "suggested-action")
            self.account_page = self._page("Your account", "You will use this to log in.", box, self._back(), self.account_next)
        self.nav.push(self.account_page)
        self._check_account()
        self.name.grab_focus()

    def _suggest_names(self):
        """Fills in the other two names, until the student changes them."""
        user = user_name(self.name.get_text())
        new = (user, f"periphery-{user}" if user else "")
        for row, old, text in zip((self.user, self.computer), self.suggested, new):
            if row.get_text() == old:
                row.set_text(text)
        self.suggested = new

    def _check_account(self):
        problem = account_problem(*(row.get_text() for row in (self.name, self.user, self.computer, self.word1, self.word2)))
        self.account_note.set_label(problem or " ")
        self.account_next.set_sensitive(problem == "")

    # ---------- One last look ----------

    def _show_summary(self):
        disk, keep = self.disk, self._keeps()
        where = f"{disk['name']}, {size_text(disk['size'])}"
        what = (f"{disk['beside']['keeps'][0].upper()}{disk['beside']['keeps'][1:]} stays. Periphery gets "
                f"{size_text(disk['beside']['size'])}." if keep else
                "The whole disk is used." if disk["empty"] else "Everything on this disk will be erased.")
        rows = [("drive-harddisk-symbolic", where, what + (" Encrypted." if self.encrypt.get_enable_expansion() else "")),
                ("avatar-default-symbolic", self.name.get_text(), f"{self.user.get_text()} on {self.computer.get_text()}"),
                ("preferences-desktop-locale-symbolic", self.language.words, f"Keyboard: {self.keyboard.words}"),
                ("preferences-system-time-symbolic", self.zone.words, "Time zone")]
        group = Adw.PreferencesGroup()
        for icon, title, text in rows:
            row = Adw.ActionRow(title=title, subtitle=text, use_markup=False)
            row.add_prefix(Gtk.Image(icon_name=icon, pixel_size=20, css_classes=["summary-icon"]))
            group.add(row)
        erases = not keep and not disk["empty"]
        go = button("Erase and Install" if erases else "Install", self._install,
                    "destructive-action" if erases else "suggested-action")
        self.nav.push(self._page("Ready to install", "Until now nothing on this computer has changed.", group, self._back(), go))

    def _keeps(self):
        return bool(self.disk["beside"]) and self.keep.get_active()

    # ---------- Installing ----------

    def choices(self):
        return {"disk": self.disk["path"], "size": self.disk["size"], "serial": self.disk["serial"], "keep": self._keeps(),
                "passphrase": self.pass1.get_text() if self.encrypt.get_enable_expansion() else "",
                "account": {"name": self.name.get_text().strip(), "user": self.user.get_text(), "password": self.word1.get_text()},
                "hostname": self.computer.get_text(), "locale": self.language.key, "timezone": self.zone.key,
                "keyboard": self.keyboard.key}

    def _install(self):
        self.ring = Ring()
        self.step = label("Preparing the disk", "dim-label")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.append(self.ring)
        box.append(label("Installing Periphery", "title-2", margin_top=22))
        box.append(self.step)
        box.append(label("You can keep using the desktop while this runs.", "dim-label", "caption", margin_top=34))
        page = self._page("", "", box)
        page.set_title("Installing")
        self.nav.push(page)
        self.busy = True
        self.set_deletable(False)
        self.awake = self.get_application().inhibit(
            self, Gtk.ApplicationInhibitFlags.SUSPEND | Gtk.ApplicationInhibitFlags.IDLE | Gtk.ApplicationInhibitFlags.LOGOUT,
            "Periphery is being installed")
        self.copying = None
        threading.Thread(target=self._work, args=(json.dumps(self.choices()),), daemon=True).start()

    def _work(self, choices):
        last = {}
        try:
            work = subprocess.Popen([*ENGINE, "install"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            work.stdin.write(choices)
            work.stdin.close()
            for line in work.stdout:
                last = json.loads(line)
                if "done" in last:
                    GLib.idle_add(self._progress, last["step"], last["done"])
            work.wait()
        except (OSError, ValueError) as error:
            last = {"problem": "The installer stopped.", "detail": str(error)}
        GLib.idle_add(self._finished, last)

    def _progress(self, step, done):
        self.ring.set(done)
        left = ""
        if step == "Copying files":
            self.copying = self.copying or (time.monotonic(), done)
            left = time_left(*self.copying, done, time.monotonic())
        self.step.set_label(f"{step}. {left}".strip() if left else step)

    def _finished(self, last):
        self.busy = False
        self.set_deletable(True)
        self.get_application().uninhibit(self.awake)
        if last.get("done") == 1.0:
            # Let the ring close first.
            GLib.timeout_add(900, self._show_done)
        else:
            self._show_problem(last.get("problem", "The installer stopped."))

    def _show_done(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.append(Gtk.Image(icon_name="periphery-logo", pixel_size=120, margin_bottom=16))
        box.append(label("Periphery is installed", "title-1"))
        box.append(label("Restart, and take the USB stick out when the screen asks for it.", "dim-label", margin_bottom=20))
        actions = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        actions.append(button("Keep Looking Around", self.close))
        actions.append(button("Restart Now", lambda: subprocess.Popen(["sudo", "-n", "systemctl", "reboot"]), "suggested-action"))
        box.append(actions)
        page = self._page("", "", box)
        page.set_title("Done")
        self.nav.push(page)
        if not self.is_active():
            note = Gio.Notification.new("Periphery is installed")
            note.set_body("Restart when you are ready.")
            self.get_application().send_notification("done", note)

    def _show_problem(self, text):
        try:
            words = LOG.read_text(encoding="utf-8", errors="replace")[-20000:]
        except OSError:
            words = "There is no log."
        log = Gtk.TextView(editable=False, monospace=True, left_margin=10, right_margin=10, top_margin=10, bottom_margin=10)
        log.get_buffer().set_text(words)
        details = Gtk.Expander(label="What happened", child=Gtk.ScrolledWindow(child=log, min_content_height=200, css_classes=["card"]))
        again = button("Start Over", self._start_over, "suggested-action")
        again.set_halign(Gtk.Align.CENTER)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        box.append(details)
        box.append(again)
        self.nav.push(self._page("The installation stopped", text, box))

    def _start_over(self):
        self.disks, self.disk = [], None
        self._look_for_disks()
        self.nav.replace([self._region_page()])


def activate(app):
    window = app.get_active_window() or InstallerWindow(application=app)
    window.present()


def main():
    app = Adw.Application(application_id="org.periphery.Installer", flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
    app.connect("activate", activate)
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
