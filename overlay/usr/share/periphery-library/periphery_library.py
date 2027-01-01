#!/usr/bin/env python3
"""
Periphery Library: free books, courses, practice and references by subject.

The content is data, in library.json. What the student stars is kept in
~/.local/share/periphery-library/shelf.json.
"""
import json
import os
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

LIBRARY = Path(__file__).resolve().parent / "library.json"
SHELF = Path(GLib.get_user_data_dir()) / "periphery-library" / "shelf.json"
KINDS = [("course", "Courses"), ("book", "Books"), ("practice", "Practice"), ("reference", "Look things up"),
         ("read", "Worth reading")]


def load(path=LIBRARY):
    """[(subject name, icon, [item])], without offline documents that aren't installed."""
    subjects = []
    for s in json.loads(Path(path).read_text(encoding="utf-8"))["subjects"]:
        items = [dict(zip(("kind", "title", "url", "about"), i), subject=s["name"]) for i in s["items"]]
        items = [i for i in items if not i["url"].startswith("file://") or Path(i["url"][7:]).exists()]
        subjects.append((s["name"], s["icon"], items))
    return subjects


def search(subjects, text):
    """Items that contain every word of the text."""
    words = text.lower().split()
    return [i for _n, _i, items in subjects for i in items
            if all(w in f"{i['title']} {i['about']} {i['subject']}".lower() for w in words)]


class Shelf:
    """The links a student starred."""

    def __init__(self, path=SHELF):
        self.path = Path(path)
        try:
            self.urls = list(json.loads(self.path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            self.urls = []

    def toggle(self, url):
        if url in self.urls:
            self.urls.remove(url)
        else:
            self.urls.append(url)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.urls, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)


class LibraryWindow(Adw.ApplicationWindow):
    def __init__(self, **kwargs):
        super().__init__(title="Library", default_width=980, default_height=700, **kwargs)
        self.subjects = load()
        self.shelf = Shelf()
        self.split = Adw.NavigationSplitView(min_sidebar_width=230, max_sidebar_width=270)
        self.toasts = Adw.ToastOverlay(child=self.split)
        self.set_content(self.toasts)
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 620sp"))
        narrow.add_setter(self.split, "collapsed", True)
        self.add_breakpoint(narrow)

        self.sidebar = Gtk.ListBox(css_classes=["navigation-sidebar"])
        for name, icon in [("My shelf", "starred-symbolic")] + [(n, i) for n, i, _items in self.subjects]:
            row = Gtk.Box(spacing=12, margin_top=9, margin_bottom=9, margin_start=4)
            row.append(Gtk.Image(icon_name=icon))
            row.append(Gtk.Label(label=name, xalign=0))
            self.sidebar.append(row)
        self.sidebar.connect("row-selected", lambda _l, row: row and self._show_subject(row.get_index()))
        side = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=self.sidebar, hscrollbar_policy=Gtk.PolicyType.NEVER))
        side.add_top_bar(Adw.HeaderBar())
        self.split.set_sidebar(Adw.NavigationPage(title="Library", child=side))

        self.entry = Gtk.SearchEntry(placeholder_text="Search everything", hexpand=True)
        self.entry.connect("search-changed", self._searched)
        header = Adw.HeaderBar(title_widget=Adw.Clamp(child=self.entry, maximum_size=380))
        self.scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        view = Adw.ToolbarView(content=self.scroll)
        view.add_top_bar(header)
        self.page = Adw.NavigationPage(title="Library", child=view)
        self.split.set_content(self.page)
        self.sidebar.select_row(self.sidebar.get_row_at_index(1))

    def _show_subject(self, index):
        self.current = index
        if self.entry.get_text():
            self.entry.set_text("")
        if index == 0:
            by_url = {i["url"]: i for _n, _i, items in self.subjects for i in items}
            self._show("My shelf", [by_url[u] for u in self.shelf.urls if u in by_url], by_subject=True,
                       empty=("starred-symbolic", "Nothing here yet", "Star something and it will wait for you here."))
        else:
            name, _icon, items = self.subjects[index - 1]
            self._show(name, items)
        self.split.set_show_content(True)

    def _searched(self, entry):
        text = entry.get_text().strip()
        if text:
            self.sidebar.unselect_all()
            self._show("Results", search(self.subjects, text), by_subject=True,
                       empty=("system-search-symbolic", "Nothing found", "Try one word, or look through the subjects."))
        elif not self.sidebar.get_selected_row():
            self.sidebar.select_row(self.sidebar.get_row_at_index(self.current))

    def _show(self, title, items, by_subject=False, empty=None):
        self.page.set_title(title)
        if not items:
            icon, heading, text = empty
            self.scroll.set_child(Adw.StatusPage(icon_name=icon, title=heading, description=text))
            return
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22, margin_top=14, margin_bottom=28,
                      margin_start=18, margin_end=18)
        box.append(Gtk.Label(label=title, xalign=0, css_classes=["title-1"]))
        if by_subject:
            groups = [(s, [i for i in items if i["subject"] == s]) for s, _i, _items in self.subjects]
        else:
            groups = [(text, [i for i in items if i["kind"] == kind]) for kind, text in KINDS]
        for name, members in groups:
            if members:
                group = Adw.PreferencesGroup(title=name)
                for item in members:
                    group.add(self._row(item))
                box.append(group)
        self.scroll.set_child(Adw.Clamp(child=box, maximum_size=640))

    def _row(self, item):
        row = Adw.ActionRow(title=item["title"], subtitle=item["about"], activatable=True, use_markup=False)
        if item["url"].startswith("file://"):
            row.add_suffix(Gtk.Label(label="Offline", css_classes=["dim-label", "caption"]))
        star = Gtk.ToggleButton(active=item["url"] in self.shelf.urls, valign=Gtk.Align.CENTER,
                                css_classes=["flat", "circular"], tooltip_text="Keep on my shelf")
        star.set_icon_name("starred-symbolic" if star.get_active() else "non-starred-symbolic")
        star.connect("toggled", self._starred, item["url"])
        row.add_suffix(star)
        row.connect("activated", lambda _r: self._open(item["url"]))
        return row

    def _starred(self, star, url):
        star.set_icon_name("starred-symbolic" if star.get_active() else "non-starred-symbolic")
        try:
            self.shelf.toggle(url)
        except OSError as e:
            self.toasts.add_toast(Adw.Toast(title=f"Could not save your shelf: {e.strerror}"))

    def _open(self, url):
        def done(launcher, result):
            try:
                launcher.launch_finish(result)
            except GLib.Error:
                self.toasts.add_toast(Adw.Toast(title="Could not open a browser"))
        Gtk.UriLauncher(uri=url).launch(self, None, done)


def activate(app):
    window = app.get_active_window() or LibraryWindow(application=app)
    window.present()


def main():
    app = Adw.Application(application_id="org.periphery.Library", flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
    app.connect("activate", activate)
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
