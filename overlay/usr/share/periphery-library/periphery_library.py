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
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from covers import cover  # noqa: E402

LIBRARY = Path(__file__).resolve().parent / "library.json"
SHELF = Path(GLib.get_user_data_dir()) / "periphery-library" / "shelf.json"
KINDS = [("book", "Books"), ("course", "Courses"), ("practice", "Practice"), ("reference", "Look things up"),
         ("read", "Worth reading")]
OWN_PAGES = [("My shelf", "starred-symbolic"), ("All books", "accessories-dictionary-symbolic"),
             ("On this computer", "computer-symbolic")]
CSS = """
.cover { border-radius: 4px 7px 7px 4px; box-shadow: 0 1px 2px alpha(black, .25), 0 5px 14px alpha(black, .20); }
.cover box { padding: 13px 10px 10px 15px; color: white; }
.cover-title { font-size: 13px; font-weight: 800; }
.cover-author { font-size: 10px; font-weight: 500; }
.cover.large box { padding: 19px 15px 15px 22px; }
.large .cover-title { font-size: 19px; }
.large .cover-author { font-size: 13px; }
.book { padding: 0; background: none; box-shadow: none; transition: transform 260ms cubic-bezier(.3, 1.5, .5, 1); }
.book:hover, .book:focus-visible { transform: translateY(-5px) scale(1.03); }
.book:active { transform: scale(.98); }
"""


def load(path=LIBRARY):
    """[(subject name, icon, [item])], without offline documents that aren't installed."""
    subjects = []
    for number, s in enumerate(json.loads(Path(path).read_text(encoding="utf-8"))["subjects"]):
        items = [dict(zip(("kind", "title", "url", "about", "author"), i), subject=s["name"]) for i in s["items"]]
        # Neighbours on the shelf never look the same.
        for place, book in enumerate(i for i in items if i["kind"] == "book"):
            book["look"] = number * 3 + place
        items = [i for i in items if not i["url"].startswith("file://") or Path(i["url"][7:]).exists()]
        subjects.append((s["name"], s["icon"], items))
    return subjects


