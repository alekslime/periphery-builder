#!/usr/bin/env python3
"""Run: python3 tests/test_library.py

Needs python3-gi and gir1.2-adw-1. The window test needs a display and is skipped without one.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "overlay/usr/share/periphery-library"
sys.path.insert(0, str(APP))
sys.dont_write_bytecode = True

import periphery_library as library  # noqa: E402

HAS_DISPLAY = library.Gtk.init_check()


class Content(unittest.TestCase):
    def test_every_entry_is_complete(self):
        kinds = {k for k, _name in library.KINDS}
        urls = []
        for subject in json.loads(library.LIBRARY.read_text())["subjects"]:
            for item in subject["items"]:
                self.assertIn(item[0], kinds, item)
                self.assertEqual(len(item), 5 if item[0] == "book" else 4, item)
                self.assertTrue(all(item), item)
                urls.append(item[2])
            self.assertTrue(any(i[0] == "book" for i in subject["items"]), subject["name"])
        self.assertEqual(len(urls), len(set(urls)))

    def test_search_finds_titles_and_authors(self):
        found = [i["title"] for i in library.search(library.load(), "downey python")]
        self.assertIn("Think Python", found)
        self.assertEqual(library.search(library.load(), "nosuchthing"), [])

    def test_shelf_is_kept(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "a/shelf.json"
            library.Shelf(path).toggle("x")
            self.assertEqual(library.Shelf(path).urls, ["x"])
            library.Shelf(path).toggle("x")
            self.assertEqual(library.Shelf(path).urls, [])


@unittest.skipUnless(HAS_DISPLAY, "needs a display")
class Window(unittest.TestCase):
    def test_every_page_and_book_opens(self):
        library.Adw.init()
        window = library.LibraryWindow()
        for index in range(len(library.OWN_PAGES) + len(window.subjects)):
            window.sidebar.select_row(window.sidebar.get_row_at_index(index))
            self.assertEqual(window.current, index)
        window.entry.set_text("python")
        window._searched(window.entry)
        self.assertEqual(window.page.get_title(), "Results")
        window._show_book(next(i for _n, _i, items in window.subjects for i in items if i["kind"] == "book"))


if __name__ == "__main__":
    unittest.main()
