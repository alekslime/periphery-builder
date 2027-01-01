#!/usr/bin/env python3
"""
Periphery Focus: shows what is blocked and lets the student change it.

Turning something on is instant. Turning something off needs a reason and a
minute of waiting, same as on the command line: all the rules live in
/usr/bin/periphery-focus, which this window runs through pkexec.
"""
import sys
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

sys.path.append(str(Path(__file__).resolve().parent.parent / "periphery-common"))
from ring import Ring  # noqa: E402

TOOL = "/usr/bin/periphery-focus"
LISTS = Path("/usr/share/periphery-focus/lists")
STATE = Path("/var/lib/periphery-focus/enabled")
PENDING = Path("/var/lib/periphery-focus/rearm.state")
BREAK = Path("/var/lib/periphery-focus/break.times")
LOG = Path("/var/lib/periphery-focus/off.log")
WAIT = 60
CSS = """
.ring { color: var(--accent-bg-color); transition: color 400ms ease; }
.ring.open { color: #C2A274; }
.seconds { font-size: 46px; font-weight: 700; font-feature-settings: "tnum"; color: var(--accent-color); }
.hero { font-size: 22px; font-weight: 800; letter-spacing: -0.3px; font-feature-settings: "tnum"; }
"""


def read_category(path):
    info = {"id": path.stem, "title": path.stem, "about": "", "count": 0}
    for line in path.read_text(encoding="utf-8").splitlines():
        for key in ("title", "about"):
            if line.startswith(f"# {key}: "):
                info[key] = line.split(": ", 1)[1]
        if line.strip() and not line.startswith("#"):
            info["count"] += 1
    return info


def read_enabled(categories, state=STATE):
    """Same rule as the command: no state file means everything is on."""
    known = [c["id"] for c in categories]
    try:
        saved = set(state.read_text().split())
    except OSError:
        return known
    return [c for c in known if c in saved]


def read_break(path=BREAK):
    """(start, end) of the break in seconds since 1970, or None."""
    try:
        start, end = (int(n) for n in path.read_text().split())
    except (OSError, ValueError):
        return None
    return (start, end) if end > start else None


def label(text, *css, **props):
    return Gtk.Label(label=text, wrap=True, css_classes=list(css), **props)


def in_a_sentence(title):
    """"Chatbots" becomes "chatbots", while "AI search" stays as it is."""
    return title if title[:2].isupper() else title[0].lower() + title[1:]


def pill(text, slot, *css):
    b = Gtk.Button(label=text, css_classes=["pill", *css])
    b.connect("clicked", lambda _b: slot())
    return b


