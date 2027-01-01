#!/usr/bin/env python3
"""Run: python3 tests/test_installer.py

Tests the installer's decisions about disks. Nothing here touches a real disk.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "overlay/usr/share/periphery-installer"))
sys.dont_write_bytecode = True

import engine  # noqa: E402
import periphery_installer as window  # noqa: E402
from engine import GIB, MIB  # noqa: E402


def table(*parts, size=100 * GIB):
    """A GPT disk with partitions given as (start, size) in MiB."""
    return {"label": "gpt", "sectorsize": 512, "firstlba": 34, "lastlba": size // 512 - 34,
            "partitions": [{"node": f"/dev/x{i}", "start": s * 2048, "size": n * 2048, "type": engine.LINUX}
                           for i, (s, n) in enumerate(parts, 1)]}


CHOICES = {"account": {"name": "Ada L", "user": "ada", "password": "learning1"}, "hostname": "periphery-ada",
           "locale": "en_GB.UTF-8", "timezone": "Europe/London", "keyboard": "gb", "disk": "/dev/x", "keep": False}


class Space(unittest.TestCase):
    def test_gaps_never_touch_a_partition(self):
        t = table((1, 512), (513, 40000), (60000, 1000))
        for first, size in engine.gaps(t):
            self.assertEqual((first % MIB, size % MIB), (0, 0))
            self.assertGreaterEqual(first, t["firstlba"] * 512)
            self.assertLessEqual(first + size, (t["lastlba"] + 1) * 512)
            for p in t["partitions"]:
                start, end = p["start"] * 512, (p["start"] + p["size"]) * 512
                self.assertTrue(first >= end or first + size <= start)
        self.assertEqual(len(engine.gaps(t)), 2)

    def test_odd_borders_are_rounded_inwards(self):
        t = table((1, 100))
        t["partitions"][0]["size"] += 1
        self.assertEqual(engine.gaps(t)[0][0], 102 * MIB)

    def test_full_disk_has_no_gaps(self):
        self.assertEqual(engine.gaps(table((1, 100 * 1024 - 2))), [])

    def test_windows_keeps_its_files_and_some_room(self):
        new = engine.shrunk(200 * GIB, 60 * GIB)
        self.assertGreater(new, 68 * GIB)
        self.assertGreaterEqual(200 * GIB - new, engine.NEEDED)
        self.assertEqual(new % MIB, 0)
        self.assertIsNone(engine.shrunk(100 * GIB, 75 * GIB))
        tight = engine.shrunk(38 * GIB, 5 * GIB)        # half would be too little, but there is enough
        self.assertGreaterEqual(38 * GIB - tight, engine.NEEDED)
        self.assertGreater(tight, 7 * GIB)


class Layout(unittest.TestCase):
    def uses(self, *args, **kwargs):
        parts = engine.layout(*args, MIB, 60 * GIB, **kwargs)
        for (_u, at, size, _k), (_v, following, _s, _l) in zip(parts, parts[1:]):
            self.assertEqual(at + size, following)
        self.assertEqual(parts[0][1], MIB)
        self.assertEqual(parts[-1][1] + parts[-1][2], MIB + 60 * GIB)
        return [p[0] for p in parts]

    def test_every_kind_of_computer(self):
        self.assertEqual(self.uses(True, False), ["esp", "root"])
        self.assertEqual(self.uses(True, True), ["esp", "boot", "root"])
        self.assertEqual(self.uses(False, False), ["bios", "root"])
        self.assertEqual(self.uses(False, True), ["bios", "boot", "root"])
        self.assertEqual(self.uses(True, True, esp_exists=True), ["boot", "root"])

    def test_too_small(self):
        with self.assertRaises(engine.Problem):
            engine.layout(True, True, MIB, 10 * GIB)


class Choices(unittest.TestCase):
    def test_good_choices(self):
        engine.check(CHOICES)

    def test_bad_choices(self):
        account = CHOICES["account"]
        for bad in ({"account": {**account, "user": "Root user"}}, {"account": {**account, "user": "-x"}},
                    {"account": {**account, "password": "a\nroot:x"}}, {"account": {**account, "name": "a:b"}},
                    {"account": {**account, "password": ""}}, {"hostname": "a b"}, {"timezone": "../../etc/passwd"},
                    {"locale": "en_US; reboot"}, {"keyboard": 'us"\nX'}, {"passphrase": "a\nb"}):
            with self.assertRaises(engine.Problem, msg=bad):
                engine.check({**CHOICES, **bad})

    def test_keyboards(self):
        self.assertIn('XKBLAYOUT="de"\nXKBVARIANT="nodeadkeys"', engine.keyboard_file("de+nodeadkeys"))
        self.assertIn('XKBLAYOUT="us,gr"\nXKBVARIANT=","', engine.keyboard_file("gr"))


class Window(unittest.TestCase):
    def test_user_names(self):
        for name, user in (("Ada Lovelace", "ada"), ("Élodie Martin", "elodie"), ("  ", ""), ("李雷", ""), ("3PO", "po"), ("O'Neil", "oneil")):
            self.assertEqual(window.user_name(name), user)

    def test_account(self):
        def problem(**changes):
            row = {"name": "Ada", "user": "ada", "computer": "pc", "password": "learning1", "again": "learning1", **changes}
            return window.account_problem(**row)
        self.assertEqual(problem(), "")
        for unfinished in ({"name": ""}, {"user": ""}, {"again": ""}, {"again": "learn"}, {"password": "", "again": ""}):
            self.assertIsNone(problem(**unfinished), unfinished)
        for wrong in ({"user": "Ada"}, {"user": "root"}, {"computer": "a b"}, {"password": "abc", "again": "abc"},
                      {"again": "learning2"}, {"name": "a:b"}):
            self.assertTrue(problem(**wrong), wrong)

    def test_time_left(self):
        self.assertEqual(window.time_left(0, 0.03, 0.05, 5), "")
        self.assertEqual(window.time_left(0, 0.0, 0.5, 120), "About 2 minutes left")
        self.assertEqual(window.time_left(0, 0.0, 0.9, 60), "Less than a minute left")

    def test_what_the_window_offers_is_accepted_by_the_engine(self):
        for keyboard, _name in window.keyboards():
            engine.check({**CHOICES, "keyboard": keyboard})
        for zone, _name in window.time_zones():
            engine.check({**CHOICES, "timezone": zone})
        for locale, _name in window.languages():
            engine.check({**CHOICES, "locale": locale})


if __name__ == "__main__":
    unittest.main()
