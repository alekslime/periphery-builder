#!/usr/bin/env python3
"""
Periphery Welcome: the first thing a student sees.

Live USB: try it or install it. Installed: pick what you study, get the
tools for it. Fields and tools are data, in tools.json. The installing is
done by /usr/libexec/periphery-install, which asks for the password once.
"""
import json
import subprocess
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

sys.path.append(str(Path(__file__).resolve().parent.parent / "periphery-common"))
from ring import Ring  # noqa: E402

TOOLS_JSON = Path(__file__).resolve().parent / "tools.json"
MARKER = Path(GLib.get_user_config_dir()) / "periphery-welcome-shown"
INSTALLER = "/usr/libexec/periphery-install"
CSS = """
.hero { font-size: 30px; font-weight: 800; letter-spacing: -0.5px; }
.lead { font-size: 16px; }
.ring { color: var(--accent-bg-color); }
.percent { font-size: 40px; font-weight: 800; font-feature-settings: "tnum"; }
.field { padding: 16px; border-radius: 14px; transition: background-color 200ms ease, box-shadow 200ms ease; }
.field image { color: var(--accent-color); }
.field:checked { background: color-mix(in srgb, var(--accent-bg-color) 12%, var(--card-bg-color)); box-shadow: inset 0 0 0 2px var(--accent-bg-color); }
.log { padding: 12px; font-size: 12px; }
"""


def is_live():
    """True on the live USB, where casper boots from a read-only image."""
    return Path("/run/casper").exists() or Path("/cdrom/casper").exists()


def load(path=TOOLS_JSON):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sections(data, chosen):
    """[(title, [(tool id, selected at first)])] for the chosen fields, each tool once."""
    seen, result = set(), []
    fields = [f for f in data["fields"] if f["id"] in chosen]
    starters = {t for f in fields for t in f["tools"]} | set(data["everyone"])
    groups = [(f["name"], f["tools"] + f["extra"]) for f in fields]
    groups.append(("For every student", data["everyone"]))
    for title, ids in groups:
        fresh = [t for t in ids if t not in seen]
        seen.update(fresh)
        # Links open a website, so they are never on by default.
        if fresh:
            result.append((title, [(t, t in starters and "url" not in data["tools"][t]) for t in fresh]))
    return result


