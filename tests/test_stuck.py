"""Run: python3 tests/test_stuck.py

Needs python3-gi and gir1.2-adw-1. The window tests need a display and are
skipped without one.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "overlay/usr/share/periphery-stuck"
sys.path.insert(0, str(APP))
sys.dont_write_bytecode = True

from periphery_stuck import Adw, Gtk, StuckWindow  # noqa: E402
from stuck_core import Notebook, load_subjects, suggest_topic  # noqa: E402

HAS_DISPLAY = Gtk.init_check()
if HAS_DISPLAY:
    Adw.init()


def count(box):
    return len(list(box))


class Subjects(unittest.TestCase):
    def test_every_topic_is_complete(self):
        for subject in load_subjects():
            names = [t["name"] for t in subject["topics"]]
            self.assertEqual(len(names), len(set(names)))
            for t in subject["topics"]:
                self.assertGreaterEqual(len(t["hints"]), 3, t["id"])
                self.assertTrue(t["read"] and t["match"], t["id"])
                self.assertEqual(t["match"], [m.lower() for m in t["match"]], t["id"])

    def test_real_error_messages_find_their_topic(self):
        subjects = {s["name"]: s for s in load_subjects()}
        for subject, text, topic in [
            ("C", "Segmentation fault (core dumped)", "segfault"),
            ("C", "main.c:(.text+0x1e): undefined reference to `pow'", "linking"),
            ("C", "main.c:4:5: error: expected ';' before 'return'", "compiler-errors"),
            ("C", "free(): double free detected in tcache 2", "memory"),
            ("C", "*** stack smashing detected ***: terminated", "arrays"),
            ("Python", "SyntaxError: '(' was never closed", "syntax"),
            ("Python", "NameError: name 'total' is not defined", "names"),
            ("Python", "TypeError: 'NoneType' object is not subscriptable", "types"),
            ("Python", "IndexError: list index out of range", "lookup"),
            ("Python", "ValueError: invalid literal for int() with base 10: ''", "values"),
            ("Python", "AttributeError: 'list' object has no attribute 'push'", "values"),
            ("Python", "ModuleNotFoundError: No module named 'numpy'", "imports"),
            ("Python", "RecursionError: maximum recursion depth exceeded", "recursion"),
            ("Python", "FileNotFoundError: [Errno 2] No such file or directory: 'a.txt'", "files"),
            ("Python", "UnboundLocalError: cannot access local variable 'x'", "names"),
            ("Mathematics", "I have to find the derivative of sin(x^2)", "derivatives"),
            ("Mathematics", "integrate x e^x", "integrals"),
            ("Mathematics", "show that the sum is even by induction", "proofs"),
            ("Mathematics", "find the eigenvalues of this matrix", "linear"),
            ("Mathematics", "what is the probability of two heads", "probability"),
        ]:
            self.assertEqual(suggest_topic(subjects[subject], text)["id"], topic, text)
        for subject in subjects.values():
            self.assertIsNone(suggest_topic(subject, "zzz"))


@unittest.skipUnless(HAS_DISPLAY, "no display")
class Window(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "sub" / "notebook.json"
        self.w = StuckWindow(Notebook(self.path))

    def tearDown(self):
        self.dir.cleanup()

    def describe(self, happened="Segmentation fault"):
        for key, text in [("goal", "print a list"), ("happened", happened), ("tried", "gdb")]:
            self.w.fields[key].text = text

    def test_no_hints_without_a_description(self):
        self.assertFalse(self.w.hints_btn.get_sensitive())
        self.describe()
        self.assertTrue(self.w.hints_btn.get_sensitive())
        self.assertEqual(self.w.topic["id"], "segfault")

    def test_manual_topic_is_kept(self):
        self.w.topic_row.set_selected(3)
        self.describe()
        self.assertEqual(self.w.topic_row.get_selected(), 3)

    def test_hints_come_one_at_a_time(self):
        self.describe()
        self.w.hints_btn.emit("clicked")
        total = len(self.w.topic["hints"])
        self.assertEqual(count(self.w.hints_box), 1)
        for _ in range(total - 1):
            self.w.next_btn.emit("clicked")
        self.assertFalse(self.w.next_btn.get_sensitive())

    def test_save_reopen_and_solve_keeps_one_entry(self):
        self.describe()
        self.w.hints_btn.emit("clicked")
        self.w.next_btn.emit("clicked")
        self.assertFalse(json.loads(self.path.read_text())[0]["solved"])

        again = StuckWindow(Notebook(self.path))
        again._open(again.shown[0])
        self.assertEqual(again.topic["id"], "segfault")
        self.assertEqual(count(again.hints_box), 2)     # where the student left it
        again.show_solved()
        self.assertFalse(again.save_btn.get_sensitive())
        again.learned.text = "pointer was never set"
        again.save_btn.emit("clicked")
        saved = json.loads(self.path.read_text())
        self.assertEqual(len(saved), 1)
        self.assertTrue(saved[0]["solved"])
        again.search.set_text("never pointer")
        self.assertEqual(len(again.shown), 1)
        again.search.set_text("nomatch")
        self.assertEqual(len(again.shown), 0)

    def test_new_problem_does_not_overwrite_the_last(self):
        self.describe()
        self.w.hints_btn.emit("clicked")
        self.w.start_new()
        self.assertEqual(self.w.fields["goal"].text, "")
        self.describe("undefined reference to foo")
        self.w.hints_btn.emit("clicked")
        self.assertEqual(len(json.loads(self.path.read_text())), 2)

    def test_half_a_description_is_kept_but_gives_no_hints(self):
        self.w.fields["goal"].text = "sort a list"
        self.w.start_new()
        self.assertEqual(self.w.fields["goal"].text, "")
        self.w._open(self.w.shown[0])
        self.assertEqual(self.w.pages.get_visible_child_name(), "describe")
        self.assertEqual(self.w.fields["goal"].text, "sort a list")

    def test_looking_at_a_problem_does_not_change_it(self):
        self.describe()
        self.w.hints_btn.emit("clicked")
        self.w.entry["updated"] = "2026-01-01 10:00"
        self.w.start_new()
        self.w._open(self.w.shown[0])
        self.w.start_new()
        self.assertEqual(self.w.shown[0]["updated"], "2026-01-01 10:00")

    def test_a_new_topic_starts_at_its_first_hint(self):
        self.describe()
        self.w.hints_btn.emit("clicked")
        self.w.next_btn.emit("clicked")
        self.w.topic_row.set_selected(0 if self.w.topic_row.get_selected() else 1)
        self.w.show_hints()
        self.assertEqual(count(self.w.hints_box), 1)

    def test_problems_from_the_old_notebook_open(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps([
            {"goal": "a", "expected": "", "happened": "b", "tried": "c", "subject": "C", "topic": "Gone", "solved": True,
             "learned": "it was x", "updated": "2026-01-01 10:00"}]))
        w = StuckWindow(Notebook(self.path))
        w._open(w.shown[0])
        self.assertEqual(w.pages.get_visible_child_name(), "record")
        w.start_new()
        self.assertEqual(w.shown[0]["topic"], "Gone")

    def test_delete(self):
        self.describe()
        self.w.hints_btn.emit("clicked")
        self.w._remove()
        self.assertEqual(json.loads(self.path.read_text()), [])
        self.assertEqual(self.w.fields["goal"].text, "")


if __name__ == "__main__":
    unittest.main()
