#!/usr/bin/env python3
"""
Periphery Stuck — what to open when you're stuck. Offline, no AI.

Describe the problem, get hints one at a time (never the answer), find
something to read, and write down what solved it. Subjects are data files
in subjects/*.json; see STUCK.md.
"""
import shutil
import subprocess
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, Gtk  # noqa: E402

from stuck_core import Notebook, load_subjects, suggest_topic  # noqa: E402

QUESTIONS = [
    ("goal", "What are you trying to do?"),
    ("expected", "What did you expect to happen?"),
    ("happened", "What happened instead? Paste the exact error if there is one."),
    ("tried", "What have you tried so far?"),
]
# How to run a command in a terminal, first match wins.
TERMINALS = [("ptyxis", "--new-window", "--"), ("gnome-terminal", "--"), ("konsole", "-e"), ("x-terminal-emulator", "-e")]


def label(text, *css):
    return Gtk.Label(label=text, wrap=True, xalign=0, css_classes=list(css))


def button(text, slot, *css):
    b = Gtk.Button(label=text, css_classes=["pill", *css])
    b.connect("clicked", lambda _b: slot())
    return b


def buttons(*items):
    box = Gtk.Box(spacing=12, halign=Gtk.Align.END, margin_top=12)
    for b in items:
        box.append(b)
    return box


class TextBox(Gtk.Frame):
    """A multi-line text field that Tab can leave."""

    def __init__(self, height, on_change, name):
        super().__init__(css_classes=["card"], overflow=Gtk.Overflow.HIDDEN)
        self.view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False, top_margin=10,
                                 bottom_margin=10, left_margin=12, right_margin=12)
        self.view.update_property([Gtk.AccessibleProperty.LABEL], [name])
        self.view.get_buffer().connect("changed", lambda _b: on_change())
        self.set_child(Gtk.ScrolledWindow(child=self.view, min_content_height=height, vexpand=True,
                                          hscrollbar_policy=Gtk.PolicyType.NEVER))

    @property
    def text(self):
        return self.view.get_buffer().props.text.strip()

    @text.setter
    def text(self, value):
        self.view.get_buffer().set_text(value)


