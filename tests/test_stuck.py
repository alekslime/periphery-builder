"""Run: QT_QPA_PLATFORM=offscreen python3 tests/test_stuck.py  (needs python3-pyqt5)"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "overlay/usr/share/periphery-stuck"
sys.path.insert(0, str(APP))
sys.dont_write_bytecode = True

from PyQt5.QtWidgets import QApplication  # noqa: E402
from periphery_stuck import StuckWindow  # noqa: E402
from stuck_core import Notebook, load_subjects, suggest_topic  # noqa: E402

qt = QApplication([])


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
        c = load_subjects()[0]
        for text, topic in [
            ("Segmentation fault (core dumped)", "segfault"),
            ("main.c:(.text+0x1e): undefined reference to `pow'", "linking"),
            ("main.c:4:5: error: expected ';' before 'return'", "compiler-errors"),
            ("free(): double free detected in tcache 2", "memory"),
            ("*** stack smashing detected ***: terminated", "arrays"),
        ]:
            self.assertEqual(suggest_topic(c, text)["id"], topic, text)
        self.assertIsNone(suggest_topic(c, "zzz"))


class Window(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "sub" / "notebook.json"
        self.w = StuckWindow(Notebook(self.path))

    def tearDown(self):
        self.dir.cleanup()

    def describe(self, happened="Segmentation fault"):
        for key, text in [("goal", "print a list"), ("happened", happened), ("tried", "gdb")]:
            self.w.fields[key].setPlainText(text)

    def test_no_hints_without_a_description(self):
        self.assertFalse(self.w.hints_btn.isEnabled())
        self.describe()
        self.assertTrue(self.w.hints_btn.isEnabled())
        self.assertEqual(self.w.topic_box.currentData()["id"], "segfault")

    def test_manual_topic_is_kept(self):
        self.w.topic_box.setCurrentIndex(0)
        self.w.topic_box.activated.emit(0)
        self.describe()
        self.assertEqual(self.w.topic_box.currentIndex(), 0)

    def test_hints_come_one_at_a_time(self):
        self.describe()
        self.w.hints_btn.click()
        total = len(self.w.topic_box.currentData()["hints"])
        self.assertEqual(self.w.hints_layout.count(), 1)
        for _ in range(total - 1):
            self.w.next_btn.click()
        self.assertFalse(self.w.next_btn.isEnabled())

    def test_save_reopen_and_solve_keeps_one_entry(self):
        self.describe()
        self.w.hints_btn.click()
        self.w._save_open()
        self.assertFalse(json.loads(self.path.read_text())[0]["solved"])

        again = StuckWindow(Notebook(self.path))
        again.show_notebook()
        again.open_btn.click()
        self.assertEqual(again.topic_box.currentData()["id"], "segfault")
        again.show_solved()
        self.assertFalse(again.save_btn.isEnabled())
        again.learned.setPlainText("pointer was never set")
        again.save_btn.click()
        saved = json.loads(self.path.read_text())
        self.assertEqual(len(saved), 1)
        self.assertTrue(saved[0]["solved"])
        again.search.setText("never pointer")
        self.assertEqual(again.entry_list.count(), 1)
        again.search.setText("nomatch")
        self.assertEqual(again.entry_list.count(), 0)
        self.assertFalse(again.open_btn.isEnabled())

    def test_new_problem_does_not_overwrite_the_last(self):
        self.describe()
        self.w._update_entry()
        self.w._save_open()
        self.w.start_new()
        self.assertEqual(self.w.fields["goal"].toPlainText(), "")
        self.describe("undefined reference to foo")
        self.w._update_entry()
        self.w._save_open()
        self.assertEqual(len(json.loads(self.path.read_text())), 2)


if __name__ == "__main__":
    unittest.main()