class FocusWindow(Adw.ApplicationWindow):
    def __init__(self, **kwargs):
        super().__init__(title="Focus", default_width=480, default_height=720, **kwargs)
        self.categories = [read_category(f) for f in sorted(LISTS.glob("*.txt"))]
        self.process = None
        self.syncing = False
        self.nav = Adw.NavigationView()
        self.toasts = Adw.ToastOverlay(child=self.nav)
        self.set_content(self.toasts)
        self.nav.add(self._page("Focus", self._build_main()))
        self.refresh()
        self.monitor = Gio.File.new_for_path(str(STATE)).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.monitor.connect("changed", lambda *_: self.refresh())
        self.clock = GLib.timeout_add_seconds(10, self._tick)
        self.connect("close-request", self._closing)

    @staticmethod
    def _page(title, content, *buttons, can_pop=True):
        """A page with its buttons fixed at the bottom, as wide as the window."""
        view = Adw.ToolbarView(content=Gtk.ScrolledWindow(
            child=Adw.Clamp(child=content, maximum_size=480, margin_start=24, margin_end=24, margin_bottom=24),
            hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True))
        view.add_top_bar(Adw.HeaderBar(show_title=False))
        if buttons:
            row = Gtk.Box(spacing=10, homogeneous=True, margin_start=24, margin_end=24, margin_top=12, margin_bottom=22)
            for b in buttons:
                row.append(b)
            view.add_bottom_bar(Adw.Clamp(child=row, maximum_size=480))
        return Adw.NavigationPage(title=title, child=view, can_pop=can_pop)

    # ---------- Main page ----------

    def _build_main(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.ring = Ring(Gtk.Image(icon_name="periphery-logo", pixel_size=84), size=190)
        self.ring.set_margin_bottom(14)
        top.append(self.ring)
        self.headline = label("", "hero", justify=Gtk.Justification.CENTER)
        self.detail = label("", "dim-label", justify=Gtk.Justification.CENTER)
        top.append(self.headline)
        top.append(self.detail)
        self.all_on = pill("Block all AI again", lambda: self._run("on"), "suggested-action")
        self.all_on.set_halign(Gtk.Align.CENTER)
        self.all_on.set_margin_top(14)
        top.append(self.all_on)
        box.append(top)

        group = Adw.PreferencesGroup(title="What is blocked")
        self.rows = {}
        for c in self.categories:
            row = Adw.SwitchRow(title=c["title"], subtitle=c["about"], use_markup=False)
            row.connect("notify::active", self._switched, c)
            group.add(row)
            self.rows[c["id"]] = row
        box.append(group)

        self.breaks = Adw.PreferencesGroup(title="Take a break from Focus",
                                           description="Everything opens for a while, then closes by itself.")
        for text, duration in (("15 minutes", "15m"), ("1 hour", "1h")):
            row = Adw.ActionRow(title=text, activatable=True)
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda _r, t=text, d=duration: self._ask(
                f"Open everything for {t}?", "Everything opens", ["--for", d]))
            self.breaks.add(row)
        box.append(self.breaks)

        self.history = Adw.PreferencesGroup(title="When you turned it off")
        self.history_rows = []
        box.append(self.history)
        return box

    def refresh(self):
        enabled = read_enabled(self.categories)
        self.syncing = True
        for name, row in self.rows.items():
            row.set_active(name in enabled)
        self.syncing = False
        everything = len(enabled) == len(self.categories)
        count = sum(c["count"] for c in self.categories if c["id"] in enabled)
        self.headline.set_label("AI is blocked" if everything else "Partly open" if enabled else "Focus is off")
        self._tick()
        if enabled:
            self.detail.set_label(f"{count} services are kept out, so the work stays yours.")
        self.all_on.set_visible(not everything)
        self.breaks.set_visible(bool(enabled))
        self._fill_history()

    def _tick(self):
        """The ring is closed while everything is blocked. During a break it shows the time that is left."""
        enabled = read_enabled(self.categories)
        times = read_break() if PENDING.exists() and not enabled else None
        if times:
            start, end = times
            self.ring.area.add_css_class("open")
            self.ring.set(max(0, end - time.time()) / (end - start))
            self.headline.set_label("Taking a break")
            self.detail.set_label(f"Everything is blocked again at {time.strftime('%H:%M', time.localtime(end))}.")
        else:
            self.ring.area.remove_css_class("open")
            self.ring.set(len(enabled) / max(1, len(self.categories)))
            if not enabled:
                self.detail.set_label("Nothing is blocked right now.")
        return GLib.SOURCE_CONTINUE

    def _fill_history(self):
        for row in self.history_rows:
            self.history.remove(row)
        try:
            lines = LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-5:]
        except OSError:
            lines = []
        names = {c["id"]: c["title"] for c in self.categories}
        self.history_rows = []
        for line in reversed(lines):
            when, what, reason = (line.split("\t", 2) + ["", ""])[:3]
            what = ", ".join(names.get(w, w) for w in what.split()) if what.split()[:1] != ["all"] else \
                what.replace("all", "Everything", 1)
            row = Adw.ActionRow(title=reason, subtitle=f"{when}, {what}", use_markup=False)
            self.history.add(row)
            self.history_rows.append(row)
        self.history.set_visible(bool(lines))

    def _switched(self, row, _property, category):
        # Setting the switch back below also ends up here, so only act on a real difference.
        if self.syncing or row.get_active() == (category["id"] in read_enabled(self.categories)):
            return
        if row.get_active():
            self._run("on", category["id"])
        else:
            title = category["title"]
            self._ask(f"Open {in_a_sentence(title)}?", f"{title} open{'s' if title == 'AI search' else ''}", [category["id"]])
        GLib.idle_add(self.refresh)     # the switch follows the real state, not the click

    # ---------- Turning something off ----------

    def _ask(self, title, what_opens, arguments):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.append(label(title, "hero", xalign=0))
        box.append(label("What are you stuck on, and what have you tried so far?", xalign=0))
        view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False, top_margin=12, bottom_margin=12,
                            left_margin=14, right_margin=14)
        view.update_property([Gtk.AccessibleProperty.LABEL], ["Your reason"])
        box.append(Gtk.Frame(child=Gtk.ScrolledWindow(child=view, min_content_height=150), css_classes=["card"],
                             overflow=Gtk.Overflow.HIDDEN, margin_top=8))
        box.append(label("It's kept on this computer, for you to look back on.", "dim-label", "caption", xalign=0))
        buffer = view.get_buffer()
        go = pill("Continue", lambda: self._wait(what_opens, arguments, " ".join(buffer.props.text.split())),
                  "suggested-action")
        go.set_sensitive(False)
        buffer.connect("changed", lambda b: go.set_sensitive(bool(b.props.text.strip())))
        self.nav.push(self._page("Why?", box, pill("I'm Stuck", self._open_stuck), go))
        view.grab_focus()

    def _open_stuck(self):
        Gio.Subprocess.new(["/usr/bin/periphery-stuck"], Gio.SubprocessFlags.NONE)
        self.close()

    def _wait(self, what_opens, arguments, reason):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, valign=Gtk.Align.CENTER)
        self.what_opens = what_opens
        self.seconds = Gtk.Label(css_classes=["seconds"])
        self.minute = Ring(self.seconds, size=210)
        self.minute.area.add_css_class("open")
        self.minute.set_margin_bottom(20)
        self.countdown = label("", "hero", justify=Gtk.Justification.CENTER)
        box.append(self.minute)
        box.append(self.countdown)
        box.append(label(f"Your reason: “{reason}”", "dim-label", justify=Gtk.Justification.CENTER, lines=3,
                         ellipsize=Pango.EllipsizeMode.END))
        self.waiting_page = self._page("One minute", box, pill("Keep blocking", self._cancel, "suggested-action"),
                                       can_pop=False)
        self._show_left(WAIT)
        self._run("off", *arguments, "--reason", reason, "--from-app")

    def _show_left(self, left):
        self.seconds.set_label(str(left))
        self.countdown.set_label(f"{self.what_opens} in {left} second{'' if left == 1 else 's'}")

    def _cancel(self):
        if self.process:
            # Closing our end tells the command to stop; it changes nothing before the minute is up.
            self.process.get_stdin_pipe().close(None)

    # ---------- Running the command ----------

    def _run(self, *arguments):
        if self.process:
            return
        try:
            self.process = Gio.Subprocess.new(
                ["pkexec", TOOL, *arguments], Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE)
        except GLib.Error as e:
            self.toasts.add_toast(Adw.Toast(title=e.message))
            return
        self.output = Gio.DataInputStream.new(self.process.get_stdout_pipe())
        self._read_next()

    def _read_next(self):
        self.output.read_line_async(GLib.PRIORITY_DEFAULT, None, self._got_line)

    def _got_line(self, stream, result):
        line, _length = stream.read_line_finish_utf8(result)
        if line is None:
            self.process.wait_async(None, self._ended)
            return
        if line.startswith("left "):
            # The password was accepted and the minute has started.
            if self.nav.get_visible_page() is not self.waiting_page:
                self.nav.push(self.waiting_page)
            left = int(line.split()[1])
            self._show_left(left)
            self.minute.set(1 - (left - 1) / WAIT, steady=True)
        self._read_next()

    def _ended(self, process, result):
        process.wait_finish(result)
        code = process.get_exit_status()
        self.process = None
        self.refresh()
        if code == 3:
            self.toasts.add_toast(Adw.Toast(title="Focus stays on. Good call."))
        elif code in (126, 127):
            self.toasts.add_toast(Adw.Toast(title="Nothing changed: the password is needed for that."))
            return
        elif code != 0:
            self.toasts.add_toast(Adw.Toast(title="That didn't work. Try it in a terminal: periphery-focus status"))
        else:
            self.toasts.add_toast(Adw.Toast(title="Done. Restart your browser to see the change."))
        self.nav.pop_to_page(self.nav.get_navigation_stack().get_item(0))

    def _closing(self, _window):
        self._cancel()
        GLib.source_remove(self.clock)
        return False


def activate(app):
    if window := app.get_active_window():
        window.present()
        return
    css = Gtk.CssProvider()
    css.load_from_string(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    FocusWindow(application=app).present()


def main():
    app = Adw.Application(application_id="org.periphery.Focus", flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
    app.connect("activate", activate)
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
