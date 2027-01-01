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
from gi.repository import Adw, Gdk, Gio, Gtk, Pango  # noqa: E402

from stuck_core import Notebook, load_subjects, suggest_topic  # noqa: E402

QUESTIONS = [
    ("goal", "What are you trying to do?"),
    ("expected", "What did you expect to happen?"),
    ("happened", "What happened instead? Paste the exact error if there is one."),
    ("tried", "What have you tried so far?"),
]
WRITTEN = [key for key, _question in QUESTIONS] + ["learned"]
# How to run a command in a terminal, first match wins.
TERMINALS = [("ptyxis", "--new-window", "--"), ("gnome-terminal", "--"), ("konsole", "-e"), ("x-terminal-emulator", "-e")]


CSS = """
.step { font-weight: 700; color: var(--accent-color); font-feature-settings: "tnum"; }
.hint { padding: 15px 2px; border-top: 1px solid alpha(currentColor, .12); }
"""


def label(text, *css, **props):
    return Gtk.Label(label=text, wrap=True, xalign=0, css_classes=list(css), **props)


def button(text, slot, *css):
    b = Gtk.Button(label=text, css_classes=["pill", *css])
    b.connect("clicked", lambda _b: slot())
    return b


def column(spacing=8):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)


def clear(box):
    while child := box.get_first_child():
        box.remove(child)


