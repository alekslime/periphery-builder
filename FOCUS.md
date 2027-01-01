# Focus

**Model: default-on, user-owned, reversible.** Fresh installs boot with AI
chatbots, AI code assistants, AI-first search engines, and homework-answer
mills blocked. The student can disable blocking — wholly, per category, or
temporarily — at any time. Turning it off takes a written reason and a
60-second wait, and is logged locally (`periphery-focus log`). No password,
no lock-in. Focus is a commitment device, not a cage.

## How it blocks (three thin layers)

1. **The whole system.** `periphery-focus` keeps a marked section in
   `/etc/hosts` that sends listed hostnames nowhere. `periphery-focus.service`
   restores it at every start, in case something rewrote the file.
2. **The browsers.** The same lists go into the policies of Firefox, Chromium,
   Chrome, Brave and Edge. There they cover every subdomain, and also AI pages
   inside sites that stay open, such as `github.com/copilot`. The default search
   is DuckDuckGo without AI, and the browsers' own AI features are off. Firefox
   also gets uBlock Origin with a list that hides AI boxes in pages. Restart the
   browser after a change.
3. **The editor.** New users get VS Code settings with its AI features off and
   AI extensions refused. These are ordinary user settings, independent of
   `periphery-focus on/off`.

Explicitly out of scope: TLS interception, packet filtering, VPN/Tor
blocking, killing local-model processes. All are bypassable by a
root-holding CS student and would break legitimate work — see
**Limitations** below.

## Categories

| Category | Blocks | Deliberately left reachable |
|---|---|---|
| `chatbots` | ChatGPT, Claude, Gemini, Copilot Chat, Meta AI, Grok, DeepSeek, Perplexity, Poe, You.com, Phind, Mistral, Duck.ai, AI Studio, NotebookLM, Qwen, Kimi, Z.ai, Character.AI, Pi | the rest of Google, Bing, X, Hugging Face |
| `code-assistants` | Copilot / Cursor / Codeium / Windsurf / Tabnine / Supermaven endpoints, Bolt, v0, Lovable | `github.com` itself, GitLab, package registries |
| `ai-search` | Perplexity, You.com, Phind, Andi, Komo, Exa | Google/Bing/DuckDuckGo (default changed, not blocked) |
| `ai-tutors` | Chegg, Course Hero, Brainly, StuDocu, Numerade, Photomath, Gauth, StudyX | docs, Stack Overflow, forums, tutorials, flashcards, datasets |
| `writing-tools` | Grammarly, QuillBot, DeepL | — |
| `ai-apis` | OpenAI, Anthropic, Gemini, xAI, OpenRouter APIs and consoles | PyPI, PyTorch, Hugging Face models and datasets |
| `local-models` | Ollama, LM Studio downloads | — |
| `ai-media` | AI image, video, music and slide makers | Ordinary image, video and design sites |

Lists are the source of truth:
`overlay/usr/share/periphery-focus/lists/*.txt`. `/etc/hosts` is generated —
never hand-edit the managed block.

## The app

**Focus** in the app grid, or the Focus tile in the top-right menu, shows what is
blocked. Each category has a switch. Turning one on is instant; turning one off
asks what you're stuck on and waits a minute. It runs the command below.

## Commands

```bash
periphery-focus status              # what's on, how many hostnames, block present?
periphery-focus list                # categories + their domains
sudo periphery-focus on             # enable all (also repairs a damaged block)
sudo periphery-focus on chatbots    # enable just chatbots
sudo periphery-focus off ai-tutors  # allow homework mills, keep the rest
sudo periphery-focus off            # everything off, until you say otherwise
sudo periphery-focus off --for 30m  # everything off for 30 minutes, then auto-restore
sudo periphery-focus off --reason "..."  # answer the "why" up front (still waits)
periphery-focus log                 # every time it was turned off, and why
```

The Focus window shows all of this as a ring: closed while everything is blocked,
filling up during the minute of waiting, and running out during a break.

`off --for` restores your previous category selection afterwards (systemd
timer). Any manual `on`/`off` cancels it, and so does a restart: Focus is back
on when the computer starts again.

## Build integration

- The script, lists, and Firefox policy ship in `overlay/` and land in the
  rootfs via `apply-overlay.sh` like everything else.
- `full-build.sh` turns Focus on right after the overlay step, so the ISO starts
  blocked, and the installer's last step does it again on the new system.
- Safety nets: a missing state file means "all categories on", and bare `on`
  regenerates the hosts block from scratch — a fresh system converges to
  blocked even if a step was skipped.

## Adding or removing a domain

1. Edit the right list in `overlay/usr/share/periphery-focus/lists/`
   (one domain per line, `#` comments allowed).
2. Apex entries auto-cover their `www.` host; **everything else is
   exact-hostname only** — `example.com` does not cover `api.example.com`,
   so list each hostname that must be blocked.
3. On a live system, run `sudo periphery-focus on <category>` to regenerate;
   in the repo, commit the list — the hosts block is generated, lists are truth.
4. Invalid lines are skipped with a warning, never fatal.

## Boot-test checklist

- [ ] Fresh install: `getent hosts chatgpt.com` returns `0.0.0.0`;
      `periphery-focus status` shows 8 categories on
- [ ] `github.com` still resolves (only assistant endpoints blocked)
- [ ] `sudo periphery-focus off --for 1m` → reachable, then blocked again
      after a minute
- [ ] `sudo periphery-focus off chatbots` → chatbots reachable, other
      categories still blocked
- [ ] Hand-delete the managed hosts block → `sudo periphery-focus on`
      restores it
- [ ] Firefox: default search is DuckDuckGo (no AI); `github.com/copilot` is blocked
- [ ] `about:policies` in Firefox shows the Periphery policy as active

## Limitations (honest)

- **Exact hostnames.** New AI domains/subdomains need list updates; nothing
  auto-discovers them.
- **Bypassable by design.** DNS-over-HTTPS in another browser profile, VPNs,
  proxies, phone tethering, Tor, and USB-carried offline models all bypass a
  hosts file. Blocking those would mean intercepting TLS or policing the
  network — rejected as hostile to a learning machine the student owns.
- **AI Overviews on Google.** Ordinary Google results still include them; only
  the default search engine avoids them.
