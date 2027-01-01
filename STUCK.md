# I'm Stuck — hints, reading and a notebook

What to open instead of a chatbot. It works offline and contains no AI.

1. **Describe it.** What you want, what you expected, what happened, what you
   tried. Hints stay locked until you have written it down.
2. **Hints, one at a time.** They say where to look and what to ask, never the
   answer. The topic is suggested from words in your error message.
3. **Read about it.** Man pages (offline), web guides and book chapters.
4. **Write down what it was.** Saved to your own searchable notebook.

Your problems are listed on the left, open ones first. Everything you write is
saved as you go, and a problem opens again at the hint where you left it.

The notebook is a plain file on your machine:
`~/.local/share/periphery-stuck/notebook.json`.

C, Python and maths are in. More subjects are easy to add.

## Adding a subject

Add `overlay/usr/share/periphery-stuck/subjects/<name>.json`, no code needed.
Each topic has:

| Key | Meaning |
|---|---|
| `id`, `name` | Short id, and the name students see |
| `match` | Lowercase phrases from real errors; the longest match wins |
| `hints` | At least 3, from general to specific |
| `read` | `{"title", "man"}`, `{"title", "url"}`, or just `{"title"}` for a book |

Writing hints: ask a question or give something to do. If a hint could be
pasted in as the fix, it gives away too much.

## Tests

```bash
python3 tests/test_stuck.py   # needs python3-gi, gir1.2-adw-1 and a display
```

## Boot-test checklist

- [ ] "I'm Stuck" is in the Education menu and opens
- [ ] A man page button opens a terminal on that page
- [ ] A web link opens in Firefox
- [ ] A saved entry is still there after a reboot
