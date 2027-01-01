# Welcome

Opens by itself once, at the first login. On the live USB it offers to install
Periphery instead. It can always be opened again from the app grid.

1. **What do you study?** One field or several, out of 17.
2. **Your tools.** The usual ones are already switched on, the rest are there to add.
3. **Installing.** One password for everything, with a ring for the whole and progress for each tool. If
   one fails, the others still install.

## How it installs

The window runs as the student. The work is done by
`/usr/libexec/periphery-install`, which runs as root through `pkexec` and only
accepts ids from `tools.json`. Only root can change that file, so the password
can't be used to install anything else.

## Adding a tool

Edit `overlay/usr/share/periphery-welcome/tools.json`, no code needed.

| Key | Meaning |
|---|---|
| `apt` | List of packages |
| `snap` | Snap name, with `classic` and `channel` if it needs them |
| `url` | Opens a page instead, for tools with no safe package |
| `debconf` | Answers to questions a package would ask |
| `groups` | Groups the student has to join, such as `docker` |

Then add its id to a field, under `tools` (on by default) or `extra`, and run
`python3 tests/check_tools.py` on Ubuntu 26.04 to check that it exists.
