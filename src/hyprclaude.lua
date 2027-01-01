-- ██▓                                               ██▓                            ██▓
-- ███▀▀█▓▄  ██▓ ██▓▄  ███▀▀█▓▄  ███▀▀█▓▄  ███▀▀█▓▄  ███   ███▀▀█▓▄  ██▓ ██▓▄ ▄▄██▀▀███  ███▀▀█▓▄
-- ███  ███  ███  ███  ███  ███  ███  ███  ███ ▀▀▀▀  ███  ▄▄▄▄▄▄███  ███  ███  ███  ███  ███▄▄██▀
-- ███  ███  ███▄▄███  ███  ███  ███       ███  ███  ███   ███  ███  ███  ███  ███  ███  ███ ▄▄▄▄
-- ███  ███  ▄▄▄▄▄██▀  ███▀▀▀▀   ███       ███▄▄███ ▀▀██▄  ███▄▄███  ███▄▄███  ███▄▄███  ███▄▄██▓
---  # HyprClaude `BETA`
---
---
---  Easy to use Hyprland + Claude system, written in pure Lua.
---  Built for [Claude-Desktop-Extra](https://github.com/patrickjaja/claude-desktop-extra).
---
---  ## What it handles
---
---  - **Profiles**: finds your accounts, preloads them and lets you pick who you are talking to
---  - **Keybinds**: overlay, voice, read aloud, send now
---  - **Window rules**: every Claude goes into one scratchpad zone, in an even grid
---  - **Easy config**: everything is in the `claude` table below
---
---  ## Requirements
---
---  - Hyprland 0.55 or newer, using the Lua config
---  - claude-desktop-extra
---
---  ## Setup
---
---  1. Load it from your Hyprland config:
---
---  ```lua
---  local claude = require("hyprclaude")
---  claude:init()
---  ```
---
---  2. That's it. Profiles are read from `claude-desktop --list-profiles`.
---     To make a new one, run this, then reload Hyprland:
---
---  ```bash
---  claude-desktop --create-profile=NAME
---  ```
---
---  To add profiles by hand, call `claude:addProfile("NAME")` before `init`.
---  Use `claude:init(false, true)` to scan and leave out the `default` profile.
---
---  ## Keybinds
---
---  The SuperKey is `alt_r`. Turn the mode on first with `alt_r + x`.
---
---  | Key                          | Action                             |
---  |------------------------------|------------------------------------|
---  | `x`                          | Turn HyprClaude on / off           |
---  | `z`                          | Help                               |
---  | `k`                          | Show / hide the Claude zone        |
---  | `j`                          | Open Claude (current profile)      |
---  | `c`                          | Overlay (Quick Entry)              |
---  | `v`                          | Voice mode                         |
---  | `b`                          | Read aloud                         |
---  | `n`                          | Send now                           |
---  | `m`                          | New voice chat                     |
---  | `ctrl + c`                   | Turn the profile switcher on / off |
---  | `bracketright` / `o` / `up`  | Next profile (switcher on)         |
---  | `bracketleft` / `l` / `down` | Last profile (switcher on)         |
---
---  ## Options
---
---  | Option                | Does                                              |
---  |-----------------------|---------------------------------------------------|
---  | `preloadClaude`       | Loads all accounts when the mode turns on         |
---  | `killClaudeAfterExit` | Cleans up with `pkill claude` (off by default)    |
---  | `useScratchpad`       | Sends Claude windows to their own zone            |
---  | `useGrid`             | Tiles the zone into an even grid                  |
---  | `debugMode`           | Prints debug information                          |
---  | `debugInfoToHypr`     | Shows debug information on screen                 |
---
---  **Note:** `pkill claude` can also close Claude Code sessions.
local claude = {
    currentProfileIndex = 1,
    profiles = {},                      -- add your profiles to where you import it, you dont need to do this if you have scan enabled.
    preloadClaude = true,               -- Loads all accounts before starting.(HYPRLAND BIND)
    killClaudeAfterExit = false,        -- Can be risky if you actively using claude and you end it you lose data. (HYPRLAND BIND)
    debugMode = false,                  -- Prints debug infomation (Dont use if your not debuging)
    debugInfoToHypr = false,            -- Push debug infomation to hyprland screen. (Can be annoying only use for debuging)
    allowExecuteCommands = true,        -- allow me to execute system commands (if disabled shortcuts will not work!)
    disableStartupHelp = false,         -- When started shows the keybinds.
    notificationSize = 25,              -- Used for Claude notification sizing as an base-point.
    defaultProfile = 1, ---@type integer -- Picks from profiles by index.
    defaultFlags = "--native-titlebar", -- Inserts flags before executing claude.
    currentProfile = "default",
    commands = {
        base = "claude-desktop",
        flags = {
            profile = "--profile=%s",
            toggle = "--toggle",
            shortcuts = {
                base = "--trigger-shortcut %s",
                modes = {
                    voiceMode = "voice-mode",
                    newVoiceChat = "new-voice-chat",
                    readAloud = "read-aloud",
                    sendNow = "send-now"
                }
            }
        }
    },
    enums = {
        notification = {
            info = 1,
            tip = 2,
            error = 3,
            suggestion = 4,
            passed = 5,
            none = 6
        }
    },
    scratchpadOptions = {
        useScratchpad = true,
        toggleKey = "k",
        padName = "claude-city",
        useGrid = true -- Tiles the zone into an even grid (4 claudes = 2x2).
    },
    __loaded__ = false, ---@package
    __hyprlinked__ = false ---@package
}
local SuperKey = "alt_r" -- Claude super-keybind

---Debug print, prints only if debug mode is enabled.
---@param ... string|number|table
---@return boolean
function claude:dprint(...)
    if not self.debugMode then
        return false
    end
    local Args = {}
    for _, Item in ipairs({ ... }) do
        table.insert(Args, tostring(Item))
    end
    local Message = table.concat(Args, " ")
    if self.debugInfoToHypr then
        self:notification("HC-Debug > " .. Message, self.secondsToMilliseconds(5), self.notificationSize / 3, "info",
            true)
    end
    print(">>> hyprClaude-Debuger > " .. Message)
    return true
end

---@alias claude.notificationIcon "info" | "tip" | "error" | "suggestion" | "passed" | "none"
---Sends Hyprland notification.
---@param message string
---@param duration number?
---@param fontsize number?
---@param icon claude.notificationIcon|number|string|nil
---@param noDebug boolean?
---@return HL.Notification
function claude:notification(message, duration, fontsize, icon, noDebug)
    ---@type number|string|nil
    local FinalIcon = 1
    if type(icon) == "number" then
        FinalIcon = icon
    else
        local EnumRead = self.enums.notification[icon]
        if EnumRead then
            FinalIcon = EnumRead
        else
            FinalIcon = icon
        end
    end
    ---@type HL.NotificationOptions
    local Send = {
        text = message or "?",
        timeout = duration or 1000,
        font_size = fontsize or 50,
        icon = FinalIcon
    }
    if not noDebug then
        claude:dprint(
            string.format(
                "Sending Notification: {\ntext=%s,\ntimeout=%s,\nfont_size:%s,\nicon=%s\n}",
                Send.text,
                Send.timeout, Send.font_size, Send.icon
            )
        )
    end
    return hl.notification.create(Send)
end

---My shell access to execute commands.
---@param command string
---@return boolean
function claude:execute(command)
    if self.allowExecuteCommands then
        claude:dprint("Executing " .. command)
        hl.dispatch(hl.dsp.exec_cmd(command))
        return true
    else
        claude:dprint("Failed to execute it is disabled.")
        return false
    end
end

---Request claude with the given args.
---@param ... string
---@returns boolean
function claude:call(...)
    local Args = table.concat({ ... }, " ")
    local IncludedProfile = string.match(Args, "--profile")
    if not IncludedProfile and self.currentProfile ~= "default" then
        Args = Args .. " " .. string.format(self.commands.flags.profile, self.currentProfile)
    end
    local FinalCall = self.commands.base .. " " .. self.defaultFlags .. " " .. Args
    self:dprint("Claude Called: " .. FinalCall)
    return self:execute(FinalCall)
end

---Returns true if overloaded, this sets the current claude profile via index (gets from claude.Profiles)
---@param index number?
---@returns boolean
function claude:activateProfile(index)
    if #self.profiles < 1 then
        self:addProfile("default")
    end
    local selector = (index ~= nil) and math.abs(index) or math.abs(self.defaultProfile)
    local profileRead = self.profiles[selector]
    local profile = profileRead or self.profiles[self.defaultProfile] or "default"
    self.currentProfile = profile
    self.currentProfileIndex = profileRead and selector or self.defaultProfile
    claude:dprint("Profile-updated: " .. profile)
    return selector > #self.profiles
end

---Lists all profiles to hyprland screen.
function claude:listProfiles()
    claude:dprint("Sending profiles.")
    self:notification("> Your Claude Profiles <")
    for Index, Profile in ipairs(self.profiles) do
        self:notification(string.format("> %s", Profile))
    end
    self:notification("^ Your Claude Profiles ^")
    claude:dprint("Profiles list finished.")
end

---Switches to next profile.
---@param sendNotification boolean?
---@return boolean
function claude:nextProfile(sendNotification)
    local nextIndex = (self.currentProfileIndex % #self.profiles) + 1
    local overflow = self:activateProfile(nextIndex)
    if sendNotification then
        self:notification(
            string.format(
                "> Your Active profile is now (%s).",
                claude.currentProfile
            )
        )
    end
    claude:dprint("Next-profile.")
    return overflow
end

---Switches to last profile.
---@param sendNotification boolean?
---@return boolean
function claude:lastProfile(sendNotification)
    local lastIndex = ((self.currentProfileIndex - 2) % #self.profiles) + 1
    local overflow = self:activateProfile(lastIndex)
    if sendNotification then
        self:notification(
            string.format(
                "> Your Active profile is now (%s).",
                claude.currentProfile
            )
        )
    end
    claude:dprint("Last-profile.")
    return overflow
end

---@alias claude.shortcutEnum "voiceMode" | "newVoiceChat" | "readAloud" | "sendNow"
---Triggers a claude shortcut
---@param shortcut claude.shortcutEnum|string
---@return boolean
function claude:trigger(shortcut)
    local commandRead = self.commands.flags.shortcuts.modes[shortcut]
    local Mode = commandRead and commandRead or shortcut
    return self:call(self.commands.flags.shortcuts.base:format(Mode))
end

---Triggers the claude overlay
---@return boolean
function claude:callOverlay()
    claude:dprint("Calling Overlay.")
    return self:call(self.commands.flags.toggle)
end

---@param Base number
---@return number
function claude.secondsToMilliseconds(Base)
    return Base * 1000
end

-- MillisecondsToseconds Linkers:
claude.stoms = claude.secondsToMilliseconds
claude.secondstoms = claude.secondsToMilliseconds
claude.sectoms = claude.secondsToMilliseconds

function claude:preloadClaudes()
    local Len = #self.profiles
    claude:dprint(string.format("Preloading Claude-Profiles. (0/%s)", Len))
    local Running = {}
    for _, Window in ipairs(hl.get_windows()) do
        local Class = tostring(Window.class)
        if Class:find("com.anthropic.Claude", 1, true) == 1 then
            Running[Class] = true
            -- Window rule only catches new windows, so move open ones here.
            if self.scratchpadOptions.useScratchpad then
                hl.dispatch(hl.dsp.window.move({
                    workspace = "special:" .. self.scratchpadOptions.padName,
                    window = Window,
                    follow = false
                }))
            end
        end
    end
    for Index, Profile in ipairs(self.profiles) do
        claude:dprint(string.format("- Preloader > %s - (%s/%s)", Profile, Index, Len))
        if Profile == "default" then
            if not Running["com.anthropic.Claude"] then
                self:execute(self.commands.base .. " " .. self.defaultFlags)
            end
        elseif not Running["com.anthropic.Claude-" .. Profile] then
            self:call(self.commands.flags.profile:format(Profile))
        end
    end
    claude:dprint(string.format("Preload Finished! (%s)", Len))
end

---Formats String to more readable names.
---@param str string
---@return string
function claude.FormatKeybind(str)
    return (
        str:gsub("_", " ")
        :gsub("%f[%a]r%f[^%a]", "right")
        :gsub("%f[%a]l%f[^%a]", "left")
        :gsub("%s*%+%s*", " + ")
        :gsub("%s+", " ")
        :gsub("^%s+", "")
        :gsub("%s+$", "")
    )
end

---Hyprland connection
---@return { claudeQuickAsk:HL.WindowRule, keybinds:{[number]:HL.Keybind},claudeZone:HL.WindowRule? }?
function claude:connectHyprland()
    if self.__hyprlinked__ then
        return nil
    end
    self.__hyprlinked__ = true
    claude:dprint("Linking Hyprland...")
    local claudeActive = false
    local FirstTrigger = false
    local ActiveSwitching = false
    local Connections = {
        --Window-rules:
        claudeZone = nil, ---@type HL.WindowRule?
        claudeQuickAsk = hl.window_rule({
            name = "claude-quick-ask",
            match = {
                class = "^claude-quick-entry$",
                title = "^Quick Entry$",
            },
            float = true,
            center = true,
            border_size = 0,
        }),
        keybinds = {} ---@type {[string]:HL.Keybind}
    }
    ---@type { [number]:{ Info:string,Key:string|{[number]:string},Binding:function } }
    local Keybinds = {
        {
            Info = "Open Claude",
            Key = "j",
            Binding = function()
                if claudeActive then
                    claude:call()
                end
            end
        },
        {
            Info = "Overlay",
            Key = "c",
            Binding = function()
                if claudeActive then
                    claude:callOverlay()
                end
            end
        },
        {
            Info = "Voice",
            Key = "v",
            Binding = function()
                if claudeActive then
                    claude:trigger("voiceMode")
                end
            end
        },
        {
            Info = "Aloud",
            Key = "b",
            Binding = function()
                if claudeActive then
                    claude:trigger("readAloud")
                end
            end
        },
        {
            Info = "Send Now",
            Key = "n",
            Binding = function()
                if claudeActive then
                    claude:trigger("sendNow")
                end
            end
        },
        {
            Info = "New Voice Chat",
            Key = "m",
            Binding = function()
                if claudeActive then
                    claude:trigger("newVoiceChat")
                end
            end
        },
        {
            Info = "Toggle Profile Switcher",
            Key = "ctrl + c",
            Binding = function()
                if claudeActive then
                    ActiveSwitching = not ActiveSwitching
                    self:notification("> Profile Switching - " .. (ActiveSwitching and "Enabled." or "Disabled."))
                end
            end
        },
        {
            Info = "Switch Next Profile",
            Key = { "bracketright", "o", "up" },
            Binding = function()
                if claudeActive and ActiveSwitching then
                    self:nextProfile(true)
                end
            end
        },
        {
            Info = "Switch Last Profile",
            Key = { "bracketleft", "l", "down" },
            Binding = function()
                if claudeActive and ActiveSwitching then
                    self:lastProfile(true)
                end
            end
        }
    }
    local helpCooldown, lastHelpCall = 25, 0
    local function help()
        if (os.time() - lastHelpCall) <= helpCooldown then
            claude:dprint("Help page skipped - cooldown is active.")
            return
        end
        local duration = 25
        self:notification(
            "< Claude-Keybinds >",
            claude.secondsToMilliseconds(duration),
            self.notificationSize,
            "tip"
        )
        for Index, Object in ipairs(Keybinds) do
            local KeyRead = Object.Key
            local FinalKey = "?" ---@type string
            if type(KeyRead) == "string" then
                FinalKey = KeyRead
            elseif type(KeyRead) == "table" then
                FinalKey = table.concat(KeyRead, " - ")
            end
            self:notification(
                string.format(
                    "> %s - %s",
                    FinalKey,
                    Object.Info
                ),
                claude.secondsToMilliseconds(duration),
                self.notificationSize
            )
        end
        self:notification(
            "^ Claude-Keybinds ^",
            claude.secondsToMilliseconds(duration),
            self.notificationSize,
            "tip"
        )
        lastHelpCall = os.time()
    end
    table.insert(Keybinds, {
        Info = "Toggle",
        Key = "x",
        Binding = function()
            claudeActive = not claudeActive
            self:dprint("Active state is ", claudeActive)
            claude:notification(
                string.format(
                    "Hyprclaude %s - %s",
                    (claudeActive and "enabled" or "disabled"),
                    string.format((claudeActive and "Hello %s!" or "Goodbye %s."), self.currentProfile)
                ),
                self.secondsToMilliseconds(10),
                self.notificationSize,
                "passed"
            )
            if Connections.claudeZone then
                Connections.claudeZone:set_enabled(claudeActive)
            end
            if claudeActive then
                if self.preloadClaude then
                    self:preloadClaudes()
                end
            else
                if self.killClaudeAfterExit then
                    self:execute("pkill claude")
                end
            end
            if not FirstTrigger then
                if not self.disableStartupHelp then
                    if self.scratchpadOptions.useScratchpad then
                        self:notification(
                            string.format(
                                "Scratchpads are enabled press (%s) to show claude-windows.",
                                self.FormatKeybind(SuperKey .. "+" .. self.scratchpadOptions.toggleKey)
                            ),
                            self.secondsToMilliseconds(10),
                            self.notificationSize / 1.5,
                            "tip"
                        )
                    end
                    help()
                end
                FirstTrigger = true
            end
        end
    })
    table.insert(Keybinds, {
        Info = "Help",
        Key = "z",
        Binding = function()
            if claudeActive then
                help()
            end
        end
    })
    if self.scratchpadOptions.useScratchpad then
        table.insert(Keybinds, {
            Info = "Toggle Scratchpad",
            Key = self.scratchpadOptions.toggleKey,
            Binding = function()
                if claudeActive then
                    hl.dispatch(hl.dsp.workspace.toggle_special(self.scratchpadOptions.padName))
                end
            end
        })
        -- Every Claude window opens silently in the one zone, however long it takes to load.
        Connections.claudeZone = hl.window_rule({
            name = "claude-zone",
            match = { class = "^com\\.anthropic\\.Claude.*$" },
            workspace = "special:" .. self.scratchpadOptions.padName .. " silent",
            enabled = false
        })
        if self.scratchpadOptions.useGrid then
            -- Even grid for the zone, resizes itself as windows open and close.
            hl.layout.register("claude-grid", {
                recalculate = function(ctx)
                    local Count = #ctx.targets
                    if Count == 0 then
                        return
                    end
                    local Columns = math.ceil(math.sqrt(Count))
                    local Rows = math.ceil(Count / Columns)
                    local Width, Height = ctx.area.w / Columns, ctx.area.h / Rows
                    for Index, Target in ipairs(ctx.targets) do
                        Target:place({
                            x = ctx.area.x + ((Index - 1) % Columns) * Width,
                            y = ctx.area.y + math.floor((Index - 1) / Columns) * Height,
                            w = Width,
                            h = Height
                        })
                    end
                end
            })
            hl.workspace_rule({
                workspace = "special:" .. self.scratchpadOptions.padName,
                layout = "lua:claude-grid"
            })
        end
    end
    ---@param Key string
    ---@param Binding function
    ---@return HL.Keybind
    local function bind(Key, Binding)
        local Keybind = (SuperKey .. "+" .. Key)
        local Key = hl.bind(Keybind, Binding, { description = "HyprClaude Binding - " .. Keybind })
        Connections.keybinds[Keybind] = Key
        self:dprint("Binding hyprland key: " .. Keybind)
        return Key
    end
    --Keybinds:
    for Index, Object in ipairs(Keybinds) do
        local KeyRead = Object.Key
        if type(KeyRead) == "string" then
            bind(KeyRead, Object.Binding)
        elseif type(KeyRead) == "table" then
            for IIndex, LKey in ipairs(KeyRead) do
                bind(LKey, Object.Binding)
            end
        end
    end
    claude:dprint("Linked-Hyprland finished...")
    return Connections
end

---Clears the profiles and sets default.
function claude:clearProfile()
    self.profiles = {}
    self:activateProfile()
end

---Removes target profile from the list.
---@param targetProfile string
---@return boolean
function claude:removeProfile(targetProfile)
    for Index, LProfile in ipairs(self.profiles) do
        if LProfile == targetProfile then
            table.remove(self.profiles, Index)
            if self.currentProfile == LProfile then
                self:activateProfile()
            elseif self.currentProfileIndex > Index then
                self.currentProfileIndex = self.currentProfileIndex - 1
            end
            return true
        end
    end
    return false
end

---Pushes new profile to hyprclaude list.
---@param newProfile string
---@return boolean
function claude:addProfile(newProfile)
    for _, LProfile in pairs(self.profiles) do
        if LProfile == newProfile then
            return false
        end
    end
    table.insert(self.profiles, newProfile)
    return true
end

---Adds profiles reported by claude-desktop; hand-added ones stay.
---@param removeDefault boolean? drop "default" if other profiles were found
function claude:scanProfiles(removeDefault)
    if not self.allowExecuteCommands then return end
    -- timeout: popen blocks the compositor while it runs.
    local Pipe = io.popen("timeout 2 " .. self.commands.base .. " --list-profiles 2>/dev/null")
    if not Pipe then return end
    local FoundOther = false
    for Line in Pipe:lines() do
        local Name = Line:match("^([%w_.%-]+)%s+%(config:") -- names end up in a shell command
        if Name then
            self:addProfile(Name)
            FoundOther = FoundOther or Name ~= "default"
        end
    end
    Pipe:close()
    if removeDefault and FoundOther then
        self:removeProfile("default")
    end
end

---Edits the hyprclaude super key directly
------
---This is static and must be called before you init the API.
---After hyprland has been connected the super-key become static until next reload.
------
---You must use valid hyprland key try to use a valid combo key like alt, ctrl, etc.
---@param NewSuper string
---@return boolean
function claude:editHyprSuperKey(NewSuper)
    if not self.__hyprlinked__ then
        SuperKey = NewSuper
        return true
    end
    return false
end

---Preloads Profiles, should call before calling any claude features with this API.
---@param noScan boolean?
---@param removeDefault boolean?
function claude:init(noScan, removeDefault)
    if self.__loaded__ then
        return false
    end
    self.__loaded__ = true
    self:dprint("Starting hypr-claude...")
    if not noScan then
        self:scanProfiles(removeDefault)
    end
    self:activateProfile()
    self:connectHyprland()
    self:dprint("Hypr-claude Loaded.")
    return true
end

return claude
-- THIS METADATA EDIT IT IF YOU FORK IT - FORMAT: Version~Provider~Branch --
---#1.4~hyprclaude~main#---
