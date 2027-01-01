local claude = require("Usercontent.Hyprclaude.src.hyprclaude")
local Users = {
    "Messroom",
    "vexy",
    "gix",
    "bosk",
    "Matt",
    "Vatkey",
    "gather",
}
for _, Profile in ipairs(Users) do
    claude:addProfile(Profile)
end
claude.killClaudeAfterExit = true
claude.debugMode = true
claude.disableStartupHelp = true
claude:init(true)