def name_of(entry):
    """A problem's name in the list: the first line the student wrote."""
    return (entry.get("goal") or entry.get("learned") or "Untitled").splitlines()[0]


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
    """The student's problems on the left, the one they are working on at the right."""

    def __init__(self, notebook=None, **kwargs):
        super().__init__(title="I'm Stuck", default_width=880, default_height=680, **kwargs)
        self.subjects = load_subjects()
        self.notebook = notebook or Notebook()
        self.entry = {}
        self.topic_chosen = False
        self.filling = False        # True while code, not the student, changes the form

        self.split = Adw.NavigationSplitView(min_sidebar_width=220, max_sidebar_width=250, show_content=True)
        self.set_content(self.split)
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 620sp"))
        narrow.add_setter(self.split, "collapsed", True)
        self.add_breakpoint(narrow)
        self.split.set_sidebar(Adw.NavigationPage(title="I'm Stuck", child=self._build_sidebar()))

        self.edit_btn = Gtk.Button(label="Description", css_classes=["flat"], tooltip_text="Change what you wrote")
        self.edit_btn.connect("clicked", lambda _b: self._show("describe"))
        header = Adw.HeaderBar(show_title=False)
        self.remove_btn = Gtk.Button(icon_name="user-trash-symbolic", css_classes=["flat"], tooltip_text="Delete this problem")
        self.remove_btn.connect("clicked", lambda _b: self._ask_remove())
        header.pack_end(self.remove_btn)
        header.pack_end(self.edit_btn)
        self.pages = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=180)
        for name, build in (("describe", self._build_describe), ("hints", self._build_hints),
                            ("solved", self._build_solved), ("record", self._build_record)):
            self.pages.add_named(build(), name)
        view = Adw.ToolbarView(content=self.pages)
        view.add_top_bar(header)
        self.split.set_content(Adw.NavigationPage(title="Problem", child=view))
        self.connect("close-request", lambda _w: self._leave() or False)
        self.start_new()

    @staticmethod
    def _page(content, *buttons):
        """A page that scrolls, with its buttons fixed below it."""
        content.set_margin_top(4)
        content.set_margin_bottom(24)
        page = column(0)
        scroll = Gtk.ScrolledWindow(child=Adw.Clamp(child=content, maximum_size=580, margin_start=30, margin_end=30),
                                    hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        page.append(scroll)
        row = Gtk.Box(spacing=10, margin_top=12, margin_bottom=22)
        for b in buttons:
            row.append(b)
        page.append(Adw.Clamp(child=row, maximum_size=580, margin_start=30, margin_end=30))
        return page

    def _show(self, name):
        self.pages.set_visible_child_name(name)
        self.edit_btn.set_visible(name == "hints")
        self.split.set_show_content(True)
        self._fill_list()

    # ---------- The list of problems ----------

    def _build_sidebar(self):
        new = Gtk.Button(icon_name="list-add-symbolic", tooltip_text="New problem")
        new.connect("clicked", lambda _b: self.start_new())
        header = Adw.HeaderBar(show_title=False)
        header.pack_end(new)
        self.search = Gtk.SearchEntry(placeholder_text="Search", margin_start=10, margin_end=10, margin_bottom=4)
        self.search.connect("changed", lambda _e: self._fill_list())
        self.list = Gtk.ListBox(css_classes=["navigation-sidebar"])
        self.list.set_header_func(self._heading)
        self.list.connect("row-activated", lambda _l, row: self._open(row.entry))
        self.empty = label("", "dim-label", margin_start=18, margin_end=18, margin_top=10)
        box = column(0)
        box.append(self.search)
        box.append(self.empty)
        box.append(Gtk.ScrolledWindow(child=self.list, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True))
        view = Adw.ToolbarView(content=box)
        view.add_top_bar(header)
        return view

    @staticmethod
    def _heading(row, before):
        solved = row.entry["solved"]
        first = before is None or before.entry["solved"] != solved
        row.set_header(label("Solved" if solved else "Problems", "caption-heading", "dim-label", margin_start=12,
                             margin_top=10, margin_bottom=4) if first else None)

    def _fill_list(self):
        self.remove_btn.set_visible(self.notebook.has(self.entry))
        self.list.remove_all()
        self.shown = sorted(self.notebook.search(self.search.get_text()), key=lambda e: e["solved"])
        for entry in self.shown:
            title = label(name_of(entry), lines=2, ellipsize=Pango.EllipsizeMode.END, hexpand=True,
                          margin_top=7, margin_bottom=7, margin_start=4)
            row = Gtk.ListBoxRow(child=title, tooltip_text=f"{entry['topic']}, {entry['updated']}")
            row.entry = entry
            self.list.append(row)
            if entry is self.entry:
                self.list.select_row(row)
        self.empty.set_visible(not self.shown)
        self.empty.set_label("No matches." if self.notebook.entries else "Your problems, and what solved them, will be kept here.")

    def _leave(self):
        """Whatever the student wrote is kept when they look at another problem or close the window."""
        before = dict(self.entry)
        if not before:
            return
        self._update_entry()
        self.entry["learned"] = self.learned.text
        if before.get("topic") and not self.topic_chosen:
            self.entry.update(subject=before["subject"], topic=before["topic"])    # no longer in our subjects
        if self.entry != before and any(self.entry[k] for k in WRITTEN):
            self._save()

    def start_new(self):
        self._leave()
        self._load({"solved": False, "learned": ""})
        self._show("describe")
        self.fields["goal"].view.grab_focus()

    def _open(self, entry):
        if entry is not self.entry:
            self._leave()
            self._load(entry)
        if entry["solved"]:
            self._show_record()
        elif self.hints_btn.get_sensitive() and self.topic_chosen:
            self.show_hints()
        else:
            self._show("describe")      # not fully described yet

    def _ask_remove(self):
        dialog = Adw.AlertDialog(heading="Delete this problem?", body="Your description and notes for it will be gone.")
        dialog.add_response("keep", "Keep")
        dialog.add_response("delete", "Delete")
        dialog.set_response_appearance("delete", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response", lambda _d, answer: answer == "delete" and self._remove())
        dialog.present(self)

    def _remove(self):
        try:
            self.notebook.remove(self.entry)
        except OSError as e:
            self._alert("Not deleted", f"Could not write your notebook: {e}")
            return
        self._load({"solved": False, "learned": ""})
        self._show("describe")

    # ---------- Describe ----------

    def _build_describe(self):
        box = column()
        box.append(label("Describe it first", "title-1"))
        box.append(label("Writing the problem down often solves it. Be exact.", "dim-label"))
        self.fields = {}
        for key, question in QUESTIONS:
            box.append(label(question, "heading", margin_top=10))
            self.fields[key] = TextBox(56, self._description_changed, question)
            box.append(self.fields[key])

        self.subject_row = Adw.ComboRow(title="Subject", model=Gtk.StringList.new([s["name"] for s in self.subjects]))
        self.topic_row = Adw.ComboRow(title="Closest topic")
        self.subject_row.connect("notify::selected", lambda *_: self._fill_topics())
        self.topic_row.connect("notify::selected", self._topic_picked)
        group = Adw.PreferencesGroup(margin_top=14)
        group.add(self.subject_row)
        group.add(self.topic_row)
        box.append(group)
        self._fill_topics()

        self.hints_btn = button("Get a hint", self.show_hints, "suggested-action")
        self.needs = label("Hints open once you've written what you want, what happened and what you tried.",
                           "dim-label", "caption", hexpand=True, margin_start=6, valign=Gtk.Align.CENTER)
        return self._page(box, self.hints_btn, button("I figured it out", self.show_solved), self.needs)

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
        ready = all(text[k] for k in ("goal", "happened", "tried"))
        self.hints_btn.set_sensitive(ready)
        self.needs.set_visible(not ready)
        if not self.topic_chosen:
            topic = suggest_topic(self.subject, text["happened"]) or suggest_topic(self.subject, text["goal"])
            if topic:
                self._select_topic(topic)

    def _update_entry(self):
        self.entry.update({k: f.text for k, f in self.fields.items()})
        self.entry["subject"] = self.subject["name"]
        self.entry["topic"] = self.topic["name"]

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

    # ---------- Hints ----------

    def _build_hints(self):
        box = column()
        self.hints_title = label("", "title-1", lines=3, ellipsize=Pango.EllipsizeMode.END)
        self.hints_about = label("", "dim-label", lines=4, ellipsize=Pango.EllipsizeMode.END, margin_bottom=10)
        box.append(self.hints_title)
        box.append(self.hints_about)
        self.hints_box = column(0)
        box.append(self.hints_box)
        self.last_hint = label("That was the last hint. Take a break, then show your description to a classmate "
                               "or teacher. You already wrote a good question.", "dim-label", margin_bottom=10)
        box.append(self.last_hint)
        box.append(label("Read about it", "heading", margin_top=14, margin_bottom=2))
        self.reading = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        self.reading.connect("row-activated", lambda _l, row: row.open())
        box.append(self.reading)
        self.next_btn = button("Next hint", self._next_hint)
        return self._page(box, button("I figured it out", self.show_solved, "suggested-action"), self.next_btn)

    def show_hints(self):
        """Hints start at the first one, or where the student left this problem."""
        topic_before = self.entry.get("topic")
        self._update_entry()
        if self.entry["topic"] != topic_before:
            self.entry["hints"] = 0
        self.hints_title.set_label(name_of(self.entry))
        expected = self.entry["expected"]
        self.hints_about.set_label((f"Expected: {expected}\n" if expected else "") + f"Happened: {self.entry['happened']}")
        self.hints = self.topic["hints"]
        self.hints_shown = 0
        clear(self.hints_box)
        self.reading.remove_all()
        for item in self.topic["read"]:
            kind = "Offline" if "man" in item else "Web" if "url" in item else "Book"
            row = Adw.ActionRow(title=item["title"], use_markup=False, activatable=kind != "Book")
            row.open = lambda i=item: self._open_reading(i)
            row.add_suffix(label(kind, "dim-label"))
            self.reading.append(row)
        for _ in range(min(max(1, self.entry.get("hints", 0)), len(self.hints))):
            self._add_hint(slide=False)
        self._keep_place()
        self._show("hints")

    def _next_hint(self):
        self._add_hint(slide=True)
        self._keep_place()

    def _keep_place(self):
        if self.entry.get("hints") != self.hints_shown or not self.notebook.has(self.entry):
            self.entry["hints"] = self.hints_shown
            self._save()

    def _add_hint(self, slide):
        row = Gtk.Box(spacing=14, css_classes=["hint"])
        number = label(str(self.hints_shown + 1), "step", valign=Gtk.Align.START)
        number.update_property([Gtk.AccessibleProperty.LABEL], [f"Hint {self.hints_shown + 1} of {len(self.hints)}"])
        row.append(number)
        row.append(label(self.hints[self.hints_shown], hexpand=True))
        revealer = Gtk.Revealer(child=row, transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN,
                                transition_duration=280 if slide else 0, reveal_child=not slide)
        self.hints_box.append(revealer)
        if slide:
            revealer.connect("notify::child-revealed",
                             lambda r, _p: r.get_ancestor(Gtk.Viewport).scroll_to(r, Gtk.ScrollInfo()))
            revealer.set_reveal_child(True)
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

    # ---------- Solved ----------

    def _build_solved(self):
        box = column()
        box.append(label("What was it?", "title-1"))
        box.append(label("Write for yourself in three months. What was wrong, why, and how will you "
                         "spot it next time?", "dim-label", margin_bottom=10))
        self.learned = TextBox(260, self._learned_changed, "What was it?")
        box.append(self.learned)
        self.save_btn = button("Save", self._save_solved, "suggested-action")
        self.save_btn.set_sensitive(False)
        return self._page(box, self.save_btn, button("Not yet", self._not_yet))

    def _learned_changed(self):
        self.save_btn.set_sensitive(bool(self.learned.text))

    def show_solved(self):
        self.came_from = self.pages.get_visible_child_name()
        self._update_entry()
        self._show("solved")
        self.learned.view.grab_focus()

    def _not_yet(self):
        self._show(self.came_from)

    def _save_solved(self):
        self.entry["learned"] = self.learned.text
        self.entry["solved"] = True
        self._save()
        self._show_record()

    def _save(self):
        try:
            self.notebook.save(self.entry)
        except OSError as e:
            self._alert("Not saved", f"Could not write your notebook: {e}")
            return
        self._fill_list()

    def _build_record(self):
        self.record = column(6)
        return self._page(self.record, button("Still stuck on this", self._reopen), button("New problem", self.start_new))

    def _show_record(self):
        """A solved problem: first what it was, then how it looked at the time."""
        clear(self.record)
        entry = self.entry
        self.record.append(label(name_of(entry), "title-1"))
        self.record.append(label(f"{entry['topic']}, solved {entry['updated']}", "dim-label"))
        for question, answer in [("What it was", entry["learned"])] + [(q, entry.get(k, "")) for k, q in QUESTIONS]:
            if answer:
                self.record.append(label(question, "heading", margin_top=16))
                self.record.append(label(answer, selectable=True))
        self._show("record")

    def _reopen(self):
        self.entry["solved"] = False
        self._save()
        self._show("describe")


def activate(app):
    if window := app.get_active_window():
        window.present()
        return
    css = Gtk.CssProvider()
    css.load_from_string(CSS)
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