class StuckWindow(Adw.ApplicationWindow):
    def __init__(self, notebook=None, **kwargs):
        super().__init__(title="I'm Stuck", default_width=680, default_height=760, **kwargs)
        self.subjects = load_subjects()
        self.notebook = notebook or Notebook()
        self.entry = {}
        self.topic_chosen = False
        self.filling = False        # True while code, not the student, changes the form

        self.nav = Adw.NavigationView()
        self.set_content(self.nav)
        notebook_btn = button("Notebook", self.show_notebook)
        notebook_btn.remove_css_class("pill")
        self.describe_page = self._page("I'm Stuck", self._build_describe(), notebook_btn)
        self.hints_page = self._page("Hints", self._build_hints())
        self.solved_page = self._page("What was it?", self._build_solved())
        self.notebook_page = self._page("Notebook", self._build_notebook())
        self.nav.add(self.describe_page)
        self.start_new()

    @staticmethod
    def _page(title, content, end=None):
        header = Adw.HeaderBar()
        if end:
            header.pack_end(end)
        content.set_margin_top(18)
        content.set_margin_bottom(24)
        content.set_margin_start(18)
        content.set_margin_end(18)
        view = Adw.ToolbarView(content=Gtk.ScrolledWindow(
            child=Adw.Clamp(child=content, maximum_size=620), hscrollbar_policy=Gtk.PolicyType.NEVER))
        view.add_top_bar(header)
        return Adw.NavigationPage(title=title, child=view)

    def _show(self, page):
        if self.nav.get_visible_page() is not page:
            self.nav.push(page)

    # ---------- Describe ----------

    def _build_describe(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.append(label("Describe it first", "title-2"))
        box.append(label("Writing the problem down often solves it. Be exact.", "dim-label"))
        self.fields = {}
        for key, question in QUESTIONS:
            question_label = label(question, "heading")
            question_label.set_margin_top(8)
            box.append(question_label)
            self.fields[key] = TextBox(62, self._description_changed, question)
            box.append(self.fields[key])

        self.subject_row = Adw.ComboRow(title="Subject", model=Gtk.StringList.new([s["name"] for s in self.subjects]))
        self.topic_row = Adw.ComboRow(title="Closest topic")
        self.subject_row.connect("notify::selected", lambda *_: self._fill_topics())
        self.topic_row.connect("notify::selected", self._topic_picked)
        group = Adw.PreferencesGroup(margin_top=12)
        group.add(self.subject_row)
        group.add(self.topic_row)
        box.append(group)
        self._fill_topics()

        self.hints_btn = button("Get a Hint", self.show_hints, "suggested-action")
        box.append(buttons(button("I Figured It Out", self.show_solved), self.hints_btn))
        return box

    @property
    def subject(self):
        return self.subjects[self.subject_row.get_selected()]

    @property
    def topic(self):
        return self.subject["topics"][self.topic_row.get_selected()]

    def _fill_topics(self):
        was, self.filling = self.filling, True
        self.topic_row.set_model(Gtk.StringList.new([t["name"] for t in self.subject["topics"]]))
        self.filling = was
        self.topic_chosen = False

    def _topic_picked(self, *_):
        if not self.filling:
            self.topic_chosen = True

    def _select_topic(self, topic):
        was, self.filling = self.filling, True
        self.topic_row.set_selected(self.subject["topics"].index(topic))
        self.filling = was

    def _description_changed(self):
        if self.filling:
            return
        text = {k: f.text for k, f in self.fields.items()}
        # Everything except "expected" is needed: no hints for an empty page.
        self.hints_btn.set_sensitive(all(text[k] for k in ("goal", "happened", "tried")))
        if not self.topic_chosen:
            topic = suggest_topic(self.subject, text["happened"]) or suggest_topic(self.subject, text["goal"])
            if topic:
                self._select_topic(topic)

    def _update_entry(self):
        self.entry.update({k: f.text for k, f in self.fields.items()})
        self.entry["subject"] = self.subject["name"]
        self.entry["topic"] = self.topic["name"]

    def start_new(self):
        self._load({"solved": False, "learned": ""})

    def _load(self, entry):
        self.entry = entry
        self.filling = True
        for key, field in self.fields.items():
            field.text = entry.get(key, "")
        names = [s["name"] for s in self.subjects]
        if entry.get("subject") in names:
            self.subject_row.set_selected(names.index(entry["subject"]))
        saved = [t for t in self.subject["topics"] if t["name"] == entry.get("topic")]
        if saved:
            self._select_topic(saved[0])
        self.learned.text = entry.get("learned", "")
        self.filling = False
        self.topic_chosen = bool(saved)
        self._description_changed()
        self.nav.pop_to_page(self.describe_page)

    # ---------- Hints ----------

    def _build_hints(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.hints_title = label("", "title-2")
        box.append(self.hints_title)
        box.append(label("Try each hint before you ask for the next.", "dim-label"))
        self.hints_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.append(self.hints_box)
        self.last_hint = label("That was the last hint. Take a break, then show your description to a classmate "
                               "or teacher. You already wrote a good question.")
        box.append(self.last_hint)
        self.next_btn = button("I Tried It, Next Hint", self._next_hint)
        box.append(buttons(button("Save for Later", self._save_open), self.next_btn,
                           button("I Figured It Out", self.show_solved, "suggested-action")))
        box.append(label("Read about it", "heading"))
        self.reading = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        self.reading.connect("row-activated", lambda _l, row: row.open())
        box.append(self.reading)
        return box

    def show_hints(self):
        self._update_entry()
        self.hints_title.set_label(self.topic["name"])
        self.hints = self.topic["hints"]
        self.hints_shown = 0
        while child := self.hints_box.get_first_child():
            self.hints_box.remove(child)
        self.reading.remove_all()
        for item in self.topic["read"]:
            kind = "Offline" if "man" in item else "Web" if "url" in item else "Book"
            row = Adw.ActionRow(title=item["title"], use_markup=False, activatable=kind != "Book")
            row.open = lambda i=item: self._open_reading(i)
            row.add_suffix(label(kind, "dim-label"))
            self.reading.append(row)
        self._next_hint()
        self._show(self.hints_page)

    def _next_hint(self):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, css_classes=["card", "hint"])
        card.append(label(f"Hint {self.hints_shown + 1} of {len(self.hints)}", "caption-heading", "accent"))
        card.append(label(self.hints[self.hints_shown]))
        self.hints_box.append(card)
        self.hints_shown += 1
        done = self.hints_shown == len(self.hints)
        self.next_btn.set_sensitive(not done)
        self.last_hint.set_visible(done)

    def _open_reading(self, item):
        if "url" in item:
            Gtk.UriLauncher(uri=item["url"]).launch(self, None, None)
            return
        # Keep the window open if the page isn't installed, so the message can be read.
        command = ["sh", "-c", 'man "$@" || read -r _', "man", *item["man"].split()]
        for terminal, *args in TERMINALS:
            if shutil.which(terminal):
                subprocess.Popen([terminal, *args, *command], start_new_session=True)
                return
        self._alert("No terminal found", f"Run this in a terminal: man {item['man']}")

    def _alert(self, heading, body):
        dialog = Adw.AlertDialog(heading=heading, body=body)
        dialog.add_response("ok", "OK")
        dialog.present(self)

    def _save_open(self):
        self._save()
        self.show_notebook()

    # ---------- Solved ----------

    def _build_solved(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.append(label("Explain it in your own words", "title-2"))
        box.append(label("Write for yourself in three months. What was wrong, why, and how will you "
                         "spot it next time?", "dim-label"))
        self.learned = TextBox(260, self._learned_changed, "What was it?")
        box.append(self.learned)
        self.save_btn = button("Save to Notebook", self._save_solved, "suggested-action")
        self.save_btn.set_sensitive(False)
        box.append(buttons(self.save_btn))
        return box

    def _learned_changed(self):
        self.save_btn.set_sensitive(bool(self.learned.text))

    def show_solved(self):
        self._update_entry()
        self._show(self.solved_page)

    def _save_solved(self):
        self.entry["learned"] = self.learned.text
        self.entry["solved"] = True
        self._save()
        self.show_notebook()

    def _save(self):
        try:
            self.notebook.save(self.entry)
        except OSError as e:
            self._alert("Not saved", f"Could not write your notebook: {e}")

    # ---------- Notebook ----------

    def _build_notebook(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.search = Gtk.SearchEntry(placeholder_text="Search what you've solved before")
        self.search.connect("changed", lambda _e: self._fill_notebook())
        box.append(self.search)
        self.entry_list = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        self.empty = label("", "dim-label")
        box.append(self.empty)
        box.append(self.entry_list)
        box.append(buttons(button("I'm Stuck on Something New", self.start_new, "suggested-action")))
        return box

    def show_notebook(self):
        self._fill_notebook()
        self._show(self.notebook_page)

    def _fill_notebook(self):
        self.entry_list.remove_all()
        self.shown = self.notebook.search(self.search.get_text())
        for entry in self.shown:
            first_line = (entry["goal"] or entry["learned"] or "Untitled").splitlines()[0]
            state = "solved" if entry["solved"] else "still open"
            row = Adw.ExpanderRow(title=first_line, use_markup=False,
                                  subtitle=f"{entry['topic']}, {state}, {entry['updated']}")
            details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, css_classes=["hint"])
            for question, answer in [("What it was", entry["learned"])] + [(q, entry.get(k, "")) for k, q in QUESTIONS]:
                if answer:
                    details.append(label(question, "caption-heading", "accent"))
                    details.append(label(answer))
            details.append(buttons(button("Open", lambda e=entry: self._load(e))))
            row.add_row(details)
            self.entry_list.append(row)
        self.entry_list.set_visible(bool(self.shown))
        self.empty.set_visible(not self.shown)
        self.empty.set_label("No matches." if self.notebook.entries else "Nothing here yet.")


def activate(app):
    if window := app.get_active_window():
        window.present()
        return
    css = Gtk.CssProvider()
    css.load_from_string(".hint { padding: 14px 16px; }")
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    try:
        StuckWindow(Notebook(), application=app).present()
    except (OSError, ValueError) as e:
        # Never start with an empty notebook over an unreadable one: saving would erase it.
        window = Adw.ApplicationWindow(application=app, title="I'm Stuck", default_width=480, default_height=320)
        view = Adw.ToolbarView(content=Adw.StatusPage(title="Your notebook could not be read", description=str(e)))
        view.add_top_bar(Adw.HeaderBar())
        window.set_content(view)
        window.present()


def main():
    app = Adw.Application(application_id="org.periphery.Stuck", flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
    app.connect("activate", activate)
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