def search(subjects, text):
    """Items that contain every word of the text."""
    words = text.lower().split()
    return [i for _n, _i, items in subjects for i in items
            if all(w in f"{i['title']} {i.get('author', '')} {i['about']} {i['subject']}".lower() for w in words)]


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
        super().__init__(title="Library", default_width=1020, default_height=720, **kwargs)
        css = Gtk.CssProvider()
        css.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.subjects = load()
        self.shelf = Shelf()
        self.split = Adw.NavigationSplitView(min_sidebar_width=220, max_sidebar_width=240)
        self.toasts = Adw.ToastOverlay(child=self.split)
        self.set_content(self.toasts)
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 620sp"))
        narrow.add_setter(self.split, "collapsed", True)
        self.add_breakpoint(narrow)

        self.sidebar = Gtk.ListBox(css_classes=["navigation-sidebar"])
        for name, icon in OWN_PAGES + [(n, i) for n, i, _items in self.subjects]:
            row = Gtk.Box(spacing=12, margin_top=7, margin_bottom=7, margin_start=4)
            row.append(Gtk.Image(icon_name=icon))
            row.append(Gtk.Label(label=name, xalign=0))
            self.sidebar.append(row)
        self.sidebar.set_header_func(self._heading)
        self.sidebar.connect("row-selected", lambda _l, row: row and self._show_subject(row.get_index()))
        side = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=self.sidebar, hscrollbar_policy=Gtk.PolicyType.NEVER))
        side.add_top_bar(Adw.HeaderBar())
        self.split.set_sidebar(Adw.NavigationPage(title="Library", child=side))

        self.entry = Gtk.SearchEntry(placeholder_text="Search", width_request=200)
        self.entry.connect("search-changed", self._searched)
        header = Adw.HeaderBar(show_title=False)
        header.pack_end(self.entry)
        self.scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        view = Adw.ToolbarView(content=self.scroll)
        view.add_top_bar(header)
        self.page = Adw.NavigationPage(title="Library", child=view)
        self.split.set_content(self.page)
        self.sidebar.select_row(self.sidebar.get_row_at_index(len(OWN_PAGES) + 1))

    @staticmethod
    def _heading(row, _before):
        text = {0: "Library", len(OWN_PAGES): "Subjects"}.get(row.get_index())
        row.set_header(text and Gtk.Label(label=text, xalign=0, margin_start=12, margin_top=10, margin_bottom=4,
                                          css_classes=["caption-heading", "dim-label"]))

    def _show_subject(self, index):
        self.current = index
        if self.entry.get_text():
            self.entry.set_text("")
        everything = [i for _n, _i, items in self.subjects for i in items]
        if index == 0:
            self._show("My shelf", [i for i in everything if i["url"] in self.shelf.urls], by_subject=True,
                       empty=("starred-symbolic", "Nothing here yet", "Star something and it will wait for you here."))
        elif index == 1:
            self._show("All books", [i for i in everything if i["kind"] == "book"], by_subject=True)
        elif index == 2:
            self._show("On this computer", [i for i in everything if i["url"].startswith("file://")], by_subject=True,
                       empty=("computer-symbolic", "Nothing installed", "The Python and C manuals are missing."))
        else:
            name, _icon, items = self.subjects[index - len(OWN_PAGES)]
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
                      margin_start=36, margin_end=36)
        box.append(Gtk.Label(label=title, xalign=0, css_classes=["title-1"]))
        if by_subject:
            groups = [(s, [i for i in items if i["subject"] == s]) for s, _i, _items in self.subjects]
        else:
            groups = [(text, [i for i in items if i["kind"] == kind]) for kind, text in KINDS]
        for name, members in groups:
            books = [i for i in members if i["kind"] == "book"]
            others = [i for i in members if i["kind"] != "book"]
            if books:
                box.append(Gtk.Label(label=name, xalign=0, css_classes=["heading"]))
                shelf = Adw.WrapBox(child_spacing=18, line_spacing=22, margin_bottom=6)
                for item in books:
                    shelf.append(self._book(item))
                box.append(shelf)
            if others:
                group = Adw.PreferencesGroup(title="" if books else name)
                for item in others:
                    group.add(self._row(item))
                box.append(group)
        self.scroll.set_child(Adw.Clamp(child=box, maximum_size=780, tightening_threshold=780))
        self.scroll.get_vadjustment().set_value(0)

    def _book(self, item):
        button = Gtk.Button(child=cover(item), css_classes=["flat", "book"], tooltip_text=item["about"])
        button.update_property([Gtk.AccessibleProperty.LABEL], [f"{item['title']}, {item['author']}"])
        button.connect("clicked", lambda _b: self._show_book(item))
        return button

    def _show_book(self, item):
        """One book up close: what it is, and the two things to do with it."""
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, valign=Gtk.Align.CENTER, hexpand=True)
        for words, styles in ((item["title"], ["title-2"]), (item["author"], ["dim-label"]), (item["about"], [])):
            text.append(Gtk.Label(label=words, xalign=0, wrap=True, css_classes=styles))
        read = Gtk.Button(label="Read", css_classes=["suggested-action", "pill"])
        read.connect("clicked", lambda _b: self._open(item["url"]))
        actions = Gtk.Box(spacing=10, margin_top=16)
        actions.append(read)
        actions.append(self._star(item["url"]))
        text.append(actions)
        content = Gtk.Box(spacing=28, margin_start=32, margin_end=32, margin_top=4, margin_bottom=32)
        content.append(cover(item, large=True))
        content.append(text)
        view = Adw.ToolbarView(content=content)
        view.add_top_bar(Adw.HeaderBar(show_title=False))
        dialog = Adw.Dialog(title=item["title"], child=view, content_width=560, default_widget=read)
        # The shelf may have changed while the book was open.
        dialog.connect("closed", lambda _d: self.current == 0 and not self.entry.get_text() and self._show_subject(0))
        dialog.present(self)

    def _row(self, item):
        row = Adw.ActionRow(title=item["title"], subtitle=item["about"], activatable=True, use_markup=False)
        if item["url"].startswith("file://"):
            row.add_suffix(Gtk.Label(label="Offline", css_classes=["dim-label", "caption"]))
        row.add_suffix(self._star(item["url"]))
        row.connect("activated", lambda _r: self._open(item["url"]))
        return row

    def _star(self, url):
        star = Gtk.ToggleButton(active=url in self.shelf.urls, valign=Gtk.Align.CENTER,
                                css_classes=["flat", "circular"], tooltip_text="Keep on my shelf")
        star.set_icon_name("starred-symbolic" if star.get_active() else "non-starred-symbolic")
        star.connect("toggled", self._starred, url)
        return star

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