def installed_packages():
    try:
        out = subprocess.run(["dpkg-query", "-W", "-f", "${db:Status-Status} ${Package}\n"],
                             capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return set()
    return {line.split()[1] for line in out.splitlines() if line.startswith("installed ")}


def is_installed(tool, packages):
    if "url" in tool:
        return False
    return (all(p in packages for p in tool.get("apt", []))
            and ("snap" not in tool or Path("/snap", tool["snap"]).exists()))


def label(text, *css, **props):
    return Gtk.Label(label=text, wrap=True, css_classes=list(css), **props)


def pill(text, slot, *css):
    b = Gtk.Button(label=text, css_classes=["pill", *css])
    b.connect("clicked", lambda _b: slot())
    return b


class WelcomeWindow(Adw.ApplicationWindow):
    def __init__(self, live=False, **kwargs):
        super().__init__(title="Welcome to Periphery", default_width=860, default_height=720, **kwargs)
        self.data = load()
        self.chosen = []
        self.switches = {}
        self.running = False
        self.failed = []
        self.nav = Adw.NavigationView()
        self.toasts = Adw.ToastOverlay(child=self.nav)
        self.set_content(self.toasts)
        self.nav.add(self._live_page() if live else self._hello_page())
        self.connect("close-request", self._closing)

    def _page(self, title, content, bottom=None, width=760):
        view = Adw.ToolbarView(content=Gtk.ScrolledWindow(
            child=Adw.Clamp(child=content, maximum_size=width, margin_start=24, margin_end=24, margin_bottom=24),
            hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True))
        view.add_top_bar(Adw.HeaderBar(show_title=False))
        if bottom:
            box = Gtk.CenterBox(margin_top=12, margin_bottom=16, margin_start=24, margin_end=24)
            box.set_start_widget(bottom[0])
            box.set_end_widget(bottom[1])
            view.add_bottom_bar(box)
        return Adw.NavigationPage(title=title, child=view)

    def _hero(self, title, text, *buttons):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, valign=Gtk.Align.CENTER, vexpand=True)
        ring = Ring(Gtk.Image(icon_name="periphery-logo", pixel_size=96), size=216)
        ring.set_margin_bottom(14)
        ring.connect("map", lambda r: r.set(1))      # the circle closes as the page opens
        box.append(ring)
        box.append(label(title, "hero", justify=Gtk.Justification.CENTER))
        box.append(label(text, "lead", "dim-label", justify=Gtk.Justification.CENTER, max_width_chars=52))
        row = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER, margin_top=22)
        for b in buttons:
            row.append(b)
        box.append(row)
        return box

    # ---------- First page ----------

    def _live_page(self):
        return self._page("Welcome", self._hero(
            "Welcome to Periphery",
            "Look around first if you like. Nothing on this computer changes until you install.",
            pill("Look around", self.close), pill("Install Periphery", self._open_installer, "suggested-action")))

    def _open_installer(self):
        subprocess.Popen(["/usr/bin/periphery-installer"], start_new_session=True)
        self.close()

    def _hello_page(self):
        return self._page("Welcome", self._hero(
            "Welcome to Periphery",
            "This is a place to learn things properly. AI is blocked from the start, so the "
            "answers you find will be your own. First, let's get the tools you need.",
            pill("Not now", self.close), pill("Get started", self._show_fields, "suggested-action")))

    # ---------- Fields ----------

    def _show_fields(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.append(label("What do you study?", "title-1", margin_top=6))
        box.append(label("Pick one or more. You can come back and change this later.", "dim-label", margin_bottom=14))
        grid = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, min_children_per_line=2,
                           max_children_per_line=3, row_spacing=12, column_spacing=12)
        self.field_buttons = {}
        for field in self.data["fields"]:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            card.append(Gtk.Image(icon_name=field["icon"], pixel_size=26, halign=Gtk.Align.START, margin_bottom=6))
            card.append(label(field["name"], "heading", xalign=0, max_width_chars=18))
            card.append(label(field["desc"], "dim-label", "caption", xalign=0, max_width_chars=20))
            button = Gtk.ToggleButton(child=card, css_classes=["card", "field"])
            button.update_property([Gtk.AccessibleProperty.LABEL], [f"{field['name']}: {field['desc']}"])
            button.connect("toggled", self._field_toggled)
            self.field_buttons[field["id"]] = button
            child = Gtk.FlowBoxChild(child=button, focusable=False)
            grid.append(child)
        box.append(grid)
        self.field_count = Gtk.Label(css_classes=["dim-label"])
        self.fields_next = pill("Choose tools", self._show_tools, "suggested-action")
        self.fields_next.set_sensitive(False)
        self.nav.push(self._page("Your Field", box, (self.field_count, self.fields_next)))

    def _field_toggled(self, _button):
        self.chosen = [i for i, b in self.field_buttons.items() if b.get_active()]
        self.fields_next.set_sensitive(bool(self.chosen))
        n = len(self.chosen)
        self.field_count.set_label("" if not n else "1 field" if n == 1 else f"{n} fields")

    # ---------- Tools ----------

    def _show_tools(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        head = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        head.append(label("Your tools", "title-1", margin_top=6))
        head.append(label("The usual ones are already switched on.", "dim-label"))
        box.append(head)
        packages = installed_packages()
        self.switches = {}
        for title, tools in sections(self.data, self.chosen):
            group = Adw.PreferencesGroup(title=title)
            for tool_id, on in tools:
                tool = self.data["tools"][tool_id]
                row = Adw.SwitchRow(title=tool["name"], subtitle=tool["desc"], use_markup=False)
                if is_installed(tool, packages):
                    row.set_active(True)
                    row.set_sensitive(False)
                    row.set_subtitle("Already installed")
                else:
                    row.set_active(on)
                    row.connect("notify::active", lambda *_: self._count_tools())
                    self.switches[tool_id] = row
                group.add(row)
            box.append(group)
        self.tool_count = Gtk.Label(css_classes=["dim-label"])
        self.tools_next = pill("Install", self._start_install, "suggested-action")
        self._count_tools()
        self.nav.push(self._page("Your Tools", box, (self.tool_count, self.tools_next), width=640))

    def _wanted(self):
        return [i for i, row in self.switches.items() if row.get_active()]

    def _count_tools(self):
        n = len(self._wanted())
        self.tools_next.set_sensitive(n > 0)
        self.tool_count.set_label("Nothing selected" if not n else "1 tool" if n == 1 else f"{n} tools")

    # ---------- Installing ----------

    def _start_install(self, wanted=None):
        wanted = wanted or self._wanted()
        links = [i for i in wanted if "url" in self.data["tools"][i]]
        packages = [i for i in wanted if i not in links]
        if packages and not Gio.NetworkMonitor.get_default().get_network_available():
            self.toasts.add_toast(Adw.Toast(title="You're offline. Connect to the internet to install tools."))
            return
        for i in links:
            Gtk.UriLauncher(uri=self.data["tools"][i]["url"]).launch(self, None, None)
        if not packages:
            self._show_done([])
            return
        self._show_progress(packages)
        try:
            self.process = Gio.Subprocess.new(["pkexec", INSTALLER, *packages], Gio.SubprocessFlags.STDOUT_PIPE)
        except GLib.Error as e:
            self._installer_ended(e.message)
            return
        self.running = True
        self.output = Gio.DataInputStream.new(self.process.get_stdout_pipe())
        self._read_next()

    def _show_progress(self, packages):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        percent = Gtk.Label(label="0%", css_classes=["percent"])
        self.ring = Ring(percent, size=190, moved=lambda shown: percent.set_label(f"{round(shown * 100)}%"))
        self.ring.set_margin_bottom(12)
        box.append(self.ring)
        self.progress_title = label("Installing your tools", "title-1", justify=Gtk.Justification.CENTER)
        box.append(self.progress_title)
        self.progress_text = label("This can take a while. You can keep using the computer.", "dim-label",
                                   justify=Gtk.Justification.CENTER, margin_bottom=16)
        box.append(self.progress_text)
        listing = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        self.rows, self.states = {}, {}
        for i in packages:
            row = Adw.ActionRow(title=self.data["tools"][i]["name"], use_markup=False)
            row.state = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, valign=Gtk.Align.CENTER)
            row.state.add_named(Gtk.Label(label="Waiting", css_classes=["dim-label"]), "waiting")
            row.state.add_named(Adw.Spinner(), "installing")
            row.state.add_named(Gtk.Image(icon_name="object-select-symbolic", css_classes=["success"]), "done")
            row.state.add_named(Gtk.Image(icon_name="dialog-warning-symbolic", css_classes=["warning"]), "failed")
            row.add_suffix(row.state)
            listing.append(row)
            self.rows[i], self.states[i] = row, ("waiting", 0)
        box.append(listing)
        self.log = Gtk.TextView(editable=False, monospace=True, cursor_visible=False, css_classes=["log"],
                                wrap_mode=Gtk.WrapMode.WORD_CHAR)
        box.append(Gtk.Expander(label="Details", child=Gtk.Frame(
            child=Gtk.ScrolledWindow(child=self.log, min_content_height=220), margin_top=8)))
        self.retry = pill("Try again", lambda: self._start_install(self.failed))
        self.retry.set_visible(False)
        self.finish = pill("Continue", lambda: self._show_done(self.failed), "suggested-action")
        self.finish.set_sensitive(False)
        page = self._page("Installing", box, (self.retry, self.finish), width=640)
        page.set_can_pop(False)
        self.nav.push(page)

    def _read_next(self):
        self.output.read_line_async(GLib.PRIORITY_DEFAULT, None, self._got_line)

    def _got_line(self, stream, result):
        line, _length = stream.read_line_finish_utf8(result)
        if line is None:
            self.process.wait_async(None, lambda p, r: (p.wait_finish(r), self._installer_ended()))
            return
        try:
            message = json.loads(line)
        except ValueError:
            message = {"log": line}
        self._handle(message)
        self._read_next()

    def _handle(self, message):
        if "log" in message:
            buffer = self.log.get_buffer()
            buffer.insert(buffer.get_end_iter(), message["log"] + "\n")
            self.log.scroll_to_mark(buffer.create_mark(None, buffer.get_end_iter(), False), 0, False, 0, 0)
            return
        tool, state = message["tool"], message["state"]
        if tool not in self.rows:
            return
        self.states[tool] = (state, message.get("percent", 100))
        self.rows[tool].state.set_visible_child_name(state)
        if state == "installing":
            self.rows[tool].set_subtitle(f"{message['percent']}%" if message.get("percent") else "")
        else:
            self.rows[tool].set_subtitle(message.get("why", ""))
        self.ring.set(sum(100 if s in ("done", "failed") else p for s, p in self.states.values())
                      / (100 * len(self.states)))

    def _installer_ended(self, error=None):
        self.running = False
        self.failed = [i for i, (state, _p) in self.states.items() if state != "done"]
        code = None if error else self.process.get_exit_status()
        started = any(state != "waiting" for state, _p in self.states.values())
        if not started:
            # pkexec: 126 is a closed password window, 127 is a wrong password.
            self.progress_title.set_label("Nothing was installed")
            self.progress_text.set_label(error or ("The password wasn't accepted." if code in (126, 127)
                                                   else "The installer could not start. See Details."))
        elif self.failed:
            self.progress_title.set_label("Almost everything is ready")
            self.progress_text.set_label("Some tools could not be installed. Trying again often helps.")
        else:
            self.progress_title.set_label("Your tools are ready")
            self.progress_text.set_label("Everything was installed.")
        self.ring.set_visible(started)
        self.retry.set_visible(bool(self.failed))
        self.finish.set_sensitive(True)

    # ---------- Done ----------

    def _show_done(self, failed):
        box = self._hero("You're ready", "Three things that will help when it gets hard. And it will.")
        listing = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE, margin_top=10)
        for icon, title, text, app in (
                ("periphery-stuck", "I'm Stuck", "Hints, one at a time. Never the answer.", "periphery-stuck"),
                ("periphery-library", "Library", "Good books, courses and practice, all free.", "periphery-library"),
                ("periphery-focus", "Focus", "What keeps AI out. You decide, but not on impulse.", "periphery-focus app")):
            row = Adw.ActionRow(title=title, subtitle=text, activatable=True, use_markup=False)
            row.add_prefix(Gtk.Image(icon_name=icon, pixel_size=44, margin_top=8, margin_bottom=8))
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda _r, a=app: subprocess.Popen(a.split(), start_new_session=True))
            listing.append(row)
        box.append(listing)
        if any("groups" in self.data["tools"][i] for i in self.states_done()):
            box.append(label("Log out and back in once before using the new hardware and network tools.",
                             "dim-label", justify=Gtk.Justification.CENTER, margin_top=6))
        end = Gtk.Box(halign=Gtk.Align.CENTER, margin_top=14)
        end.append(pill("Start learning", self.close, "suggested-action"))
        box.append(end)
        page = self._page("Ready", box, width=560)
        page.set_can_pop(False)
        self.nav.push(page)

    def states_done(self):
        return [i for i, (state, _p) in getattr(self, "states", {}).items() if state == "done"]

    def _closing(self, _window):
        if self.running:
            dialog = Adw.AlertDialog(heading="Still installing",
                                     body="Your tools aren't ready yet. You can minimise this window and carry on.")
            dialog.add_response("ok", "OK")
            dialog.present(self)
            return True
        MARKER.parent.mkdir(parents=True, exist_ok=True)
        MARKER.write_text("shown\n")
        return False


def activate(app):
    if window := app.get_active_window():
        window.present()
        return
    css = Gtk.CssProvider()
    css.load_from_string(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    WelcomeWindow(live=is_live(), application=app).present()


def main():
    if "--autostart-check" in sys.argv:
        if MARKER.exists() and not is_live():
            return 0
        sys.argv.remove("--autostart-check")
    app = Adw.Application(application_id="org.periphery.Welcome", flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
    app.connect("activate", activate)
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
