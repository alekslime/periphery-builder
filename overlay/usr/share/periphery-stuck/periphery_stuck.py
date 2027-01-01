#!/usr/bin/env python3
"""
Periphery Stuck — what to open when you're stuck. Offline, no AI.

Describe the problem, get hints one at a time (never the answer), find
something to read, and write down what solved it. Subjects are data files
in subjects/*.json; see STUCK.md.
"""
import shutil
import sys

from PyQt5.QtCore import QProcess, Qt, QUrl
from PyQt5.QtGui import QDesktopServices, QIcon
from PyQt5.QtWidgets import (
    QApplication, QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QMessageBox, QPlainTextEdit, QPushButton,
    QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from stuck_core import Notebook, load_subjects, suggest_topic

DARK = "#28443A"
CREAM = "#F1EEE4"
GOLD = "#D6A85D"

STYLESHEET = f"""
QWidget {{ background-color: {CREAM}; color: {DARK}; font-family: "Noto Sans"; font-size: 14px; }}
QPlainTextEdit, QLineEdit, QListWidget, QComboBox {{
    background-color: white; border: 1px solid #d8d3c4; border-radius: 6px; padding: 6px;
}}
QPlainTextEdit:focus, QLineEdit:focus {{ border: 1px solid {GOLD}; }}
QListWidget::item {{ padding: 6px; }}
QListWidget::item:selected {{ background-color: {GOLD}; color: #17231F; }}
QScrollArea {{ border: none; }}
QLabel#title {{ font-size: 20px; font-weight: bold; }}
QLabel#hint {{ background-color: white; border-left: 4px solid {GOLD}; padding: 12px; }}
QPushButton {{
    background-color: transparent; border: 1px solid {DARK}; border-radius: 6px; padding: 9px 16px;
}}
QPushButton:hover {{ background-color: rgba(40,68,58,0.08); }}
QPushButton:disabled {{ color: #8a8578; border-color: #cfcabb; }}
QPushButton#primary {{ background-color: {GOLD}; border: none; font-weight: bold; }}
QPushButton#primary:hover {{ background-color: #e0b877; }}
QPushButton#primary:disabled {{ background-color: #cfcabb; }}
"""

QUESTIONS = [
    ("goal", "What are you trying to do?"),
    ("expected", "What did you expect to happen?"),
    ("happened", "What happened instead? Paste the exact error if there is one."),
    ("tried", "What have you tried so far?"),
]


def title(text):
    label = QLabel(text)
    label.setObjectName("title")
    return label


def wrapped(text="", name=None):
    label = QLabel(text)
    label.setWordWrap(True)
    label.setTextFormat(Qt.PlainText)
    if name:
        label.setObjectName(name)
    return label


def button(text, slot, primary=False):
    b = QPushButton(text)
    b.clicked.connect(lambda: slot())
    if primary:
        b.setObjectName("primary")
    return b


def row(*widgets):
    """Buttons side by side; None is the stretch between left and right."""
    layout = QHBoxLayout()
    for w in widgets:
        layout.addStretch(1) if w is None else layout.addWidget(w)
    return layout


def clear(layout):
    while layout.count():
        widget = layout.takeAt(0).widget()
        if widget:
            widget.hide()
            widget.deleteLater()


class StuckWindow(QWidget):
    def __init__(self, notebook=None):
        super().__init__()
        self.setWindowTitle("I'm stuck")
        self.setWindowIcon(QIcon.fromTheme("periphery-logo"))
        self.setMinimumSize(720, 640)
        self.setStyleSheet(STYLESHEET)

        self.subjects = load_subjects()
        self.notebook = notebook or Notebook()
        self.entry = {}
        self.topic_chosen = False

        self.stack = QStackedWidget()
        self.describe_page = self._build_describe()
        self.hints_page = self._build_hints()
        self.solved_page = self._build_solved()
        self.notebook_page = self._build_notebook()
        for page in (self.describe_page, self.hints_page, self.solved_page, self.notebook_page):
            self.stack.addWidget(page)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.addWidget(self.stack)
        self.start_new()

    # ---------- Describe ----------

    def _build_describe(self):
        page = QWidget()
        box = QVBoxLayout(page)
        box.addWidget(title("Describe it first"))
        box.addWidget(wrapped("Writing the problem down often solves it. Be exact."))
        self.fields = {}
        for key, question in QUESTIONS:
            box.addWidget(wrapped(question))
            edit = QPlainTextEdit()
            edit.setTabChangesFocus(True)
            edit.textChanged.connect(self._description_changed)
            self.fields[key] = edit
            box.addWidget(edit, stretch=1)

        self.subject_box = QComboBox()
        for subject in self.subjects:
            self.subject_box.addItem(subject["name"], subject)
        self.topic_box = QComboBox()
        self.subject_box.currentIndexChanged.connect(self._fill_topics)
        self.topic_box.activated.connect(self._topic_picked)
        form = QFormLayout()
        form.addRow("Subject", self.subject_box)
        form.addRow("Closest topic", self.topic_box)
        box.addLayout(form)
        self._fill_topics()

        self.hints_btn = button("Get a hint", self.show_hints, primary=True)
        box.addLayout(row(button("My notebook", self.show_notebook), None,
                          button("I figured it out", self.show_solved), self.hints_btn))
        return page

    def _fill_topics(self):
        self.topic_box.clear()
        for topic in self.subject_box.currentData()["topics"]:
            self.topic_box.addItem(topic["name"], topic)
        self.topic_chosen = False

    def _topic_picked(self):
        self.topic_chosen = True

    def _description_changed(self):
        text = {k: e.toPlainText().strip() for k, e in self.fields.items()}
        # Everything except "expected" is needed: no hints for an empty page.
        self.hints_btn.setEnabled(all(text[k] for k in ("goal", "happened", "tried")))
        if not self.topic_chosen:
            subject = self.subject_box.currentData()
            topic = suggest_topic(subject, text["happened"]) or suggest_topic(subject, text["goal"])
            if topic:
                self.topic_box.setCurrentIndex(self.topic_box.findText(topic["name"]))

    def _update_entry(self):
        self.entry.update({k: e.toPlainText().strip() for k, e in self.fields.items()})
        self.entry["subject"] = self.subject_box.currentText()
        self.entry["topic"] = self.topic_box.currentText()

    def start_new(self):
        self._load({"solved": False, "learned": ""})

    def _load(self, entry):
        self.entry = entry
        # Chosen while filling in, so typing a saved entry back in can't change its topic.
        self.topic_chosen = True
        for key, edit in self.fields.items():
            edit.setPlainText(entry.get(key, ""))
        if "topic" in entry:
            self.subject_box.setCurrentIndex(max(0, self.subject_box.findText(entry["subject"])))
            self.topic_box.setCurrentIndex(max(0, self.topic_box.findText(entry["topic"])))
        self.topic_chosen = "topic" in entry
        self.learned.setPlainText(entry.get("learned", ""))
        self._description_changed()
        self.stack.setCurrentWidget(self.describe_page)

    # ---------- Hints ----------

    def _build_hints(self):
        page = QWidget()
        box = QVBoxLayout(page)
        self.hints_title = title("")
        box.addWidget(self.hints_title)
        box.addWidget(wrapped("One at a time. Go and try each hint before you ask for the next."))
        inner = QWidget()
        self.hints_layout = QVBoxLayout(inner)
        self.hints_layout.setAlignment(Qt.AlignTop)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(inner)
        bar = self.scroll.verticalScrollBar()
        bar.rangeChanged.connect(lambda _low, high: bar.setValue(high))
        box.addWidget(self.scroll, stretch=1)
        box.addWidget(wrapped("Read about it"))
        self.reading_layout = QVBoxLayout()
        box.addLayout(self.reading_layout)
        self.next_btn = button("I tried it, next hint", self._next_hint)
        box.addLayout(row(button("Back", lambda: self.stack.setCurrentWidget(self.describe_page)),
                          button("Save for later", self._save_open), None,
                          self.next_btn, button("I figured it out", self.show_solved, primary=True)))
        return page

    def show_hints(self):
        self._update_entry()
        topic = self.topic_box.currentData()
        self.hints_title.setText(topic["name"])
        self.hints_left = list(topic["hints"])
        clear(self.hints_layout)
        clear(self.reading_layout)
        for item in topic["read"]:
            if "man" in item:
                self.reading_layout.addWidget(button(item["title"], lambda m=item["man"]: self._open_man(m)))
            elif "url" in item:
                self.reading_layout.addWidget(button(
                    item["title"] + "  (web)", lambda u=item["url"]: QDesktopServices.openUrl(QUrl(u))))
            else:
                self.reading_layout.addWidget(wrapped(item["title"]))
        self._next_hint()
        self.stack.setCurrentWidget(self.hints_page)

    def _next_hint(self):
        self.hints_layout.addWidget(wrapped(self.hints_left.pop(0), "hint"))
        if not self.hints_left:
            self.hints_layout.addWidget(wrapped(
                "That was the last hint. Take a break, then show your description to a classmate "
                "or teacher. You already wrote a good question."))
        self.next_btn.setEnabled(bool(self.hints_left))

    def _open_man(self, page):
        # Keep the window open if the page isn't installed, so the message can be read.
        command = ["sh", "-c", 'man "$@" || read -r _', "man", *page.split()]
        for terminal in ("konsole", "x-terminal-emulator"):
            if shutil.which(terminal):
                QProcess.startDetached(terminal, ["-e", *command])
                return
        QMessageBox.information(self, "Man page", f"Run this in a terminal:\n\nman {page}")

    def _save_open(self):
        self._save()
        self.show_notebook()

    # ---------- Solved ----------

    def _build_solved(self):
        page = QWidget()
        box = QVBoxLayout(page)
        box.addWidget(title("What was it?"))
        box.addWidget(wrapped("Explain it in your own words, for yourself in three months. "
                              "What was wrong, why, and how will you spot it next time?"))
        self.learned = QPlainTextEdit()
        self.learned.textChanged.connect(
            lambda: self.save_btn.setEnabled(bool(self.learned.toPlainText().strip())))
        self.save_btn = button("Save to my notebook", self._save_solved, primary=True)
        self.save_btn.setEnabled(False)
        box.addWidget(self.learned, stretch=1)
        box.addLayout(row(button("Back", lambda: self.stack.setCurrentWidget(self.describe_page)),
                          None, self.save_btn))
        return page

    def show_solved(self):
        self._update_entry()
        self.stack.setCurrentWidget(self.solved_page)

    def _save_solved(self):
        self.entry["learned"] = self.learned.toPlainText().strip()
        self.entry["solved"] = True
        self._save()
        self.show_notebook()

    def _save(self):
        try:
            self.notebook.save(self.entry)
        except OSError as e:
            QMessageBox.warning(self, "Not saved", f"Could not write your notebook:\n{e}")

    # ---------- Notebook ----------

    def _build_notebook(self):
        page = QWidget()
        box = QVBoxLayout(page)
        box.addWidget(title("My notebook"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search what you've solved before")
        self.search.textChanged.connect(self._fill_notebook)
        box.addWidget(self.search)
        self.entry_list = QListWidget()
        self.entry_list.currentItemChanged.connect(self._show_entry)
        box.addWidget(self.entry_list, stretch=1)
        self.entry_view = QPlainTextEdit()
        self.entry_view.setReadOnly(True)
        box.addWidget(self.entry_view, stretch=1)
        self.open_btn = button("Open this one", lambda: self._load(
            self.shown[self.entry_list.currentRow()]))
        box.addLayout(row(button("Back", lambda: self.stack.setCurrentWidget(self.describe_page)),
                          self.open_btn, None,
                          button("I'm stuck on something new", self.start_new, primary=True)))
        return page

    def show_notebook(self):
        self._fill_notebook()
        self.stack.setCurrentWidget(self.notebook_page)

    def _fill_notebook(self):
        self.entry_list.clear()
        # Kept here, not in the list items: Qt would hand back copies, and
        # edits must reach the notebook's own entry.
        self.shown = self.notebook.search(self.search.text())
        for entry in self.shown:
            state = "solved" if entry["solved"] else "still open"
            first_line = (entry["goal"] or entry["learned"] or "Untitled").splitlines()[0]
            self.entry_list.addItem(f"{first_line}\n{entry['updated']}, {entry['topic']}, {state}")
        self.entry_list.setCurrentRow(0)
        self._show_entry()

    def _show_entry(self, *_):
        index = self.entry_list.currentRow()
        self.open_btn.setEnabled(index >= 0)
        if index < 0:
            self.entry_view.setPlainText("Nothing here yet." if not self.notebook.entries else "No matches.")
            return
        entry = self.shown[index]
        parts = [("What it was", entry["learned"])] + [(q, entry.get(k, "")) for k, q in QUESTIONS]
        self.entry_view.setPlainText("\n\n".join(f"{q}\n{a}" for q, a in parts if a))


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("periphery-stuck")
    try:
        notebook = Notebook()
    except (OSError, ValueError) as e:
        # Never start with an empty notebook over an unreadable one: saving would erase it.
        QMessageBox.critical(None, "I'm stuck", f"Your notebook could not be read:\n{e}")
        return 1
    window = StuckWindow(notebook)
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
