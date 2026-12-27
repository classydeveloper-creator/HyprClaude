# Contributing to HyprClaude

## Branches
- `main` - stable. Treat it as the release branch.
- `experimental` - where bigger changes land first. If you're adding a feature or
  making a change that could break something, branch off `experimental` and open
  your PR against it, not `main`. Smaller, safe fixes can target `main` directly.

`experimental` gets merged into `main` after it's had time to settle.

## Before you open a PR
- Pure Lua only. No new languages, no Rust.
- Test it in an actual Hyprland session - not just a read-through.
- Keep LuaLS annotations (`---@param`, `---@return`, etc.) consistent with the
  surrounding code.
- Know Hyprland's Lua config and understand the code you're changing before
  submitting.

## Scope
This project stays simple on purpose. If you're adding something big, open an
issue first to talk it through before writing the code - saves you a rewrite if
the direction isn't a fit.

See the PR template for the checklist used on every pull request.