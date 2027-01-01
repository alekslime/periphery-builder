"""Subjects and notebook for Periphery Stuck. No windows here, so it can be tested alone."""
import json
import os
from datetime import datetime
from pathlib import Path

SUBJECTS_DIR = Path(__file__).resolve().parent / "subjects"


def load_subjects(directory=SUBJECTS_DIR):
    """Every subjects/*.json file is one subject, in file-name order."""
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted(Path(directory).glob("*.json"))]


def suggest_topic(subject, text):
    """The topic whose longest matching phrase appears in text, or None.

    Longest wins so that 'undefined reference' beats a generic 'error:'.
    """
    text = text.lower()
    best, best_len = None, 0
    for topic in subject["topics"]:
        for phrase in topic["match"]:
            if len(phrase) > best_len and phrase in text:
                best, best_len = topic, len(phrase)
    return best


def default_notebook_path():
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return Path(base) / "periphery-stuck" / "notebook.json"


class Notebook:
    """The student's own record of problems and what solved them."""

    def __init__(self, path=None):
        self.path = Path(path) if path else default_notebook_path()
        self.entries = []
        if self.path.exists():
            self.entries = json.loads(self.path.read_text(encoding="utf-8"))

    def has(self, entry):
        return any(e is entry for e in self.entries)

    def save(self, entry):
        """Add the entry, or update it if it is already in the notebook."""
        entry["updated"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        if not self.has(entry):
            self.entries.append(entry)
        self._write()

    def remove(self, entry):
        self.entries = [e for e in self.entries if e is not entry]
        self._write()

    def _write(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.entries, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def search(self, text=""):
        """Entries containing every word of text, newest first."""
        words = text.lower().split()
        found = [e for e in self.entries
                 if all(w in " ".join(str(v) for v in e.values()).lower() for w in words)]
        return sorted(found, key=lambda e: e["updated"], reverse=True)
