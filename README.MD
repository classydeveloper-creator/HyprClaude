```python
██▓                                               ██▓                            ██▓
███▀▀█▓▄  ██▓ ██▓▄  ███▀▀█▓▄  ███▀▀█▓▄  ███▀▀█▓▄  ███   ███▀▀█▓▄  ██▓ ██▓▄ ▄▄██▀▀███  ███▀▀█▓▄
███  ███  ███  ███  ███  ███  ███  ███  ███ ▀▀▀▀  ███  ▄▄▄▄▄▄███  ███  ███  ███  ███  ███▄▄██▀
███  ███  ███▄▄███  ███  ███  ███       ███  ███  ███   ███  ███  ███  ███  ███  ███  ███ ▄▄▄▄
███  ███  ▄▄▄▄▄██▀  ███▀▀▀▀   ███       ███▄▄███ ▀▀██▄  ███▄▄███  ███▄▄███  ███▄▄███  ███▄▄██▓
```
---
# HyprClaude *main*
## A small Hyprland system for Claude Desktop, written in pure Lua: profiles, keybinds and a scratchpad grid for your Claude windows.
---
## News - HyprClaude (V1.5.3)
New Git-SYSTEM in place for metadata.
many changes have been done please reread our codebase if you would like to contribute
 Fixed scratchpad rules to disable when hyprclaude is not active to avoid hiding claude when not active(lua)
cleaned-up lazysetup (python)
Grab it and give it a try!

> **Beta** - Expect bugs and changes.
> Unofficial: not made or endorsed by Anthropic.

## Requirements
- Linux with **Hyprland** 0.55 or newer, using the Lua config
- [claude-desktop-extra](https://github.com/patrickjaja/claude-desktop-extra)

## Enable the shortcuts (required)
In claude-desktop-extra, open and enable **Settings > Extra > Custom Shortcuts > Enable custom shortcuts**.
They are off by default, so the voice, read aloud and send keys won't work until you turn them on.

## Install
Run the installer script, which clones the repo, backs up any existing config, and links `hyprclaude.lua` into `~/.config/hypr/` for you:
```bash
python3 lazysetup.py
```
It also checks for updates and can clean up its own temp data later, run it again any time.

### Manual setup
If you'd rather not use the installer:
1. Put `hyprclaude.lua` in `~/.config/hypr/`.
2. Add this to your Hyprland config:
```lua
local claude = require("hyprclaude")
claude:init()
```

Profiles are detected automatically. Use `claude:init(false, true)` to leave out the `default` profile when you have others.

To make a new profile, run this, then reload Hyprland:
```bash
claude-desktop --create-profile=NAME
```

## Configuration
HyprClaude is configurable. Change settings where you `require` it, before `init`, instead of editing `hyprclaude.lua`:
```lua
local claude = require("hyprclaude")
claude.preloadClaude = false
claude.scratchpadOptions.toggleKey = "h"
claude:editHyprSuperKey("SUPER + ALT") -- default is alt_r
claude:init()
```

If you fork and edit the code, that's your own version and I don't support it.

## Keys
The SuperKey is `alt_r` unless you change it. Turn the mode on with `alt_r + x`. The full list shows the first time, and `alt_r + z` brings it back.

Claude windows open hidden in the scratchpad. Press `alt_r + k` to show or hide them.

---

> 'My stance on AI' : I'm love-hate on vibe coding, and pretty anti-Claude. It's smart, though. I wrote the base of this myself. I used AI to look up Hyprland rules and the app's flags, and later for the profile scan and some fixes. Please know how to use Hyprland Lua and understand how to code Lua before submitting a pull request, and test your code. I don't want multiple languages or Rust in this project. It's pure Lua and simple, so only add on if you know how to, please.

---
#### `Hypr-Claude` 1.5.3 by YumDev - *@2026*
