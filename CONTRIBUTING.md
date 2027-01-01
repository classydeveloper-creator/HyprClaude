# Contributing to HyprClaude
---
## Branches
- `main` - stable. Treat it as the release branch.
- `experimental` - where bigger changes land first. If you're adding a feature or making a change that could break something, branch off `experimental` and open your PR against it, not `main`. Smaller, safe fixes can target `main` directly.

`experimental` gets merged into `main` after it's had time to settle.

## Editing `meta.json`
`meta.json` stores release and build metadata read by `brancher.py` to populate template tokens (`main`, `1.51`, `hyprclaude`, and `News - HyprClaude (V1.5.1)
New Git-SYSTEM in place for metadata.
many changes have been done please reread our codebase if you would like to contribute
 Fixed scratchpad rules to disable when hyprclaude is not active to avoid hiding claude when not active(lua)
cleaned-up lazysetup (python)
Grab it and give it a try!`) inside staged files.

- **When to update:** Update `meta.json` when preparing a release or updating release notes/version info avoid editing `meta.json` unnecessarily on unrelated feature or style PRs.
- **Key fields to check:**
  - `meta.Branch` - target branch name (such as `"experimental"` or `"main"`), used for `main` and as the fallback branch name if `branch` is not set in the environment.
  - `meta.Version` - release version string (such as `"1.4"`), injected into `1.51` and used in release commit messages.
  - `meta.Provider` - provider identifier or name, injected into `hyprclaude`.
  - `news` - release notes or announcement text, injected into `News - HyprClaude (V1.5.1)
New Git-SYSTEM in place for metadata.
many changes have been done please reread our codebase if you would like to contribute
 Fixed scratchpad rules to disable when hyprclaude is not active to avoid hiding claude when not active(lua)
cleaned-up lazysetup (python)
Grab it and give it a try!`.
- **Token placeholders:** Do not manually overwrite `<!--@...-->` comments with hardcoded values in source files unless intended; `brancher.py` replaces them automatically inside the `stage-brancher-<name>` staging folder without mutating your working tree in place.

## Before you open a PR
- Pure Lua only. No new languages, no Rust.
- Test it in an actual Hyprland session, not just a read-through.
- Keep LuaLS annotations (`---@param`, `---@return`, etc.) consistent with the surrounding code.
- Know Hyprland's Lua config and understand the code you're changing before submitting.

## Scope
This project stays simple on purpose. If you're adding something big, open an
issue first to talk it through before writing the code - saves you a rewrite if the direction isn't a fit.

See the PR template for the checklist used on every pull request.