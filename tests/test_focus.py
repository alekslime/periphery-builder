#!/usr/bin/env python3
"""Runs the periphery-focus command on a throwaway system folder. No root needed."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "overlay/usr/bin/periphery-focus"


class Focus(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for part in ("usr/share/periphery-focus", "etc/firefox"):
            shutil.copytree(REPO / "overlay" / part, self.root / part)
        self.hosts = self.root / "etc/hosts"
        self.hosts.write_text("127.0.0.1 localhost\n")
        self.firefox = self.root / "etc/firefox/policies/policies.json"

    def run_tool(self, *args, **kwargs):
        return subprocess.run(["bash", TOOL, "--root", self.root, "--quiet", *args], check=False,
                              capture_output=True, text=True, **kwargs)

    def blocked(self):
        return {line.split()[1] for line in self.hosts.read_text().splitlines() if line.startswith("0.0.0.0")}

    def test_on_blocks_everywhere_and_off_restores(self):
        before = json.loads(self.firefox.read_text())
        self.assertEqual(self.run_tool("on").returncode, 0)
        self.assertLessEqual({"chatgpt.com", "www.chatgpt.com", "claude.ai", "gemini.google.com"}, self.blocked())
        self.assertIn("*://*.chatgpt.com/*", json.loads(self.firefox.read_text())["policies"]["WebsiteFilter"]["Block"])
        self.assertEqual(self.run_tool("off", "--reason", "test").returncode, 0)
        self.assertEqual(self.blocked(), set())
        self.assertEqual(self.hosts.read_text(), "127.0.0.1 localhost\n")
        self.assertEqual(json.loads(self.firefox.read_text()), before)

    def test_boot_repairs_a_rewritten_hosts_file(self):
        self.run_tool("on")
        full = self.blocked()
        self.hosts.write_text("127.0.0.1 localhost\n")
        self.assertEqual(self.run_tool("boot").returncode, 0)
        self.assertEqual(self.blocked(), full)

    def test_boot_keeps_what_the_student_turned_off(self):
        self.run_tool("on")
        self.run_tool("off", "chatbots", "--reason", "test")
        self.run_tool("boot")
        self.assertNotIn("chatgpt.com", self.blocked())
        self.assertTrue(self.blocked())

    def test_learning_sites_stay_open(self):
        self.run_tool("on")
        for site in ("github.com", "stackoverflow.com", "en.wikipedia.org", "docs.python.org", "pytorch.org",
                     "www.google.com", "duckduckgo.com", "www.youtube.com", "www.khanacademy.org"):
            self.assertNotIn(site, self.blocked())


if __name__ == "__main__":
    unittest.main()
